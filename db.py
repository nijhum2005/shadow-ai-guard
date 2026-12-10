
from pathlib import Path

import duckdb


def ensure_tables(path="live.duckdb"):
    """Create the tables required for live DNS ingestion."""
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(db_path))
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                device VARCHAR,
                department VARCHAR
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sightings (
                hour TIMESTAMP,
                device VARCHAR,
                service VARCHAR,
                query_count BIGINT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS detections (
                ts TIMESTAMP,
                service VARCHAR,
                department VARCHAR,
                type VARCHAR,
                severity VARCHAR,
                detector VARCHAR
            )
        """)
    finally:
        con.close()


def ensure_demo_database(path="demo.duckdb"):
    """Create synthetic demonstration data only when the database is missing."""
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Never overwrite an existing database or its recorded detections.
    if db_path.exists():
        return

    from make_demo_data import build

    tables = build()

    con = duckdb.connect(str(db_path))
    try:
        for name, df in tables.items():
            con.register("demo_data", df)
            try:
                con.execute(
                    f"CREATE TABLE {name} AS SELECT * FROM demo_data"
                )
            finally:
                con.unregister("demo_data")
    finally:
        con.close()
