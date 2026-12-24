"""MySQL schema setup and idempotent loading for the NovaMart ETL pipeline."""

import json
import os
from pathlib import Path
import re

MASTERS = {
    "customers": [
        "customer_id",
        "customer_name",
        "email",
        "city",
        "registration_date",
    ],
    "products": [
        "product_id",
        "product_name",
        "category",
        "standard_price",
        "active_flag",
    ],
    "stores": ["store_id", "store_name", "city", "region"],
}

FIELDS = [
    "order_date",
    "customer_id",
    "product_id",
    "store_id",
    "quantity",
    "unit_price",
    "discount",
    "gross_amount",
    "net_sales",
]


def connect(db, use_database=True):
    """Open a MySQL connection using NOVAMART_DB_PASSWORD if it is set."""
    import mysql.connector

    args = {
        "host": db["host"],
        "port": db["port"],
        "user": db["user"],
        "password": os.getenv("NOVAMART_DB_PASSWORD", db["password"]),
        "connection_timeout": 5,
    }
    if use_database:
        args["database"] = db["database"]
    return mysql.connector.connect(**args)


def create_tables(db):
    """Create the configured database and all tables in schema.sql."""
    database = db["database"]
    if not re.fullmatch(r"[A-Za-z0-9_]+", database):
        raise ValueError("database must contain only letters, numbers, and underscores")

    conn = connect(db, use_database=False)
    try:
        cur = conn.cursor()
        try:
            schema = Path(__file__).with_name("schema.sql").read_text(
                encoding="utf-8"
            )
            schema = schema.replace("NovaMart_ETL_DB", database)
            for statement in schema.split(";"):
                if statement.strip():
                    cur.execute(statement)
            conn.commit()
        finally:
            cur.close()
    finally:
        conn.close()


def normal(values):
    """Normalize database values for reliable rerun comparisons."""
    values = list(values)
    return [str(values[0])[:10]] + [str(value) for value in values[1:4]] + [
        round(float(value), 2) for value in values[4:]
    ]


def load_data(
    conn,
    run_id,
    sales,
    masters,
    rejected,
    counts,
    incremental=False,
    chunk=10,
    fail_after=None,
):
    """Load transformed ETL results, committing sales in recoverable chunks.

    The caller owns ``conn`` and must create the ``etl_run_log`` row for
    ``run_id`` before calling this function.
    """
    if chunk <= 0:
        raise ValueError("chunk must be greater than zero")
    if fail_after is not None and fail_after <= 0:
        raise ValueError("fail_after must be greater than zero")

    pending = counts.setdefault("pending", [])
    for kind in ("inserted", "updated", "skipped"):
        counts.setdefault(kind, 0)

    cur = conn.cursor()
    try:
        for table, columns in MASTERS.items():
            updates = ", ".join(
                f"{column}=VALUES({column})" for column in columns[1:]
            )
            sql = (
                f"INSERT INTO {table} ({','.join(columns)}) VALUES "
                f"({','.join(['%s'] * len(columns))}) "
                f"ON DUPLICATE KEY UPDATE {updates}"
            )
            cur.executemany(sql, masters[table][columns].values.tolist())

        for row in rejected.to_dict("records"):
            reason = row.pop("rejection_reason")
            cur.execute(
                "INSERT INTO rejected_records "
                "(run_id,order_id,raw_record,rejection_reason) "
                "VALUES (%s,%s,%s,%s)",
                (run_id, row["order_id"], json.dumps(row), reason),
            )
        conn.commit()

        cur.execute(f"SELECT order_id,{','.join(FIELDS)} FROM sales")
        existing = {row[0]: normal(row[1:]) for row in cur.fetchall()}
        sales_count = len(sales)

        for row_number, row in enumerate(sales.to_dict("records"), start=1):
            row["order_date"] = str(row["order_date"])[:10]
            values = [row[column] for column in FIELDS]
            order_id = row["order_id"]

            if order_id not in existing:
                cur.execute(
                    f"INSERT INTO sales "
                    f"(order_id,{','.join(FIELDS)},run_id) VALUES "
                    f"({','.join(['%s'] * 11)})",
                    [order_id, *values, run_id],
                )
                kind = "inserted"
            elif not incremental and existing[order_id] != normal(values):
                assignments = ",".join(f"{column}=%s" for column in FIELDS)
                cur.execute(
                    f"UPDATE sales SET {assignments},run_id=%s "
                    "WHERE order_id=%s",
                    [*values, run_id, order_id],
                )
                kind = "updated"
            else:
                kind = "skipped"

            pending.append(kind)
            if row_number % chunk == 0 or row_number == sales_count:
                conn.commit()
                for committed_kind in pending:
                    counts[committed_kind] += 1
                pending.clear()

            if fail_after is not None and row_number == fail_after:
                conn.rollback()
                pending.clear()
                raise RuntimeError(
                    f"Simulated failure after {row_number} rows"
                )
    except Exception:
        if pending:
            conn.rollback()
            pending.clear()
        raise
    finally:
        cur.close()
