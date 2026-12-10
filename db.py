
from pathlib import Path

import duckdb


def ensure_tables(path="live.duckdb"):
    """Create the tables required for live DNS ingestion."""
    con = duckdb.connect(path)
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
    """Generate the demonstration database automatically on first launch."""
    db_path = Path(path)

    if db_path.exists():
        return

    from make_demo_data import build

    tables = build()

    con = duckdb.connect(str(db_path))
    try:
        for name, df in tables.items():
            con.register("demo_data", df)
            con.execute(
                f"CREATE TABLE {name} AS SELECT * FROM demo_data"
            )
            con.unregister("demo_data")
    finally:
        con.close()
