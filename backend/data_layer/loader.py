"""Load the synthesized CSV into a DuckDB file with explicit column types.
Idempotent: drops and recreates the orders table from the CSV.
"""
from __future__ import annotations

from pathlib import Path

import duckdb

from app import config

_TYPES = (
    "{'order_date':'DATE','region':'VARCHAR','market':'VARCHAR','category':'VARCHAR',"
    "'product':'VARCHAR','customer_name':'VARCHAR','customer_email':'VARCHAR',"
    "'sales':'DOUBLE','profit':'DOUBLE','late_delivery_risk':'INTEGER'}"
)


def load_csv_to_duckdb(csv_path: Path = None, db_path: Path = None) -> int:
    csv_path = Path(csv_path or config.CSV_PATH)
    db_path = Path(db_path or config.DUCKDB_PATH)
    con = duckdb.connect(str(db_path))
    con.execute(f"DROP TABLE IF EXISTS {config.TABLE}")
    con.execute(
        f"CREATE TABLE {config.TABLE} AS "
        f"SELECT * FROM read_csv('{csv_path.as_posix()}', header=true, types={_TYPES})"
    )
    n = con.execute(f"SELECT COUNT(*) FROM {config.TABLE}").fetchone()[0]
    con.close()
    return n
