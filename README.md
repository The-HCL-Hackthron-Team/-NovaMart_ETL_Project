# NovaMart Automated ETL Pipeline

Validates daily NovaMart sales CSV files, loads the good rows into MySQL and verifies the result. Built by Team K with Python, pandas and MySQL.

## Features

- Profiles four input files and checks required columns
- Validates every order and records why a row was rejected
- Cleans data and calculates gross amount and net sales
- Loads in chunks of 10, with rollback of uncommitted rows
- Safe to rerun: order ID is the primary key, so no duplicate orders
- Incremental mode for new batches
- Logs every run and reconciles source totals with database totals

## How it works

```
CSV files -> Extract -> Validate -> Transform -> Load (MySQL) -> Reconcile
                           |                                      |
                    rejected records                    reports and run log
```

A run stops before loading if fewer than 70% of rows are valid (`min_valid_percent`).

## Project structure

```
.
|-- member1_etl.py              # extract, profile, validate, transform, scorecard
|-- member2_load.py             # MySQL connection, table setup, loading
|-- schema.sql                  # database and six tables
|-- data/                       # input CSV files
|-- output/                     # generated reports
|-- incidents/                  # placeholder incident files (currently empty)
`-- member3/
    |-- main.py                 # pipeline entry point
    |-- config.json             # paths, threshold, database settings
    |-- queries.sql             # 10 verification and reporting queries
    |-- architecture.png
    `-- output/                 # test screenshots
```

## Requirements

- Python 3
- MySQL Server
- `pip install pandas mysql-connector-python`

## Setup

Run all commands from the project root. `main.py` needs the root on `PYTHONPATH` to find the other two modules.

Windows PowerShell:

```powershell
$env:PYTHONPATH = "."
$env:NOVAMART_DB_PASSWORD = "your_mysql_password"
```

Linux or macOS:

```bash
export PYTHONPATH=.
export NOVAMART_DB_PASSWORD="your_mysql_password"
```

Database host, port, user and name are set in `member3/config.json`. Keep real passwords out of that file.

## Usage

```bash
# First run: creates the database and tables, then loads
python member3/main.py --config member3/config.json --init-db

# Normal run
python member3/main.py --config member3/config.json

# Second batch, new orders only
python member3/main.py --config member3/config.json --file sales_orders_batch2.csv --incremental

# Simulate a failure after 5 rows
python member3/main.py --config member3/config.json --fail-after 5
```

| Option | Meaning |
|---|---|
| `--config` | Path to the JSON configuration |
| `--file` | Sales file inside the data folder |
| `--incremental` | Leave existing orders unchanged |
| `--init-db` | Create the database and tables first |
| `--fail-after N` | Raise a test failure after N sales rows |

## Outputs

| File | Contents |
|---|---|
| `profile_summary.csv` | Rows, blanks and duplicates per column |
| `rejected_records.csv` | Rejected rows with reasons |
| `report_dataset.csv` | Valid orders joined with product, store and customer details |
| `quality_scorecard.csv` | Valid and rejected counts, valid percentage |
| `reconciliation.csv` | Source and warehouse totals |
| `validation_report.csv` | Database integrity checks |
| `run_log.csv` | History of runs |

Run status is `success`, `partial_success` (some rows rejected) or `failed`.

## Test results

Run in this order on an empty database.

| Test | Result |
|---|---|
| Forced failure after 5 rows | Failed and logged, nothing loaded |
| First load | 43 inserted, 7 rejected |
| Same file again | 43 skipped |
| Second batch | 30 inserted, 10 skipped |
| Changed total in the database | Reconciliation failed |
| Normal run to restore | 1 updated |

For SQL checks, open `member3/queries.sql` in MySQL Workbench.

## Limitations

- If MySQL is down, the failed run is logged only in `run_log.csv`.
- A killed process can leave a run marked `running`.
- Rejected records are stored again on every run.

## Team

| Member | Responsibility |
|---|---|
| Anupkumar Shetty | Data extraction, validation and transformation |
| Harsbini B | Database and loading |
| Naveen Kumar S | Pipeline control, logging and reporting |
