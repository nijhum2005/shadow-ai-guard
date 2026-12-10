
import sys
import hashlib
from pathlib import Path
from datetime import datetime

import duckdb
import pandas as pd
from db import ensure_tables

from matcher import load_services, build_lookup, find_service
from settings import device_id


CSV_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("fake_dns_log.csv")
DB_PATH = sys.argv[2] if len(sys.argv) > 2 else "live.duckdb"


def main():
    if not CSV_PATH.exists():
        raise SystemExit(f"CSV file not found: {CSV_PATH}")

    # Identify the exact file so repeated imports can be skipped.
    source_hash = hashlib.sha256(CSV_PATH.read_bytes()).hexdigest()

    df = pd.read_csv(CSV_PATH, encoding="utf-8-sig")

    required = {"timestamp", "client", "domain"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"Missing CSV columns: {sorted(missing)}")

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["timestamp", "client", "domain"]).copy()

    lookup = build_lookup(load_services())
    df["service"] = df["domain"].apply(
        lambda domain: find_service(str(domain), lookup)
    )
    df = df.dropna(subset=["service"]).copy()

    if df.empty:
        raise SystemExit("No recognised AI services found in this CSV.")

    # Hash client identifiers. Never store their original values.
    df["device"] = df["client"].apply(device_id)
    df["hour"] = df["timestamp"].dt.floor("h")

    aggregated = (
        df.groupby(["hour", "device", "service"])
        .size()
        .reset_index(name="query_count")
    )

    ensure_tables(DB_PATH)
    con = duckdb.connect(DB_PATH)

    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS dns_imports (
                source_hash VARCHAR PRIMARY KEY,
                source_file VARCHAR,
                imported_at TIMESTAMP,
                rows_imported BIGINT
            )
        """)

        already_imported = con.execute(
            "SELECT 1 FROM dns_imports WHERE source_hash = ?",
            [source_hash]
        ).fetchone()

        if already_imported:
            print("This exact CSV has already been imported. No changes made.")
            return

        con.execute("BEGIN TRANSACTION")

        con.register("new_sightings", aggregated)

        # Register new devices without overwriting existing departments.
        con.execute("""
            INSERT INTO devices (device, department)
            SELECT DISTINCT n.device, 'Unknown'
            FROM new_sightings n
            WHERE NOT EXISTS (
                SELECT 1 FROM devices d WHERE d.device = n.device
            )
        """)

        # Add counts to existing hourly records, or create new records.
        con.execute("""
            MERGE INTO sightings AS target
            USING new_sightings AS source
            ON target.hour = source.hour
               AND target.device = source.device
               AND target.service = source.service
            WHEN MATCHED THEN UPDATE SET
                query_count = target.query_count + source.query_count
            WHEN NOT MATCHED THEN INSERT
                (hour, device, service, query_count)
                VALUES (
                    source.hour,
                    source.device,
                    source.service,
                    source.query_count
                )
        """)

        con.execute("""
            INSERT INTO dns_imports
            VALUES (?, ?, ?, ?)
        """, [
            source_hash,
            CSV_PATH.name,
            datetime.now(),
            len(df)
        ])

        con.execute("COMMIT")

        print("Import successful.")
        print("Source:", CSV_PATH.name)
        print("Recognised DNS events:", len(df))
        print("Hourly records processed:", len(aggregated))
        print("Database:", DB_PATH)

    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


if __name__ == "__main__":
    main()
