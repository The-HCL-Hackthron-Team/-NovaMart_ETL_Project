import argparse, csv, json, os, uuid
from datetime import datetime
import pandas as pd
from member1_etl import (extract_data, validate_data, transform_data,
                         profile_data, scorecard)
from member2_load import connect, create_tables, load_data


def log_run(conn, log, folder, final=False):
    if conn:
        try:
            conn.rollback()
            cur = conn.cursor()
            if not final:
                cur.execute(f"INSERT INTO etl_run_log ({','.join(log)}) VALUES "
                            f"({','.join(['%s']*len(log))})", list(log.values()))
            else:
                sets = ",".join(f"{k}=%s" for k in log)
                cur.execute(f"UPDATE etl_run_log SET {sets} WHERE run_id=%s",
                            [*log.values(), log["run_id"]])
            conn.commit()
        except Exception as e:
            print("Could not write log to database:", e)
    if final:  # the file log works even when MySQL is down
        path = f"{folder}/run_log.csv"
        new = not os.path.exists(path)
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=log.keys())
            if new:
                w.writeheader()
            w.writerow(log)


def query(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(sql, params)
    return cur.fetchall()


def reconcile(conn, sales, log, folder):
    stored = {r[0]: float(r[1]) for r in query(conn, "SELECT order_id, net_sales FROM sales")}
    ids = list(sales["order_id"])
    source_total = round(float(sales["net_sales"].sum()), 2)
    target_total = round(sum(stored.get(i, 0) for i in ids), 2)
    result = {"run_id": log["run_id"],
              "source": log["source_count"], "valid": log["valid_count"],
              "rejected": log["rejected_count"], "loaded": log["loaded_count"],
              "skipped": log["skipped_count"],
              "missing_in_db": sum(i not in stored for i in ids),
              "valid_net_sales": source_total, "warehouse_net_sales": target_total,
              "difference": round(source_total - target_total, 2)}
    pd.DataFrame([result]).to_csv(f"{folder}/reconciliation.csv", index=False)

    checks = {
        "bad_references": "SELECT COUNT(*) FROM sales s LEFT JOIN customers c ON s.customer_id=c.customer_id "
                          "LEFT JOIN products p ON s.product_id=p.product_id LEFT JOIN stores t ON s.store_id=t.store_id "
                          "WHERE c.customer_id IS NULL OR p.product_id IS NULL OR t.store_id IS NULL",
        "negative_totals": "SELECT COUNT(*) FROM sales WHERE net_sales < 0",
        "bad_quantity": "SELECT COUNT(*) FROM sales WHERE quantity <= 0",
        "duplicate_order_ids": "SELECT COUNT(*) FROM (SELECT order_id FROM sales "
                               "GROUP BY order_id HAVING COUNT(*) > 1) d"}
    report = [[name, query(conn, sql)[0][0]] for name, sql in checks.items()]
    pd.DataFrame(report, columns=["check", "bad_rows"]).to_csv(
        f"{folder}/validation_report.csv", index=False)
    if result["missing_in_db"] or result["difference"] or any(n for _, n in report):
        raise RuntimeError("Reconciliation or verification failed; see output folder")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.json")
    p.add_argument("--file", help="override the sales file")
    p.add_argument("--incremental", action="store_true")
    p.add_argument("--fail-after", type=int)
    p.add_argument("--init-db", action="store_true")
    a = p.parse_args()

    with open(a.config) as f:
        cfg = json.load(f)
    folder = cfg["output_folder"]
    os.makedirs(folder, exist_ok=True)

    start = datetime.now().replace(microsecond=0)
    log = dict(run_id=str(uuid.uuid4()), batch_name=cfg["batch_name"], status="running",
               start_time=str(start), end_time=None, duration_seconds=0,
               source_count=0, valid_count=0, rejected_count=0, loaded_count=0,
               inserted_count=0, updated_count=0, skipped_count=0, error_details="")
    counts = dict(inserted=0, updated=0, skipped=0, pending=[])
    conn = None
    try:
        if a.init_db:
            create_tables(cfg["db"])
        conn = connect(cfg["db"])
        log_run(conn, log, folder)

        data = extract_data(cfg["data_folder"], a.file or cfg["sales_file"])
        log["source_count"] = len(data["sales_orders"])
        profile_data(data).to_csv(f"{folder}/profile_summary.csv", index=False)
        valid, rejected = validate_data(data)
        sales, report, masters = transform_data(valid, data)
        log.update(valid_count=len(sales), rejected_count=len(rejected))
        rejected.to_csv(f"{folder}/rejected_records.csv", index=False)
        report.to_csv(f"{folder}/report_dataset.csv", index=False)
        card = scorecard(data["sales_orders"], sales, rejected)
        card.to_csv(f"{folder}/quality_scorecard.csv", index=False)
        if card["valid_percent"][0] < cfg["min_valid_percent"]:
            raise ValueError("Valid percentage is below the threshold")

        load_data(conn, log["run_id"], sales, masters, rejected, counts,
                  incremental=a.incremental, fail_after=a.fail_after)
        log.update(loaded_count=counts["inserted"] + counts["updated"],
                   skipped_count=counts["skipped"])
        reconcile(conn, sales, {**log, "inserted_count": counts["inserted"]}, folder)
        log["status"] = "partial_success" if len(rejected) else "success"
    except Exception as e:
        log.update(status="failed", error_details=f"{type(e).__name__}: {e}")
    finally:
        end = datetime.now().replace(microsecond=0)
        log.update(end_time=str(end), duration_seconds=(end - start).total_seconds(),
                   inserted_count=counts["inserted"], updated_count=counts["updated"],
                   skipped_count=counts["skipped"],
                   loaded_count=counts["inserted"] + counts["updated"])
        log_run(conn, log, folder, final=True)
        if conn and conn.is_connected():
            conn.close()
        print(json.dumps(log, indent=2))
    raise SystemExit(1 if log["status"] == "failed" else 0)


if __name__ == "__main__":
    main()
