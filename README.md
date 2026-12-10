# Shadow AI Guard

**See which AI tools your people are using, and get a warning before they paste something sensitive into one.**

Shadow AI Guard is a free, self-hosted tool for small organisations: schools, clinics, NGOs, small businesses, anywhere people use ChatGPT or Claude or Copilot every day but nobody has the budget for an enterprise security product. It runs on one computer with Docker, keeps its data on that computer, and is MIT licensed.

It's a prototype and I'm still building it. I've tried to be straight in this README about what works, what's rough and what's missing.

## Why I built it

Two questions kept coming up. Which AI tools are people at work actually using? And what are they putting into them? Enterprise products answer both, at enterprise prices. I wanted something a school's IT person could run on a spare PC.

It also turned out that "AI usage" is wider than a list of websites. During testing, the Windows DNS cache importer picked up GitHub Copilot traffic coming from VS Code. Nobody had opened a chatbot; the AI was just built into an editor. Finding that kind of thing is a big part of why the DNS side exists.

## What it does

There are two halves, and they share one database.

**1. Usage discovery.** Pi-hole (it runs in Docker next to the app) logs DNS lookups from your network. Shadow AI Guard reads that log, matches the domains against a list of 32 AI services (`ai_services.yaml`), and records how often each device talked to each service, hour by hour. Device addresses are scrambled before anything is stored.

**2. Paste and upload protection.** A Chrome/Edge extension checks text before it's pasted into a supported AI website, and checks files before they're uploaded. If it finds something like a password, an API key or a card number, it shows a warning and offers to redact it. Only the *type* of thing found is recorded, never the text itself.

On top of that there's a Streamlit dashboard, a risk rating for each AI tool, a generator for an acceptable-use policy and Pi-hole block lists, and a monthly report.

```text
Devices ---DNS---> Pi-hole --> AI service matcher --+
                                                    +--> DuckDB --> Dashboard
Browser extension --> Local detector API -----------+              Monthly report
                                                                   Policy drafts
```

## Quick start (Windows)

You need Windows, Docker Desktop, and Chrome or Edge. You don't need Python or Git.

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. On the GitHub page choose **Code → Download ZIP**, then unzip it somewhere.
3. Double-click **`START.bat`**.

The launcher checks that Docker is installed and running (it will try to start Docker Desktop for you), creates a `.env` file with a random Pi-hole password if you don't have one, builds the containers and waits for the dashboard and API to answer. The first run takes a few minutes while Docker builds the image.

Prefer a terminal, or not on Windows? This does the same job. Create a `.env` file containing `PIHOLE_PASSWORD=pick-something` first.

```bash
docker compose up -d --build
```

When it's running:

| What | Where |
|---|---|
| Dashboard | http://127.0.0.1:8600 |
| Detector API (and its test page) | http://127.0.0.1:8766 and `/docs` |
| Pi-hole admin | http://127.0.0.1:8080/admin |

To stop everything, double-click **`STOP.bat`** (or run `docker compose down`). Your data stays in the `data/` and `pihole/etc-pihole/` folders.

A few things worth knowing before you start:

- **The dashboard is empty at first.** The Docker setup runs in live mode, so it only shows real traffic. If you just want to look around, use the demo data below.
- **Pi-hole needs port 53.** If something else on your machine is using it, Docker will say so and the launcher will stop.
- **Timezone.** `docker-compose.yml` sets `TZ` to `Australia/Melbourne` in three places. Change them if you're somewhere else, because usage is grouped by local hour.

## See it with demo data

If you'd rather see the dashboard full of data before setting anything up, you can run it on its own with made-up numbers. You'll need Python 3.12.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run dashboard.py
```

The first run builds `demo.duckdb`: 90 days of activity from 63 imaginary devices across six departments (Admin, Teaching, Science, IT, Finance, Library), with about 3,000 sensitive pastes and four unusual-activity spikes planted on purpose so the detector has something to find. None of it is real.

## Install the browser extension

1. Open `chrome://extensions` (or `edge://extensions`) and switch on **Developer mode**.
2. Click **Load unpacked** and choose the `extension` folder from this project.
3. Open the extension's options page and type the department this computer belongs to, for example `Finance`. That's only used to group warnings on the dashboard. It's never tied to a person.

The extension talks to the detector at `127.0.0.1:8766`, so the Docker stack (or `uvicorn`, see below) has to be running on the same computer.

It runs on 13 site patterns: ChatGPT, Claude, Gemini, Perplexity, DeepSeek, Microsoft Copilot (both the consumer and Microsoft 365 sites), Mistral Le Chat, Grok, Poe, Character.AI, Meta AI and Hugging Face Chat. I've only properly tested it on ChatGPT.

When you paste text of eight characters or more, the extension holds the paste back, sends the text to your local detector, and then either lets it through or shows a banner with three choices: **Redact and continue**, **Paste anyway** or **Cancel**. File uploads work the same way, with **Upload anyway** or **Cancel upload**. If the detector isn't running, the paste or upload is blocked rather than waved through, and you get a message telling you to check it.

## Monitoring real devices

Paste protection works on any machine that has the extension and a local detector. DNS monitoring works across the network, but only for devices that actually use Pi-hole for DNS.

To point a device at it, set the device's DNS server (or your router's DHCP DNS setting) to the IP address of the computer running Shadow AI Guard. From then on, the detector polls Pi-hole's database every few seconds, matches the domains, and saves hourly counts. It remembers where it got up to in `data/last_id.txt`, so restarting doesn't count anything twice.

I haven't tested this properly with several devices yet, so treat it as a work in progress. Also note that a browser with Secure DNS (DNS over HTTPS) turned on skips Pi-hole completely, and so does a VPN.

## What it detects

The detector is pattern-based and runs entirely on your machine. It currently looks for 16 kinds of thing.

| Severity | What |
|---|---|
| High | AWS access keys, GitHub tokens, OpenAI-style `sk-` keys, Stripe keys, Slack tokens, Google API keys, private keys, JWTs, database connection strings that contain a password |
| High | Passwords and secrets, in forms like `password: abc123xyz` or "my password is hunter2secret" |
| High | Payment card numbers (checked with the Luhn algorithm, so random digits don't count) |
| High | Australian Tax File Numbers and Medicare numbers, and IBANs (all checksum-verified) |
| Medium | Email addresses |
| Medium | Long random-looking strings that might be keys (an entropy check) |

TFNs and Medicare numbers are only flagged when the words "TFN" or "Medicare" sit right next to the number. A bare nine-digit number is far too common (order numbers, phone numbers) to flag on its checksum alone.

Redaction swaps each finding for a label, so `jane.doe@school.edu.au` becomes `[REDACTED:email]`.

**Files.** The extension can scan 29 file types: plain text and code formats (`.txt`, `.csv`, `.json`, `.md`, `.py`, `.env`, `.sql` and so on), plus `.pdf`, `.docx`, `.xlsx`, `.pptx`, `.ods`, `.eml` and `.zip`. There are limits to keep things safe: 25 MB per file, 200 pages or slides, and for zips at most 20 files, 5 MB unpacked and two levels of nesting. Encrypted PDFs and zips are refused. If a file can't be read, the upload is blocked instead of skipped.

I tested the detector on a small set of samples I wrote myself (`python eval_detector.py`). It scores 100% precision and recall with no false alarms on 25 clean texts, which looks great but says more about the size of the test set than about the detector. Real text is messier.

## What gets stored

| Table | What's in it |
|---|---|
| `sightings` | hour, hashed device ID, AI service, number of DNS queries |
| `devices` | hashed device ID, department |
| `detections` | time, AI service, department, type of finding, severity, which detector caught it |

- The pasted text is never stored, only the type of finding.
- Raw IP addresses never go into Shadow AI Guard's database. Each device ID is an HMAC-SHA256 hash, shortened to 8 characters, made with a private key that is generated on first run and kept in `settings.local.json`. That makes devices pseudonymous, not anonymous. **Keep that file private and back it up**: with a new key, every device would look like a new one.
- Pi-hole keeps its own query log, with real addresses and domains, in `pihole/etc-pihole/`. Shadow AI Guard only reads it, but you should treat that folder as private too.
- Departments with fewer than five devices are hidden on the dashboard, and the dashboard doesn't rank individuals.

## The dashboard

Choose a 7, 30 or 90 day window. You get:

- AI queries, services seen, active devices and sensitive pastes caught, with pastes per 1,000 queries
- usage over time, top services, usage by department, and AI services that are new in the last 14 days
- **Risk by tool**: each service's rating, its share of usage, and which unrated tools to research next
- **Department risk index**: 60% how risky their tools are, 40% how often they paste sensitive data. Those weights are my own choice, not an established standard
- **What if we block some tools?** Pick tools and see who'd be affected and how much risk goes away (a best-case estimate)
- **Unusual activity**: a device that used far more AI than normal for that hour of the day, such as a burst at 2am
- **Did the staff training work?** Sensitive pastes per 1,000 queries before and after a date, with a 95% range. In the demo data the drop is planted, and a real organisation without a control group couldn't prove cause and effect from this
- **Where is usage heading?** Three scenarios for the next eight weeks, backtested against past weeks

The detector API also has `GET /risk/summary`, which rates the organisation and each department by the average severity of findings over 30 days (Low, Moderate, High or Critical). It's an exposure indicator, not a breach probability.

## Rating tools and drafting a policy

`risk_factors.csv` holds my research on each service: how long it keeps your data, whether it trains on it, its breach history, what admin controls it offers, and where the company is based, with a source link and the date I checked. Each of the first four is rated 0 (low risk) to 3, and they're combined into a score out of 100 (training counts for 30%, retention 25%, controls 15%, breach 15%, jurisdiction 15%). Under 35 is **Allow**, 35 to 64 is **Restrict**, 65 and up is **Block**.

Right now 15 of the 32 services have been rated. The other 17 show as **Vet first**, and until someone checks them they're scored as if the answer were the worst case. The ratings describe free or personal plans. If your organisation pays for a business plan, record it in `decisions.csv` and that tool becomes **Approved** on that plan only, scored using the matching row (such as "ChatGPT Business").

From those decisions you can generate:

```powershell
python policy.py demo.duckdb                       # block lists and Pi-hole commands, with an impact estimate
python policy_doc.py "Your Organisation"           # a draft acceptable-use policy
python monthly_report.py 2026-10 demo.duckdb "Your Organisation"   # one-page HTML report for a manager
```

Everything lands in `policy_out/` (and `report_2026-10.html` for the report). Nothing is applied automatically. The block list never includes broad domains like `google.com` or `microsoft.com`, because blocking them would break ordinary work, and the generated Pi-hole regexes match a domain and its subdomains but not look-alikes such as `notchatgpt.com`. Please read the files and check Pi-hole's query log after adding rules. The policy is a draft starting point, not legal advice.

## Other ways to feed it data

**A CSV of DNS logs** with `timestamp`, `client` and `domain` columns:

```powershell
python ingest.py my_log.csv
python report.py live.duckdb
```

Importing the same file twice is detected and skipped. `python make_fake_log.py` creates a fake one to practise with.

**A Windows DNS cache snapshot.** This is a quick way to see what one PC has looked up recently:

```powershell
Get-DnsClientCache | Select-Object Entry, Name, Type, TimeToLive | Export-Csv dns_cache.csv -NoTypeInformation -Encoding UTF8
python ingest_dns_cache.py
python report.py real_ai.duckdb
```

The cache only holds recent lookups, so it's a snapshot, not monitoring. Each run replaces the previous result in `real_ai.duckdb`, and it isn't connected to the dashboard.

## Running without Docker

Handy for development. Set up the virtual environment as in the demo section, then run the detector:

```powershell
uvicorn api:app --host 127.0.0.1 --port 8766
```

Without Pi-hole you'll see repeated warnings that the Pi-hole database wasn't found. That's expected and harmless. To view what the extension records, start the dashboard in live mode:

```powershell
$env:SHADOW_AI_GUARD_DB = "live.duckdb"
$env:SHADOW_AI_GUARD_MODE = "live"
streamlit run dashboard.py
```

The API has these endpoints: `GET /health`, `POST /scan` (text), `POST /scan-file` (base64 file), `GET /detections/summary` and `GET /risk/summary`. From a browser it only accepts requests from the extension or its own `/docs` page.

The little test scripts print PASS or FAIL lines:

```powershell
python try_detector.py
python eval_detector.py
python try_matcher.py
python try_risk.py
python try_policy.py
python try_forecast.py
```

## What's in the box

| Path | What it is |
|---|---|
| `api.py`, `detector.py` | the local detector API and the pattern matching behind it |
| `extension/` | the Chrome/Edge extension (Manifest V3) |
| `file_scanner/extract.py` | pulls text out of PDFs, Office files, emails and zips |
| `pihole_live_ingest.py` | reads Pi-hole's database in the background |
| `matcher.py`, `ai_services.yaml` | matches domains to AI services |
| `dashboard.py`, `analytics.py` | the dashboard and the maths behind it |
| `risk.py`, `risk_factors.csv`, `decisions.csv` | tool ratings and your decisions |
| `policy.py`, `policy_doc.py`, `monthly_report.py` | block lists, policy draft, monthly report |
| `docker-compose.yml`, `START.bat`, `STOP.bat` | the Docker setup and the Windows launchers |

Built with Python, FastAPI, DuckDB, pandas and Streamlit, plus JavaScript for the extension, and Pi-hole and Docker Compose for the DNS side.

## Known limitations

This is a learning project, and not a certified DLP or CASB product. Please read this list before relying on it.

- DNS shows that a service was contacted, not what was sent to it.
- The extension checks pastes and file-picker uploads only. Typed text and drag-and-drop uploads aren't checked, and neither are other websites or browsers.
- It's a warning, not a wall. **Paste anyway** and **Upload anyway** are there on purpose.
- Pattern matching misses what it hasn't been taught. It won't catch names, addresses or ordinary confidential text, and the random-string check can flag long IDs that are harmless.
- Scanned PDFs and images contain no text to read, so uploads of those are blocked. Older `.doc` and `.xls` files aren't supported.
- The extension and detector are tied to `127.0.0.1`, so paste protection is per computer. A shared detector for a whole network isn't built yet.
- Devices found through DNS start with the department "Unknown", and there's no screen for changing that yet. In live mode the department views will stay mostly empty until you update the `devices` table yourself.
- The dashboard has no login. It only listens on `127.0.0.1`, so anyone who can use that computer can see it. Put proper authentication in front of it before sharing it any wider.
- The tool ratings are my own reading of public policies, checked on the dates in `risk_factors.csv`. Vendors change their terms, so recheck before you rely on a rating.
- Everything on the demo dashboard is synthetic and says nothing about a real organisation.
- The launcher is Windows only, and the Docker setup needs Docker Desktop.

## What's next

- Test with several devices on one Pi-hole
- A way to assign devices to departments
- Drag-and-drop uploads and more browsers
- A simpler install that doesn't need Docker Desktop
- Rate the remaining 17 services
- Better deployment documentation

## Contributing

Suggestions, bug reports and pull requests are all welcome. Fork the repo, make a branch, try your change (the test scripts above are a good start) and open a pull request. If you've found a problem with the detector, a sample of text it got wrong is the most useful thing you can send. Please make it fake data!

## Disclaimer

Shadow AI Guard is provided as-is and shouldn't be your only control for protecting sensitive information. Check your own security, privacy, legal and compliance requirements before you deploy it.

## Licence

MIT. See [LICENSE](LICENSE).
