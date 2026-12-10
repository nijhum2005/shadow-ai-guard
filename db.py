import duckdb


def ensure_tables(path="live.duckdb"):
    """Create the three tables if they don't exist yet."""
    con = duckdb.connect(path)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS devices (device VARCHAR, department VARCHAR)")
        con.execute("CREATE TABLE IF NOT EXISTS sightings (hour TIMESTAMP, device VARCHAR, service VARCHAR, query_count BIGINT)")
        con.execute("CREATE TABLE IF NOT EXISTS detections (ts TIMESTAMP, service VARCHAR, department VARCHAR, type VARCHAR, severity VARCHAR, detector VARCHAR)")
    finally:
        con.close()