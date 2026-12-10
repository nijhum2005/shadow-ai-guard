from datetime import datetime
import base64
import os

import duckdb
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from detector import scan, redact
from matcher import load_services, build_lookup, find_service
from file_scanner.extract import extract_file
from risk_engine import calculate_risk
from pihole_live_ingest import (
    DB_LOCK,
    start_worker,
    stop_worker
)

DB_PATH = os.environ.get("SHADOW_AI_GUARD_DB", "live.duckdb")

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_BASE64_CHARS = 4 * ((MAX_FILE_BYTES + 2) // 3)

LOOKUP = build_lookup(load_services())

# The /docs test page on this same service is also allowed.
ALLOWED_LOCAL = {
    "http://127.0.0.1:8766",
    "http://localhost:8766"
}

app = FastAPI(title="Shadow AI Guard detector")
@app.on_event("startup")
def start_live_ingestion():
    start_worker()


@app.on_event("shutdown")
def stop_live_ingestion():
    stop_worker()


def origin_allowed(origin):
    """Only the browser extension may call this service from a browser."""
    if not origin:
        return True

    return (
        origin.startswith("chrome-extension://")
        or origin in ALLOWED_LOCAL
    )


@app.middleware("http")
async def only_extension(request: Request, call_next):
    if not origin_allowed(request.headers.get("origin")):
        return JSONResponse(
            {"detail": "Origin not allowed"},
            status_code=403
        )

    return await call_next(request)


class ScanRequest(BaseModel):
    text: str
    service: str = "unknown"
    department: str = "unknown"


class FileScanRequest(BaseModel):
    filename: str
    file_data: str
    service: str = "unknown"
    department: str = "unknown"



def log_findings(findings, service, department):
    if not findings:
        return

    with DB_LOCK:
        con = duckdb.connect(DB_PATH)

        try:
            con.execute("""
                CREATE TABLE IF NOT EXISTS detections (
                    ts TIMESTAMP,
                    service VARCHAR,
                    department VARCHAR,
                    type VARCHAR,
                    severity VARCHAR,
                    detector VARCHAR
                )
            """)

            now = datetime.now()

            con.executemany(
                "INSERT INTO detections VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        now,
                        service,
                        department,
                        f["type"],
                        f["severity"],
                        f["detector"]
                    )
                    for f in findings
                ]
            )

        finally:
            con.close()



@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/risk/summary")
def risk_summary():
    """Return organisation and department risk assessments."""

    try:
        return calculate_risk(
            db_path=DB_PATH,
            window_days=30
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Risk summary could not be generated"
        ) from exc

@app.post("/scan")
def scan_text(req: ScanRequest):
    findings = scan(req.text)

    log_findings(
        findings,
        find_service(req.service, LOOKUP) or req.service,
        req.department
    )

    return {
        "flagged": bool(findings),
        "findings": [
            {
                "type": f["type"],
                "severity": f["severity"]
            }
            for f in findings
        ],
        "redacted_text": (
            redact(req.text, findings) if findings else req.text
        )
    }


@app.post("/scan-file")
def scan_file(req: FileScanRequest):
    try:
        # Reject oversized Base64 payloads before decoding.
        if len(req.file_data) > MAX_BASE64_CHARS:
            raise HTTPException(
                status_code=413,
                detail="File exceeds 25 MB limit"
            )

        # Decode the uploaded file.
        file_bytes = base64.b64decode(
            req.file_data,
            validate=True
        )

        # Verify the actual decoded file size.
        if len(file_bytes) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File exceeds 25 MB limit"
            )

        # Keep only the filename, not a filesystem path.
        filename = req.filename.replace("\\", "/").split("/")[-1]

        if not filename:
            raise HTTPException(
                status_code=400,
                detail="Missing filename"
            )

        # Extract text from the supported file format.
        extracted_text = extract_file(filename, file_bytes)

        # Scan the extracted text.
        findings = scan(extracted_text)

        log_findings(
            findings,
            find_service(req.service, LOOKUP) or req.service,
            req.department
        )

        return {
            "filename": filename,
            "flagged": bool(findings),
            "findings": [
                {
                    "type": f["type"],
                    "severity": f["severity"]
                }
                for f in findings
            ]
        }

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        )

    except Exception:
        raise HTTPException(
            status_code=422,
            detail="File could not be safely extracted or processed"
        )


@app.get("/detections/summary")
def detections_summary():
    try:
        con = duckdb.connect(DB_PATH, read_only=True)

        try:
            rows = con.execute("""
                SELECT type, severity, COUNT(*) AS count
                FROM detections
                GROUP BY 1, 2
                ORDER BY count DESC
            """).fetchall()
        finally:
            con.close()

    except Exception:
        rows = []

    return [
        {
            "type": t,
            "severity": s,
            "count": c
        }
        for t, s, c in rows
    ]
