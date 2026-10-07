import hashlib
import duckdb
import pandas as pd
from datetime import datetime
from matcher import load_services, build_lookup, find_service

lookup = build_lookup(load_services())
df = pd.read_csv("dns_cache.csv", encoding="utf-8-sig")
print("Cache entries read:", len(df))

df = df.drop_duplicates(subset="Entry")
print("Unique domains:", len(df))

df["service"] = df["Entry"].apply(lambda d: find_service(str(d), lookup))
matched = df.dropna(subset=["service"]).copy()
print("Matched AI domains:", len(matched))

if matched.empty:
    print("No AI services found. Run the lookup and export again, back to back.")
    raise SystemExit

# Privacy: one scrambled ID for this PC, never the real name
device = hashlib.sha256(("my-secret-salt" + "this-pc").encode()).hexdigest()[:8]
now_hour = pd.Timestamp(datetime.now()).floor("h")

sightings = matched.groupby("service").size().reset_index(name="query_count")
sightings["hour"] = now_hour
sightings["device"] = device
sightings = sightings[["hour", "device", "service", "query_count"]]

con = duckdb.connect("real_ai.duckdb")
con.execute("DROP TABLE IF EXISTS sightings")
con.register("new_sightings", sightings)
con.execute("CREATE TABLE sightings AS SELECT * FROM new_sightings")
con.close()

print("Saved", len(sightings), "rows to real_ai.duckdb")
print(sightings[["service", "query_count"]].to_string(index=False))