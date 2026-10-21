import sys
import hashlib
import duckdb
import pandas as pd
from matcher import load_services, build_lookup, find_service

csv_path = sys.argv[1] if len(sys.argv) > 1 else "fake_dns_log.csv"
db_path = sys.argv[2] if len(sys.argv) > 2 else "shadow_ai.duckdb"
print("Reading", csv_path, "and writing to", db_path)

lookup = build_lookup(load_services())
df = pd.read_csv(csv_path, encoding="utf-8-sig")

# 1. Label each row with an AI service (or nothing)
df["service"] = df["domain"].apply(lambda d: find_service(str(d), lookup))
df = df.dropna(subset=["service"])
if df.empty:
    print("No AI services found in this log.")
    raise SystemExit

# 2. Privacy: replace raw IP addresses with a scrambled ID
df["device"] = df["client"].apply(
    lambda ip: hashlib.sha256(("my-secret-salt" + str(ip)).encode()).hexdigest()[:8])

# 3. Round times down to the hour and count
df["hour"] = pd.to_datetime(df["timestamp"]).dt.floor("h")
sightings = df.groupby(["hour", "device", "service"]).size().reset_index(name="query_count")

# 4. Save to the database (delete the old table first, then create a fresh one)
con = duckdb.connect(db_path)
con.execute("DROP TABLE IF EXISTS sightings")
con.register("new_sightings", sightings)
con.execute("CREATE TABLE sightings AS SELECT * FROM new_sightings")
con.close()
print("Saved", len(sightings), "rows")