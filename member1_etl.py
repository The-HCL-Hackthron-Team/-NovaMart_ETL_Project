import os
import random
from datetime import date, timedelta

import pandas as pd


# ==========================================
# REQUIRED COLUMNS
# ==========================================

REQUIRED = {
    "sales_orders": [
        "order_id", "order_date", "customer_id", "product_id",
        "quantity", "unit_price", "discount", "store_id"
    ],
    "customers": [
        "customer_id", "customer_name", "email", "city",
        "registration_date"
    ],
    "products": [
        "product_id", "product_name", "category",
        "standard_price", "active_flag"
    ],
    "stores": [
        "store_id", "store_name", "city", "region"
    ]
}


# ==========================================
# SAMPLE DATA GENERATION
# ==========================================

def make_sample_data(folder="data"):

    random.seed(4)
    os.makedirs(folder, exist_ok=True)

    cities = ["Bengaluru", " mumbai ", "DELHI", "Chennai"]

    def day(i):
        return str(date(2026, 12, 1) + timedelta(days=i % 20))

    # Customers
    customers = pd.DataFrame([
        [
            f"C{i:03}",
            f"Customer {i}",
            f"user{i}@mail.com",
            random.choice(cities),
            day(i)
        ]
        for i in range(1, 41)
    ], columns=REQUIRED["customers"])

    customers.to_csv(f"{folder}/customers.csv", index=False)

    # Products
    products = pd.DataFrame([
        [
            f"P{i:03}",
            f"Product {i}",
            random.choice(["grocery", " Electronics", "HOME "]),
            100 + i,
            "N" if i > 37 else "Y"
        ]
        for i in range(1, 41)
    ], columns=REQUIRED["products"])

    products.to_csv(f"{folder}/products.csv", index=False)

    # Stores
    stores = pd.DataFrame([
        [
            f"S{i:03}",
            f"Store {i}",
            random.choice(cities),
            random.choice(["north", "South "])
        ]
        for i in range(1, 31)
    ], columns=REQUIRED["stores"])

    stores.to_csv(f"{folder}/stores.csv", index=False)

    # Sales orders
    def order(n):
        p = random.randint(1, 37)

        return [
            f"O{n:04}",
            day(n),
            f"C{random.randint(1, 40):03}",
            f"P{p:03}",
            str(random.randint(1, 5)),
            100 + p,
            random.choice([0, 10, 20]),
            f"S{random.randint(1, 30):03}"
        ]

    rows = [order(n) for n in range(1, 51)]

    # Introduce test errors
    rows[1][4] = "three"       # INC-02: Bad quantity
    rows[2][3] = "P999"        # INC-04: Unknown product
    rows[3][1] = "31-02-2026"  # INC-08: Invalid date
    rows[4][3] = "P040"        # Inactive product
    rows[5][6] = 99999         # Bad discount
    rows[6][0] = ""            # Missing order ID
    rows[7] = rows[0].copy()   # Duplicate order ID

    sales = pd.DataFrame(
        rows,
        columns=REQUIRED["sales_orders"]
    )

    sales.to_csv(f"{folder}/sales_orders.csv", index=False)

    # Second batch
    batch2 = rows[20:30] + [
        order(n) for n in range(51, 81)
    ]

    pd.DataFrame(
        batch2,
        columns=REQUIRED["sales_orders"]
    ).to_csv(
        f"{folder}/sales_orders_batch2.csv",
        index=False
    )

    print("Sample CSV files created successfully!")


# ==========================================
# WORK ORDER A: EXTRACT DATA
# ==========================================

def extract_data(folder="data", sales_file="sales_orders.csv"):

    data = {}

    for name, columns in REQUIRED.items():

        filename = (
            sales_file if name == "sales_orders"
            else f"{name}.csv"
        )

        filepath = os.path.join(folder, filename)

        df = pd.read_csv(
            filepath,
            dtype=str,
            keep_default_na=False
        )

        df.columns = (
            df.columns.str.strip()
            .str.lower()
            .str.replace(" ", "_")
        )

        missing = set(columns) - set(df.columns)

        if missing:
            raise ValueError(
                f"{filename}: missing columns {sorted(missing)}"
            )

        if df.empty:
            raise ValueError(
                f"{filename}: no data rows"
            )

        extra = set(df.columns) - set(columns)

        if extra:
            print(
                f"WARNING {filename}: unexpected columns {sorted(extra)}"
            )

        data[name] = df.apply(
            lambda column: column.str.strip()
        )

    return data


# ==========================================
# WORK ORDER A: PROFILE DATA
# ==========================================

def profile_data(data):

    summary = []

    for name, df in data.items():

        print(f"\n========== {name} ==========")
        print(df.head())

        for column in df.columns:

            summary.append([
                name,
                len(df),
                len(df.columns),
                column,
                str(df[column].dtype),
                int((df[column] == "").sum()),
                int(df.duplicated().sum())
            ])

    return pd.DataFrame(
        summary,
        columns=[
            "file",
            "rows",
            "columns",
            "column",
            "dtype",
            "nulls",
            "duplicate_rows"
        ]
    )


# ==========================================
# WORK ORDER B: VALIDATE DATA
# ==========================================

def validate_data(data):

    df = data["sales_orders"].copy()

    # Standardize IDs
    for column in [
        "order_id",
        "customer_id",
        "product_id",
        "store_id"
    ]:
        df[column] = df[column].str.upper()

    # Convert numeric columns
    qty = pd.to_numeric(
        df["quantity"], errors="coerce"
    )

    price = pd.to_numeric(
        df["unit_price"], errors="coerce"
    )

    discount = pd.to_numeric(
        df["discount"], errors="coerce"
    )

    # Support ISO and DD-MM-YYYY date formats
    date_text = df["order_date"].str.strip()

    dates = pd.to_datetime(
        date_text,
        format="%Y-%m-%d",
        errors="coerce"
    )

    fallback_dates = pd.to_datetime(
        date_text,
        format="%d-%m-%Y",
        errors="coerce"
    )

    dates = dates.fillna(fallback_dates)

    # Standardize valid dates to YYYY-MM-DD
    df["order_date"] = (
        dates.dt.strftime("%Y-%m-%d")
        .fillna(date_text)
    )

    # Master data IDs
    def ids(table, column):
        return data[table][column].str.upper()

    products = data["products"]

    inactive_products = products.loc[
        products["active_flag"].str.upper() != "Y",
        "product_id"
    ].str.upper()

    # Validation rules
    rules = {

        "missing order_id":
            df["order_id"] == "",

        "duplicate order_id":
            df["order_id"].duplicated()
            & (df["order_id"] != ""),

        "invalid order_date":
            dates.isna(),

        "unknown customer":
            ~df["customer_id"].isin(
                ids("customers", "customer_id")
            ),

        "unknown product":
            ~df["product_id"].isin(
                ids("products", "product_id")
            ),

        "inactive product":
            df["product_id"].isin(inactive_products),

        "unknown store":
            ~df["store_id"].isin(
                ids("stores", "store_id")
            ),

        "bad quantity":
            ~((qty > 0) & (qty % 1 == 0)),

        "bad unit_price":
            ~(price > 0),

        "bad discount":
            ~(
                (discount >= 0)
                & (discount <= qty * price)
            )
    }

    # Collect all rejection reasons
    reasons = pd.Series("", index=df.index)

    for reason, failed in rules.items():
        reasons[failed] += reason + "; "

    bad = reasons != ""

    rejected = df[bad].copy()

    rejected["rejection_reason"] = (
        reasons[bad].str.rstrip("; ")
    )

    valid = df[~bad].copy()

    return valid, rejected


# ==========================================
# WORK ORDER C: TRANSFORM DATA
# ==========================================

def transform_data(valid, data):

    df = valid.copy()

    # Dates are already standardized in validation
    df["order_date"] = pd.to_datetime(
        df["order_date"],
        format="%Y-%m-%d",
        errors="raise"
    )

    # Numeric conversion
    for column in [
        "quantity",
        "unit_price",
        "discount"
    ]:
        df[column] = pd.to_numeric(df[column])

    df["quantity"] = df["quantity"].astype(int)

    # Calculate sales
    df["gross_amount"] = (
        df["quantity"] * df["unit_price"]
    ).round(2)

    df["net_sales"] = (
        df["gross_amount"] - df["discount"]
    ).round(2)

    # Clean master files
    masters = {}

    for name, key in [
        ("customers", "customer_id"),
        ("products", "product_id"),
        ("stores", "store_id")
    ]:

        master = data[name].copy()

        master[key] = master[key].str.upper()

        for column in ["city", "category", "region"]:
            if column in master.columns:
                master[column] = (
                    master[column].str.strip().str.title()
                )

        if "email" in master.columns:
            master["email"] = master["email"].str.lower()

        masters[name] = master.drop_duplicates(
            subset=key
        )

    # Join master data
    report = (
        df.merge(
            masters["customers"][
                ["customer_id", "customer_name"]
            ],
            on="customer_id",
            how="left"
        )
        .merge(
            masters["products"][
                ["product_id", "product_name", "category"]
            ],
            on="product_id",
            how="left"
        )
        .merge(
            masters["stores"][
                ["store_id", "store_name", "city", "region"]
            ],
            on="store_id",
            how="left"
        )
    )

    return df, report, masters


# ==========================================
# WORK ORDER K: QUALITY SCORECARD
# ==========================================

def scorecard(source, valid, rejected):

    mandatory = source[REQUIRED["sales_orders"]]

    total = len(source)

    valid_percent = (
        round(100 * len(valid) / total, 2)
        if total > 0 else 0
    )

    return pd.DataFrame([{

        "total_rows": total,

        "valid_rows": len(valid),

        "rejected_rows": len(rejected),

        "duplicates": int(
            rejected["rejection_reason"]
            .str.contains("duplicate", na=False)
            .sum()
        ),

        "missing_mandatory_values": int(
            (mandatory == "").sum().sum()
        ),

        "valid_percent": valid_percent

    }])


# ==========================================
# MAIN FUNCTION
# ==========================================

def main():

    os.makedirs("output", exist_ok=True)

    # Extract
    data = extract_data()

    # Profile
    profile = profile_data(data)

    profile.to_csv(
        "output/profile_summary.csv",
        index=False
    )

    # Validate
    valid, rejected = validate_data(data)

    # Transform
    sales, report, masters = transform_data(
        valid, data
    )

    # Reconciliation
    source_count = len(data["sales_orders"])

    assert source_count == len(sales) + len(rejected), (
        "Reconciliation failed!"
    )

    # Save clean sales
    sales.to_csv(
        "output/clean_sales.csv",
        index=False
    )

    # Save reporting dataset
    report.to_csv(
        "output/report_dataset.csv",
        index=False
    )

    # Save rejected records
    rejected.to_csv(
        "output/rejected_records.csv",
        index=False
    )

    # Save clean master files
    for name, master in masters.items():

        master.to_csv(
            f"output/clean_{name}.csv",
            index=False
        )

    # Scorecard
    card = scorecard(
        data["sales_orders"],
        sales,
        rejected
    )

    card.to_csv(
        "output/quality_scorecard.csv",
        index=False
    )

    print("\n========== QUALITY SCORECARD ==========")
    print(card.to_string(index=False))

    print("\nETL PROCESS COMPLETED SUCCESSFULLY!")


# ==========================================
# PROGRAM START
# ==========================================

if __name__ == "__main__":

    required_files = [
        "sales_orders.csv",
        "customers.csv",
        "products.csv",
        "stores.csv"
    ]

    # Create sample data if any required CSV is
    # missing or empty
    files_ready = all(
        os.path.exists(os.path.join("data", filename))
        and os.path.getsize(
            os.path.join("data", filename)
        ) > 0
        for filename in required_files
    )

    if not files_ready:
        make_sample_data()

    main()