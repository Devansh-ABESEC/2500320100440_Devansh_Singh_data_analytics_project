"""Create SQLite star-schema DB from sql/schema.sql, load cleaned CSVs, and execute all SQL queries.

Outputs:
- data/student_warehouse.db
- reports/sql_results/<query_name>.csv
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
DB_PATH = PROJECT_ROOT / "data" / "student_warehouse.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
QUERIES_PATH = PROJECT_ROOT / "sql" / "queries.sql"
OUT_DIR = PROJECT_ROOT / "reports" / "sql_results"


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split sql/queries.sql into (query_name, sql_statement) pairs using `-- name:` markers."""
    pattern = re.compile(r"--\s*name:\s*([A-Za-z0-9_]+)\s*\n(.*?;)", re.DOTALL)
    matches = pattern.findall(sql_text)
    if not matches:
        raise ValueError("No named queries found in sql/queries.sql")
    return [(name.strip(), stmt.strip()) for name, stmt in matches]


def main() -> None:
    """Build SQLite database, load all 5 star-schema tables, and export query CSVs."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema_sql)

        table_order = [
            "dim_students",
            "dim_courses",
            "dim_terms",
            "dim_date",
            "fact_student_performance",
        ]
        for table in table_order:
            csv_path = CLEAN_DIR / f"{table}.csv"
            df = pd.read_csv(csv_path)
            df.to_sql(table, conn, if_exists="append", index=False)
            print(f"Loaded {table}: {len(df)} rows")

        conn.commit()

        queries = parse_named_queries(QUERIES_PATH.read_text(encoding="utf-8"))
        for name, stmt in queries:
            res_df = pd.read_sql_query(stmt, conn)
            out_csv = OUT_DIR / f"{name}.csv"
            res_df.to_csv(out_csv, index=False)
            print(f"Executed {name} -> {out_csv.name} ({len(res_df)} rows)")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
