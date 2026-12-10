# Shadow AI Guard

**A free, open-source, self-hosted security tool that helps small organisations discover AI usage, monitor potential risks and prevent sensitive information from being shared with AI tools.**

Shadow AI Guard gives organisations visibility into the AI services being accessed across their networks and helps detect sensitive information before it is submitted through supported browser-based AI websites.

Built around cybersecurity, data analytics and privacy-focused monitoring, the project aims to make AI security more accessible to small organisations that cannot afford expensive enterprise security solutions.

---

## Why Shadow AI Guard?

Employees are increasingly using AI tools such as ChatGPT, Claude, Microsoft Copilot and Gemini in their everyday work.

But there is a problem: organisations often have little visibility into which AI services their employees are using or whether sensitive company information is being shared with them.

Enterprise security products can be expensive and difficult for smaller organisations to deploy.

Schools, clinics, NGOs and small businesses need more accessible ways to understand and manage these risks.

**Shadow AI Guard was built to address this gap.**

It provides a self-hosted approach to AI usage discovery, sensitive-data detection and risk analytics without requiring an expensive enterprise security platform.

## Features and project status

| Feature | Status |
|---|---|
| AI service database and domain matcher | Working |
| Synthetic DNS log generator | Working |
| DNS log ingestion and duplicate-import protection | Working |
| AI service usage reports | Working |
| Sensitive-data detection | Working |
| Email, password, token and payment-card detection | Working |
| Local detector API | Working |
| Detection metadata logging without storing pasted text | Working |
| Chrome/Edge browser extension | Working; tested on ChatGPT |
| Sensitive-text redaction | Working |
| Supported text-file upload scanning | Implemented; broader testing needed |
| Streamlit dashboard | Working with synthetic data |
| AI service risk scoring | Implemented |
| Department risk analytics | Working |
| Anomaly detection | Working with synthetic evaluation |
| Training-effect analysis | Working with synthetic data |
| What-if risk simulator | Working |
| Usage forecasting | Working |
| Policy engine and Pi-hole block-list drafts | Implemented; manual application required |
| Monthly HTML reporting | Implemented; further end-to-end verification needed |
| Acceptable-use policy generation | Implemented; further end-to-end verification needed |
| Broader file-format support | Planned |
| Business-plan risk ratings | Planned |
| Live multi-device deployment | Planned |
| Broader browser compatibility testing | Planned |

## How it works

Shadow AI Guard has two main data flows.

### 1. AI usage discovery

DNS logs are analysed to identify access to known AI services.

```text
DNS Logs
   |
   v
AI Domain Matcher
   |
   v
Hashed Device Identifiers
   |
   v
Hourly Usage Aggregation
   |
   v
DuckDB Database
   |
   v
Analytics and Dashboard
```

The system matches DNS requests against its AI service database, processes device identifiers and aggregates usage information for reporting.

### 2. Sensitive-data detection

The browser extension checks supported text before it is submitted to supported AI websites.

```text
Text Pasted into an AI Website
   |
   v
Browser Extension
   |
   v
Local Detector API
   |
   v
Sensitive-data Detection
   |
   +----> Warning
   |
   +----> Redaction
   |
   v
Detection Metadata Stored
```

When sensitive information is detected, the extension presents a warning and provides the available actions.

The detector records finding types and metadata rather than storing the original pasted text.

---

## Technology stack

| Area | Technology |
|---|---|
| Programming language | Python |
| API | FastAPI |
| Database | DuckDB |
| Data analysis | Pandas |
| Dashboard | Streamlit |
| Browser extension | JavaScript |
| Extension architecture | Chrome Extension Manifest V3 |
| DNS monitoring | Pi-hole, Windows DNS cache |
| Containerisation | Docker and Docker Compose |

---

## Quick start — Windows

### Requirements

- Python 3.12 or later
- Git
- Docker Desktop (for Docker deployment)
- Google Chrome or Microsoft Edge (for the browser extension)

### 1. Clone the repository

```powershell
git clone https://github.com/nijhum2005/shadow-ai-guard.git
cd shadow-ai-guard
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Generate local settings

```powershell
python make_settings.py
```

This creates `settings.local.json`, which contains local configuration and a private device key.

**Important:** Do not commit this file or share its contents.

---

## Running the project

### 1. Generate synthetic DNS data

Generate a demonstration DNS log:

```powershell
python make_fake_log.py
```

Import the generated data:

```powershell
python ingest.py
```

Generate a usage report:

```powershell
python report.py
```

The demonstration dataset is synthetic. It does not represent real employee activity.

### 2. Run detector and feature tests

Run the sensitive-data detector tests:

```powershell
python try_detector.py
python eval_detector.py
```

Additional tests:

```powershell
python try_risk.py
python try_policy.py
python try_forecast.py
python try_matcher.py
```

The detector evaluation uses a small, manually prepared dataset. Its results should not be interpreted as guaranteed real-world detection accuracy.

### 3. Start the detector API

Open a terminal and run:

```powershell
uvicorn api:app --host 127.0.0.1 --port 8766
```

The API will be available at:

`http://127.0.0.1:8766`

Interactive API documentation:

`http://127.0.0.1:8766/docs`

Keep this terminal running while using the browser extension.

### 4. Install the browser extension

1. Open `chrome://extensions` or `edge://extensions`.
2. Enable **Developer mode**.
3. Select **Load unpacked**.
4. Select the `extension` folder inside the project.
5. Open the extension's options page to configure its department.

The extension checks supported pasted text and supported text-file uploads before allowing the website to process them.

When sensitive information is detected, the user can review the warning and available actions.

The extension has been tested on ChatGPT. Broader browser and website compatibility testing is still required.

### 5. Start the dashboard

Open another terminal, activate the virtual environment and run:

```powershell
streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8601
```

Open the dashboard:

`http://127.0.0.1:8601`

The dashboard presents AI usage analytics and risk insights using demonstration data.

---

## Docker deployment

The repository includes a Dockerfile and Docker Compose configuration.

Make sure Docker Desktop is running, then execute:

```powershell
docker compose up -d --build
```

Check the running containers:

```powershell
docker compose ps
```

Stop the containers:

```powershell
docker compose down
```

### Docker ports

The Docker Compose configuration uses:

| Component | Port |
|---|---|
| Detector API | 8766 |
| Dashboard | 8600 |

The browser extension also uses port `8766`, matching the Docker detector API configuration.

The standalone Streamlit dashboard uses port `8601`.

---

## Using Pi-hole as a DNS source

Shadow AI Guard can use Pi-hole query logs as a source of AI service usage information.

### 1. Open the Pi-hole directory

```powershell
cd pihole
```

### 2. Create a `.env` file

Add your local Pi-hole password:

```text
PIHOLE_PASSWORD=your-password
```

Do not commit this file or share your password.

### 3. Start Pi-hole

```powershell
docker compose up -d
```

### 4. Return to the project root

```powershell
cd ..
```

### 5. Export DNS query data

```powershell
docker exec pihole pihole-FTL sqlite3 -csv -header /etc/pihole/pihole-FTL.db "SELECT datetime(timestamp,'unixepoch','localtime') AS timestamp, client, domain FROM queries ORDER BY timestamp" | Out-File -Encoding utf8 pihole_log.csv
```

**Privacy note:** Keep exported DNS logs private. They may contain information about devices and browsing activity.

---

## Using the Windows DNS cache

Windows DNS cache snapshots can also provide DNS observations.

Run PowerShell:

```powershell
Get-DnsClientCache |
Select-Object Entry, Name, Type, TimeToLive |
Export-Csv dns_cache.csv -NoTypeInformation -Encoding UTF8
```

Then run:

```powershell
python ingest_dns_cache.py
```

The Windows DNS cache contains recent lookups rather than a complete history. Therefore, this method provides a snapshot, not continuous monitoring.

---

## Analytics and risk insights

Shadow AI Guard explores several ways of turning AI usage data into actionable security insights.

### Department risk index

Combines AI tool risk with the sensitive-paste rate to estimate department-level risk.

The current demonstration uses:

- 60% tool risk
- 40% sensitive-paste rate

These weights are design choices, not scientifically established universal risk values.

### Anomaly detection

Identifies device-hours with unusually high DNS query activity compared with the expected activity for that hour.

The demonstration dataset includes four deliberately planted activity spikes. The detector identifies these spikes in the synthetic evaluation.

This demonstrates the detection method, not its accuracy in a real organisation.

### Training-effect analysis

Compares sensitive pastes per 1,000 queries before and after a simulated staff training date.

The demonstration includes a deliberately planted reduction in sensitive-paste activity.

Because the dataset is synthetic and does not include a control group, the result cannot establish that staff training causes a reduction in real-world data leaks.

### Usage forecasting

Uses historical AI service activity to estimate future usage patterns.

The forecasting module includes checks for different trends, short histories and incomplete weeks.

### What-if risk simulator

Allows organisations to explore how changes in AI service restrictions and approvals could affect their risk profile.

---

## Privacy by design

Privacy is a core design principle of Shadow AI Guard.

- Raw IP addresses are not stored in the usage database.
- Device identifiers are hashed using HMAC with a private key stored locally.
- Usage data is aggregated by device, service and hour.
- The detector records finding types and metadata rather than original pasted text.
- Department-level reporting avoids exposing individual employee rankings.
- Departments with fewer than five devices are hidden in relevant dashboard views.
- The project is designed to run locally and be self-hosted.

The unusual-activity view uses scrambled device identifiers where device-level investigation is necessary.

---

## Known limitations

Shadow AI Guard is an evolving prototype. It is not a certified enterprise DLP or CASB solution.

The following limitations should be considered before deployment:

- DNS logs show that a service was contacted, not what information was exchanged.
- Secure DNS, VPNs and other network configurations may reduce DNS visibility.
- The browser extension scans pasted text and supported text-file uploads.
- Unsupported file types and files larger than 1 MB are blocked rather than scanned.
- File upload behaviour has not been verified across every supported AI website.
- If the local detector API is unavailable, paste and file-upload attempts are blocked.
- Users may still choose to proceed when a warning provides a continue option.
- Pattern-based detection can miss unusual or previously unseen sensitive information.
- Evaluation results are based on a small, manually prepared dataset.
- Synthetic dashboard results are demonstrations, not evidence of actual organisational activity.
- The Windows DNS cache provides only a snapshot of recent DNS lookups.
- The current project does not provide complete live monitoring across every device and application.

---

## Roadmap

- [x] Build an AI service database and domain matcher.
- [x] Generate synthetic DNS datasets.
- [x] Import and aggregate DNS usage data.
- [x] Develop sensitive-data detection and redaction.
- [x] Build a local detector API.
- [x] Develop a browser extension for paste warnings.
- [x] Build a Streamlit analytics dashboard.
- [x] Implement AI service risk scoring.
- [x] Develop anomaly detection and usage forecasting.
- [x] Build a policy engine for proposed DNS restrictions.
- [ ] Expand file-format support.
- [ ] Improve browser compatibility testing.
- [ ] Expand business-plan risk ratings.
- [ ] Implement and test a live multi-device deployment.
- [ ] Improve deployment and operational documentation.

---

## A real discovery during development

During testing, the Windows DNS cache importer identified GitHub Copilot activity associated with VS Code.

This highlighted an important challenge: AI usage does not always happen through obvious AI websites. AI capabilities can be embedded inside everyday development tools and applications.

Discovering these less-obvious services is one of the problems Shadow AI Guard aims to address.

---

## Contributing

Contributions, suggestions and feedback are welcome.

If you would like to contribute:

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Test your changes.
5. Submit a pull request.

---

## Disclaimer

Shadow AI Guard is an open-source learning and development project. It is provided as-is and should not be relied upon as the sole security control for protecting sensitive organisational information.

Organisations should assess their own security, privacy, legal and compliance requirements before deploying it.

---

## Licence

Shadow AI Guard is licensed under the **MIT License**.

See the [LICENSE](LICENSE) file for the full licence terms.
