import hashlib
import duckdb
import pandas as pd
from matcher import load_services, build_lookup, find_service

lookup = build_lookup(load_services())
df = pd.read_csv("fake_dns_log.csv")

# 1. Label each row with an AI service (or nothing)
df["service"] = df["domain"].apply(lambda d: find_service(d, lookup))
df = df.dropna(subset=["service"])

# 2. Privacy: replace raw IP addresses with a scrambled ID
df["device"] = df["client"].apply(
    lambda ip: hashlib.sha256(("my-secret-salt" + ip).encode()).hexdigest()[:8])

# 3. Round times down to the hour and count
df["hour"] = pd.to_datetime(df["timestamp"]).dt.floor("h")
sightings = df.groupby(["hour", "device", "service"]).size().reset_index(name="query_count")

# 4. Save to the database (delete the old table first, then create a fresh one)
con = duckdb.connect("shadow_ai.duckdb")
con.execute("DROP TABLE IF EXISTS sightings")
con.register("new_sightings", sightings)
con.execute("CREATE TABLE sightings AS SELECT * FROM new_sightings")
con.close()
print("Saved", len(sightings), "rows")