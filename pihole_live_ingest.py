"""Live, read-only Pi-hole DNS ingestion for Shadow AI Guard."""

import logging
import os
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

import duckdb

from db import ensure_tables
from matcher import load_services, build_lookup, find_service
from settings import device_id


logger = logging.getLogger(__name__)

DB_PATH = os.environ.get("SHADOW_AI_GUARD_DB", "live.duckdb")
PIHOLE_DB = os.environ.get("PIHOLE_DB", "/pihole/pihole-FTL.db")
POLL_SECONDS = max(1, int(os.environ.get("PIHOLE_POLL_SECONDS", "3")))

# Remembers the last processed query, so restarts don't count it twice.
STATE = Path(DB_PATH).with_name("last_id.txt")

# Shared lock for DuckDB operations.
DB_LOCK = threading.RLock()

_stop_event = threading.Event()
_worker_thread = None
_last_id = 0
_LOOKUP = None


def _get_lookup():
    global _LOOKUP

    if _LOOKUP is None:
        _LOOKUP = build_lookup(load_services())

    return _LOOKUP


def _sqlite_connection():
    """Open the Pi-hole database in read-only mode."""
    path = Path(PIHOLE_DB)

    if not path.exists():
        raise FileNotFoundError(f"Pi-hole database not found: {PIHOLE_DB}")

    uri = path.resolve().as_uri() + "?mode=ro"

    return sqlite3.connect(uri, uri=True, timeout=5)


def _table_columns(connection, table):
    """Return the column names for a SQLite table."""
    rows = connection.execute(f'PRAGMA table_info("{table}")').fetchall()

    return {row[1] for row in rows}


def _read_new_queries():
    """
    Read new Pi-hole queries using the standard FTL tables:
    query_storage, domain_by_id and client_by_id.
    """
    connection = _sqlite_connection()

    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        missing = {"query_storage", "domain_by_id", "client_by_id"} - tables

        if missing:
            raise RuntimeError(
                "Pi-hole database is missing tables: "
                + ", ".join(sorted(missing))
            )

        query_columns = _table_columns(connection, "query_storage")
        domain_columns = _table_columns(connection, "domain_by_id")
        client_columns = _table_columns(connection, "client_by_id")

        if not {"timestamp", "domain", "client"}.issubset(query_columns):
            raise RuntimeError(
                "Unexpected query_storage schema: "
                + str(sorted(query_columns))
            )

        if not {"id", "domain"}.issubset(domain_columns):
            raise RuntimeError(
                "Unexpected domain_by_id schema: "
                + str(sorted(domain_columns))
            )

        if not {"id", "ip"}.issubset(client_columns):
            raise RuntimeError(
                "Unexpected client_by_id schema: "
                + str(sorted(client_columns))
            )

        id_column = "id" if "id" in query_columns else "rowid"

        sql = f"""
            SELECT q.{id_column}, q.timestamp, d.domain, c.ip
            FROM query_storage AS q
            JOIN domain_by_id AS d ON q.domain = d.id
            JOIN client_by_id AS c ON q.client = c.id
            WHERE q.{id_column} > ?
            ORDER BY q.{id_column}
            LIMIT 5000
        """

        return connection.execute(sql, (_last_id,)).fetchall()

    finally:
        connection.close()


def _save_queries(rows):
    """Anonymise clients and save recognised AI usage to DuckDB."""
    global _last_id

    if not rows:
        return

    grouped = {}
    newest_id = _last_id

    for query_id, timestamp, domain, client_ip in rows:
        newest_id = max(newest_id, int(query_id))

        if not domain or not client_ip:
            continue

        service = find_service(str(domain), _get_lookup())

        if not service:
            continue

        try:
            hour = datetime.fromtimestamp(float(timestamp)).replace(
                minute=0, second=0, microsecond=0
            )
        except (TypeError, ValueError, OSError):
            continue

        # Store a private hashed device ID, never the original IP.
        device = device_id(str(client_ip))

        key = (hour, device, str(service))
        grouped[key] = grouped.get(key, 0) + 1

    if grouped:
        ensure_tables(DB_PATH)

        with DB_LOCK:
            con = duckdb.connect(DB_PATH)

            try:
                # Save the whole batch or nothing.
                con.execute("BEGIN TRANSACTION")

                for (hour, device, service), count in grouped.items():
                    con.execute(
                        """
                        INSERT INTO devices (device, department)
                        SELECT ?, 'Unknown'
                        WHERE NOT EXISTS (
                            SELECT 1 FROM devices WHERE device = ?
                        )
                        """,
                        [device, device]
                    )

                    con.execute(
                        """
                        INSERT INTO sightings
                            (hour, device, service, query_count)
                        VALUES (?, ?, ?, ?)
                        """,
                        [hour, device, service, count]
                    )

                con.execute("COMMIT")

            finally:
                con.close()

        logger.info(
            "Pi-hole ingestion saved %s recognised AI usage groups.",
            len(grouped)
        )

    # Only advance after everything above has succeeded.
    _last_id = newest_id
    STATE.write_text(str(_last_id))


def _worker():
    """Poll Pi-hole continuously for new DNS queries."""
    logger.info("Pi-hole live ingestion worker started.")

    while not _stop_event.is_set():
        try:
            _save_queries(_read_new_queries())

        except FileNotFoundError as exc:
            logger.warning("%s", exc)

        except Exception:
            logger.exception("Pi-hole ingestion error.")

        _stop_event.wait(POLL_SECONDS)

    logger.info("Pi-hole live ingestion worker stopped.")


def start_worker():
    """Start the background ingestion worker once."""
    global _worker_thread, _last_id

    if _worker_thread and _worker_thread.is_alive():
        return

    if STATE.exists():
        try:
            _last_id = int(STATE.read_text())
        except ValueError:
            logger.warning("Ignoring unreadable %s", STATE)

    _stop_event.clear()

    _worker_thread = threading.Thread(
        target=_worker,
        name="pihole-live-ingestion",
        daemon=True
    )

    _worker_thread.start()


def stop_worker():
    """Stop the background ingestion worker."""
    _stop_event.set()

    if _worker_thread and _worker_thread.is_alive():
        _worker_thread.join(timeout=10)