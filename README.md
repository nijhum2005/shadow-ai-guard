# shadow-ai-guard

# Shadow AI Guard

A free, open-source tool that shows small organizations which AI tools their people use, and (in later phases) warns them before sensitive data leaks into those tools.

## Why this exists

Employees paste company data into ChatGPT, Claude, Copilot and other AI tools. Enterprise products that catch this cost tens of thousands per year, so schools, clinics, NGOs and small businesses have no visibility. This project aims to be a free, self-hosted, privacy-respecting alternative.

## Current status: Phase 1 (in progress)

- [x] AI service database (32 services, `ai_services.yaml`)
- [x] Domain matcher that rejects look-alikes (`notchatgpt.com`) and shared domains (`mail.google.com`)
- [x] Realistic synthetic DNS log generator
- [x] DuckDB ingestion with hashed device IDs and hourly aggregation
- [x] Usage report (top services, busiest hours)
- [x] Real data from Pi-hole
- [x] "New AI service this week" report
- [x] Windows DNS cache importer (snapshot of real data, found GitHub Copilot running in VS Code)

## How it works

```
DNS log -> matcher -> hashed devices + hourly counts -> DuckDB -> report
```

## Quick start

```
git clone https://github.com/nijhum2005/shadow-ai-guard.git
cd shadow-ai-guard
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python make_fake_log.py
python ingest.py
python report.py
```

## Privacy by design

- Raw IP addresses are never stored, only scrambled IDs
- Data is aggregated per hour
- Everything runs locally

## Limits

- DNS shows that a service was contacted, not how much data was sent
- Browsers using DNS over HTTPS can bypass DNS logging
- Browsers with Secure DNS enabled bypass local DNS logging (confirmed in testing on Windows)

## Roadmap

1. DNS ingestion and AI service database (current)
2. Sensitive-data detection engine
3. Browser extension and dashboards
4. Risk scoring, anomaly detection, analytics
5. Policy automation and packaging

## Using Pi-hole as the data source

```
cd pihole
# create pihole/.env containing: PIHOLE_PASSWORD=your-password
docker compose up -d
cd ..
docker exec pihole pihole-FTL sqlite3 -csv -header /etc/pihole/pihole-FTL.db "SELECT datetime(timestamp,'unixepoch','localtime') AS timestamp, client, domain FROM queries ORDER BY timestamp" | Out-File -Encoding utf8 pihole_log.csv
python ingest.py pihole_log.csv pihole.duckdb
python report.py pihole.duckdb
```