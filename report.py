import duckdb

con = duckdb.connect("shadow_ai.duckdb")

print("\nMost used AI services:")
print(con.execute("""
    SELECT service, COUNT(DISTINCT device) AS devices, SUM(query_count) AS queries
    FROM sightings GROUP BY service ORDER BY queries DESC
""").fetchdf())

print("\nBusiest hours of the day:")
print(con.execute("""
    SELECT hour(hour) AS hour_of_day, SUM(query_count) AS queries
    FROM sightings GROUP BY 1 ORDER BY 1
""").fetchdf())