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

print("\nNew AI services (first seen in the last 7 days of data):")
new_services = con.execute("""
    WITH firsts AS (
        SELECT service, MIN(hour) AS first_hour FROM sightings GROUP BY service
    ),
    newest AS (
        SELECT MAX(hour) AS last_hour FROM sightings
    )
    SELECT f.service, f.first_hour AS first_seen
    FROM firsts f, newest n
    WHERE f.first_hour > n.last_hour - INTERVAL 7 DAY
    ORDER BY f.first_hour
""").fetchdf()
print(new_services if not new_services.empty else "None")