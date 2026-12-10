# Shadow AI Guard

**A free, open-source, self-hosted security tool that helps small organisations discover AI usage and prevent sensitive information from being shared with AI tools.**

Shadow AI Guard helps organisations understand which AI services are being accessed across their network and detect potentially sensitive information before it is submitted through supported browser-based AI websites.

It combines AI usage discovery, sensitive-data paste protection, risk analytics and privacy-focused monitoring in one lightweight solution.

---

## Why Shadow AI Guard?

Employees increasingly use AI tools such as ChatGPT, Claude, Microsoft Copilot and Gemini in their everyday work.

But organisations often have two important problems:

1. They do not know which AI services their employees are using.
2. They cannot easily identify when employees accidentally share confidential information with those services.

For example, an employee might paste a customer email, password, access token or payment-card information into an AI chatbot without considering the consequences.

Enterprise security products can be expensive and difficult for smaller organisations to deploy.

Schools, clinics, NGOs and small businesses need more accessible ways to understand and manage these risks.

**Shadow AI Guard was built to help address this gap.**

It provides a free, self-hosted approach to AI usage discovery and sensitive-data protection without requiring an expensive enterprise security platform.

---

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
| Browser extension for sensitive-paste warnings | Working; tested on ChatGPT |
| Sensitive-text redaction | Working |
| Detection metadata logging without storing original pasted text | Working |
| Supported text-file upload scanning | Implemented; broader testing needed |
| Streamlit dashboard | Working with synthetic data |
| AI service risk scoring | Implemented |
| Department risk analytics | Working |
| Anomaly detection | Working |
| Training-effect analysis | Working with synthetic data |
| What-if risk simulator | Working |
| Usage forecasting | Working |
| Policy engine and Pi-hole block-list drafts | Implemented; manual application required |
| Monthly HTML reporting | Implemented; further end-to-end verification needed |
| Acceptable-use policy document generation | Implemented; further end-to-end verification needed |
| Broader file-format support | Working |
| Broader browser compatibility testing | Planned |
| Business-plan risk ratings | Working |
| Live multi-device deployment | Planned |

---

## How it works

Shadow AI Guard has two main data flows.

### 1. AI usage discovery

Shadow AI Guard analyses DNS observations to identify access to known AI services.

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

This helps organisations understand which AI services are being accessed and how usage patterns change.

### 2. Sensitive-data detection

The browser extension checks supported pasted text and supported text-file uploads before the content is submitted to supported AI websites.

```text
Text Pasted or Supported File Selected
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

The detector records finding metadata rather than the original pasted content.

---

## Sensitive-data paste protection

One of the main features of Shadow AI Guard is its ability to identify potentially sensitive information before it is shared with supported AI websites.

Employees regularly use AI tools to summarise documents, write emails, analyse information and complete everyday tasks. During this process, they may accidentally share confidential information.

For example:

- An employee pastes a customer email containing personal information.
- Someone pastes a password or access token into an AI chatbot.
- An employee shares payment-card information while asking an AI tool to process a document.
- A staff member uploads a supported text file containing sensitive information.

Shadow AI Guard provides an additional layer of protection by checking supported content before it reaches the AI website.

### How the feature works

**Step 1 — An employee pastes information**

The employee pastes text into a supported AI website.

**Step 2 — The browser extension checks the content**

The browser extension intercepts supported paste actions and communicates with the locally hosted Shadow AI Guard detector API.

**Step 3 — Sensitive information is detected**

The detector uses pattern-based checks to identify potentially sensitive information.

Current detection categories include:

| Detection category | Example |
|---|---|
| Email addresses | Personal or business email addresses |
| Passwords | Password-like values |
| Access tokens | Token-like credentials |
| Payment-card information | Payment-card number patterns |

**Step 4 — The employee receives a warning**

When a finding is detected, the extension displays a warning so the employee can review the potentially sensitive information.

**Step 5 — Sensitive information can be redacted**

The extension provides a redaction option for detected sensitive text before submission.

**Step 6 — Detection metadata is recorded**

Shadow AI Guard records information about the detection, such as the finding type, rather than storing the original pasted content.

### Supported file uploads

The extension also includes scanning for supported text-file uploads.

This provides an additional opportunity to identify sensitive information in files before they are submitted to supported AI websites.

Broader testing across file types and AI websites is still needed.

### Why this matters

Traditional DNS monitoring can show that an employee accessed an AI service, but it cannot reveal the actual content they submitted.

The browser extension adds another layer of visibility by checking supported content before submission.

Together, these capabilities help organisations understand AI usage and reduce the risk of accidental sensitive-data exposure.

---

## Technology stack

| Area | Technology |
|---|---|
| Programming language | Python |
| API | FastAPI |
| Database | DuckDB |
| Data analysis | Pandas |
| Dashboard | Streamlit |
| Browser extension | JavaScript, Chrome Extension Manifest V3 |
| DNS monitoring | Pi-hole, Windows DNS cache |
| Containerisation | Docker and Docker Compose |

---

## Quick start — Windows

Shadow AI Guard includes a beginner-friendly Windows launcher.

You do not need to install Python or Git to run the Docker-based demonstration.

### Requirements

- Windows
- Docker Desktop
- Google Chrome or Microsoft Edge
- An internet connection for the initial download and Docker image build

### Step 1 — Download the project

Open the GitHub repository:

https://github.com/nijhum2005/shadow-ai-guard

1. Select **Code**.
2. Select **Download ZIP**.
3. Extract the downloaded ZIP file to a folder on your computer.

### Step 2 — Install Docker Desktop

If Docker Desktop is not installed:

1. Download Docker Desktop from the official Docker website.
2. Install it.
3. Open Docker Desktop.
4. Wait until Docker has finished starting.

Official website: https://www.docker.com/products/docker-desktop/

### Step 3 — Start Shadow AI Guard

Open the extracted project folder.

Double-click:

`START.bat`

The launcher will:

1. Check whether Docker is installed.
2. Check whether Docker is running.
3. Attempt to start Docker Desktop if necessary.
4. Check the project configuration.
5. Build and start the Shadow AI Guard containers.
6. Check whether the dashboard and API are responding.
7. Open the dashboard in your browser.

The dashboard will be available at:

`http://127.0.0.1:8600`

**You do not need to open PowerShell or manually run Docker commands for this basic demonstration workflow.**

### Step 4 — Explore the dashboard

The default beginner setup opens in demonstration mode.

It uses synthetic demonstration data rather than real employee network activity.

This allows users to explore the dashboard without first configuring a real DNS monitoring source.

### Step 5 — Stop Shadow AI Guard

When you have finished, double-click:

`STOP.bat`

This stops the Shadow AI Guard containers.

Your local database files are preserved when using the supplied Docker Compose configuration.

### Important

Docker Desktop is currently required for this beginner setup. A standalone installation that does not require Docker Desktop is not yet available.

---

## Advanced setup — Python

Developers who want to run individual components without Docker can use the following setup.

### Requirements

- Python 3.12 or later
- Git
- Google Chrome or Microsoft Edge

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

Do not commit this file or share its contents.

---

## Running individual components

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

### 2. Run detector tests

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

When sensitive information is detected, the user can review the warning and available actions, including redaction.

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

View logs:

```powershell
docker compose logs
```

Stop the containers:

```powershell
docker compose down
```

The current Compose configuration uses:

| Component | Address |
|---|---|
| Dashboard | `http://127.0.0.1:8600` |
| Detector API | `http://127.0.0.1:8766` |
| API documentation | `http://127.0.0.1:8766/docs` |

The project uses a local data directory mounted into the containers so that database files can persist between container restarts.

---

## Using Pi-hole as a DNS source

Shadow AI Guard can use Pi-hole query logs as a source of AI service usage information.

Move into the Pi-hole directory:

```powershell
cd pihole
```

Create a `.env` file containing your local Pi-hole password:

```text
PIHOLE_PASSWORD=your-password
```

Start Pi-hole:

```powershell
docker compose up -d
```

Return to the project root:

```powershell
cd ..
```

Export DNS query data:

```powershell
docker exec pihole pihole-FTL sqlite3 -csv -header /etc/pihole/pihole-FTL.db "SELECT datetime(timestamp,'unixepoch','localtime') AS timestamp, client, domain FROM queries ORDER BY timestamp" | Out-File -Encoding utf8 pihole_log.csv
```

**Note:** Keep exported DNS logs private. They may contain information about devices and browsing activity.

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
- Unsupported file types are not scanned.
- File upload behaviour has not been verified across every supported AI website.
- If the local detector API is unavailable, paste and file-upload attempts are blocked.
- Users may still choose to proceed when a warning provides a continue option.
- Pattern-based detection can miss unusual or previously unseen sensitive information.
- Evaluation results are based on a small, manually prepared dataset.
- Synthetic dashboard results are demonstrations, not evidence of actual organisational activity.
- The Windows DNS cache provides only a snapshot of recent DNS lookups.
- The current project does not provide complete live monitoring across every device and application.
- The beginner setup currently requires Docker Desktop.

---

## Roadmap

- [x] Build an AI service database and domain matcher.
- [x] Generate synthetic DNS datasets.
- [x] Import and aggregate DNS usage data.
- [x] Develop sensitive-data detection and redaction.
- [x] Build a local detector API.
- [x] Develop a browser extension for paste warnings.
- [x] Implement detection metadata logging without storing original pasted content.
- [x] Implement supported text-file upload scanning.
- [x] Build a Streamlit analytics dashboard.
- [x] Implement AI service risk scoring.
- [x] Develop anomaly detection and usage forecasting.
- [x] Build a policy engine for proposed DNS restrictions.
- [x] Add beginner-friendly Windows start and stop launchers.
- [x] Expand file-format support.
- [ ] Improve browser compatibility testing.
- [x] Expand business-plan risk ratings.
- [ ] Implement and test a live multi-device deployment.
- [ ] Develop a simpler installation method that does not require Docker Desktop.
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

This project is open source. See the repository's licence file for the applicable terms.
