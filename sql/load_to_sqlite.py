"""Load the simulation output into a local SQLite database (sql/traction.db)."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "sql" / "traction.db"


def main():
    ts = pd.read_csv(ROOT / "data" / "processed" / "timeseries_all_scenarios.csv")
    dim = pd.read_csv(ROOT / "data" / "processed" / "dim_scenario.csv")
    ts["converged"] = ts["converged"].astype(int)

    with sqlite3.connect(DB) as con:
        con.executescript((ROOT / "sql" / "schema.sql").read_text())
        dim.to_sql("dim_scenario", con, if_exists="append", index=False)
        ts.to_sql("fact_timeseries", con, if_exists="append", index=False)
        n = con.execute("SELECT COUNT(*) FROM fact_timeseries").fetchone()[0]
    print(f"Loaded {n} rows into {DB.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
