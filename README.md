# Shadow AI Guard

A free, open-source tool that shows small organizations which AI tools their people use, and warns them before sensitive data is pasted into those tools.

## Why this exists

Employees paste company data into ChatGPT, Claude, Copilot and other AI tools. Enterprise products that catch this cost tens of thousands per year, so schools, clinics, NGOs and small businesses have no visibility. This project aims to be a free, self-hosted, privacy-respecting alternative.

## Status

| Part | Status |
|---|---|
| AI service database (32 services) and domain matcher | Working |
| Realistic synthetic DNS log generator | Working |
| DNS log import: Pi-hole export and Windows DNS cache snapshot | Working |
| Usage report: top services, busiest hours, new services | Working |
| Sensitive-data detector (keys, tokens, passwords, emails, cards) with precision and recall evaluation | Working |
| Local detector API that logs types only, never the text | Working |
| Chrome extension: warns on paste, "redact and continue" | Working (tested on ChatGPT) |
| Dashboard (Streamlit, synthetic demo data) | Working |
| Risk scoring framework | Built; 3 of 32 services rated, 2 fully vetted |
| Hardening: private device key, detector service limited to the extension | Done |
| Analytics: department risk, anomalies, what-if simulator, forecast | Planned |
| Policy automation: Pi-hole block lists, policy draft | Planned |
| ML detection, upload checks, source-code detection | Planned |

A real finding from testing: the Windows DNS cache importer found GitHub Copilot running inside VS Code, a tool the user had not thought of as "AI usage".

## How it works

```
DNS log -> matcher -> hashed devices + hourly counts -> DuckDB -> report

Pasted text -> Chrome extension -> local detector API -> warning / redaction
                                                      -> detections log (types only)
```

## Quick start (Windows)

```
git clone https://github.com/nijhum2005/shadow-ai-guard.git
cd shadow-ai-guard
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python make_settings.py
```

**1. Usage report with synthetic data**

```
python make_fake_log.py
python ingest.py
python report.py
```

**2. Detector tests**

```
python try_detector.py
python eval_detector.py
```

**3. Detector API and browser extension**

Load the extension first: open `chrome://extensions`, turn on Developer mode, click Load unpacked, and choose the `extension` folder. Copy the extension's ID and add it to `settings.local.json` (created by `python make_settings.py`):

```
{
  "device_key": "(generated for you, leave as is)",
  "extension_id": "paste-the-id-here"
}
```

Then start the service:

```
uvicorn api:app --host 127.0.0.1 --port 8765
```

Paste fake sensitive text into an AI site to see the warning.

**4. Dashboard with demo data**

```
python make_demo_data.py
streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8600
```

**4. Dashboard with demo data**

```
python make_demo_data.py
streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8600
```

```
uvicorn api:app --host 127.0.0.1 --port 8765
```

Then open `chrome://extensions`, turn on Developer mode, click Load unpacked, and choose the `extension` folder. Paste fake sensitive text into an AI site to see the warning.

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

## Using the Windows DNS cache (snapshot)

```
Get-DnsClientCache | Select-Object Entry, Name, Type, TimeToLive | Export-Csv dns_cache.csv -NoTypeInformation -Encoding UTF8
python ingest_dns_cache.py
python report.py real_ai.duckdb
```

The cache only holds recent lookups, so this is a snapshot, not a full history.

## Privacy by design

- Raw IP addresses are never stored in the usage database, only scrambled IDs (HMAC with a private key kept in `settings.local.json`, which is never committed)
- Usage is aggregated per device, service and hour
- The detections log has no column that could hold pasted text
- The dashboard shows per-device averages by department and hides departments with fewer than 5 devices; there are no per-person rankings
- Everything runs locally, and the detector service only accepts calls from the extension

## Known limits

- DNS shows that a service was contacted, not how much data was sent
- A browser with Secure DNS turned on bypasses DNS logging
- The extension checks pasted text only, not typing, drag and drop or file uploads; "Paste anyway" is always possible, and if the service is off, pastes go through
- The detector uses pattern rules and can miss unusual secrets; its accuracy figures come from a small hand-written set
- The dashboard shows synthetic demo data