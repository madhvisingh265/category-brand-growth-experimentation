"""
DuckDB warehouse: build the analytical model and run every business query.

    python -m src.warehouse
"""
from __future__ import annotations

import sys

import duckdb
import pandas as pd

from src import config

QUERY_DIR = config.SQL_DIR / "queries"
RESULTS_DIR = config.DATA_PROCESSED / "query_results"


def connect(path=None) -> duckdb.DuckDBPyConnection:
    path = path or config.DUCKDB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path))


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Register source tables and create every view in 01_build_model.sql."""
    if not config.CLEAN_TX.exists():
        raise FileNotFoundError(
            f"{config.CLEAN_TX} not found. Run `python -m src.clean` first.")

    con.execute(
        "CREATE OR REPLACE TABLE transactions AS SELECT * FROM read_parquet(?)",
        [str(config.CLEAN_TX)])

    # Lookup tables used by the campaign queries.
    for name in ["campaigns", "campaign_descriptions", "coupons",
                 "coupon_redemptions", "demographics"]:
        path = config.DATA_RAW / f"{name}.parquet"
        if path.exists():
            con.execute(
                f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_parquet(?)",
                [str(path)])

    ddl = (config.SQL_DIR / "01_build_model.sql").read_text()
    con.execute(ddl)

    n = con.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    hh = con.execute("SELECT COUNT(*) FROM dim_household").fetchone()[0]
    bk = con.execute("SELECT COUNT(*) FROM fct_basket").fetchone()[0]
    print(f"[warehouse] model built: {n:,} lines, {hh:,} households, {bk:,} baskets")


def run_all(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    """Run every .sql in sql/queries/ and write results to CSV."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out: dict[str, pd.DataFrame] = {}
    for path in sorted(QUERY_DIR.glob("*.sql")):
        sql = path.read_text()
        try:
            df = con.execute(sql).df()
        except Exception as exc:  # pragma: no cover - surfaced to the operator
            print(f"[warehouse]   {path.name}: FAILED - {exc}", file=sys.stderr)
            raise
        df.to_csv(RESULTS_DIR / f"{path.stem}.csv", index=False)
        out[path.stem] = df
        print(f"[warehouse]   {path.name:45s} -> {len(df):>6,} rows")
    return out


def main() -> int:
    con = connect()
    build(con)
    print()
    run_all(con)
    con.close()
    print(f"\n[warehouse] results in {RESULTS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
