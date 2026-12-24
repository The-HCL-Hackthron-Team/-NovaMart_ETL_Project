# NovaMart ETL Pipeline

Automated ETL pipeline that loads daily sales CSV files into MySQL.

![Architecture](architecture.png)

## Setup
Python 3 and MySQL Server.

    pip install mysql-connector-python pandas

Set the NOVAMART_DB_PASSWORD environment variable.

## Run
- First run: `python main.py --init-db`
- Normal run: `python main.py`
- Second batch: `python main.py --file sales_orders_batch2.csv --incremental`
- SQL checks: run queries.sql in MySQL Workbench

## Results
| Test | Result | Screenshot |
|---|---|---|
| Fail after 5 rows | failed, error logged | 02_inc10_failed |
| First load | 43 inserted, 7 rejected | 03_first_load |
| Same file again | 43 skipped | 04_rerun_no_duplicates |
| Second batch | 30 inserted, 10 skipped | 05_second_batch |
| Changed total | reconciliation failed | 06_inc07_failed |
| Restore | 1 updated | 07_inc07_restored |

All screenshots are in the screenshots folder.

## Limitations
- If MySQL is down, the failed run is logged only in run_log.csv.
- A killed process can leave the status as running.
- Rejected records are stored again on every run.
