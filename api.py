from datetime import datetime

import duckdb
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from detector import scan, redact
from matcher import load_services, build_lookup, find_service

DB_PATH = "detections.duckdb"
LOOKUP = build_lookup(load_services())

app = FastAPI(title="Shadow AI Guard detector")

# Lets the browser extension call this service. Fine for local testing;
# tighten this before sharing the project with anyone else.
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])


class ScanRequest(BaseModel):
    text: str
    service: str = "unknown"       # which AI tool the person is using
    department: str = "unknown"


def log_findings(findings, service, department):
    """Save what was found (never the text itself) for later analytics."""
    if not findings:
        return
    con = duckdb.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS detections (
            ts TIMESTAMP, service VARCHAR, department VARCHAR,
            type VARCHAR, severity VARCHAR, detector VARCHAR)
    """)
    now = datetime.now()
    con.executemany(
        "INSERT INTO detections VALUES (?, ?, ?, ?, ?, ?)",
        [(now, service, department, f["type"], f["severity"], f["detector"])
         for f in findings])
    con.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/scan")
def scan_text(req: ScanRequest):
    findings = scan(req.text)
    log_findings(findings, find_service(req.service, LOOKUP) or req.service, req.department)
    return {
        "flagged": bool(findings),
        "findings": [{"type": f["type"], "severity": f["severity"]} for f in findings],
        "redacted_text": redact(req.text, findings) if findings else req.text,
    }


@app.get("/detections/summary")
def detections_summary():
    try:
        con = duckdb.connect(DB_PATH, read_only=True)
        rows = con.execute("""
            SELECT type, severity, COUNT(*) AS count
            FROM detections GROUP BY 1, 2 ORDER BY count DESC
        """).fetchall()
        con.close()
    except Exception:
        rows = []          # no detections logged yet
    return [{"type": t, "severity": s, "count": c} for t, s, c in rows]