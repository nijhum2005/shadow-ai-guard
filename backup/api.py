from pypdf import PdfReader
from datetime import datetime
import base64
from io import BytesIO

import duckdb
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from detector import scan, redact
from matcher import load_services, build_lookup, find_service

DB_PATH = "live.duckdb"
LOOKUP = build_lookup(load_services())

# The /docs test page on this same service is also allowed.
ALLOWED_LOCAL = {"http://127.0.0.1:8765", "http://localhost:8765"}

app = FastAPI(title="Shadow AI Guard detector")


def origin_allowed(origin):
    """Only the browser extension may call this service from a browser."""
    if not origin:                      # curl, PowerShell and scripts send no Origin
        return True
    return origin.startswith("chrome-extension://") or origin in ALLOWED_LOCAL


@app.middleware("http")
async def only_extension(request: Request, call_next):
    if not origin_allowed(request.headers.get("origin")):
        return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
    return await call_next(request)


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

class PDFScanRequest(BaseModel):
    file_data: str
    service: str = "unknown"
    department: str = "unknown"


@app.post("/scan-pdf")
def scan_pdf(req: PDFScanRequest):
    try:
        # Decode the PDF sent by the browser extension.
        pdf_bytes = base64.b64decode(req.file_data, validate=True)

        if not pdf_bytes:
            raise HTTPException(status_code=400, detail="Empty PDF")

        if len(pdf_bytes) > 1_000_000:
            raise HTTPException(status_code=413, detail="PDF exceeds 1 MB limit")

        if not pdf_bytes.startswith(b"%PDF-"):
            raise HTTPException(status_code=400, detail="Invalid PDF file")

        reader = PdfReader(BytesIO(pdf_bytes), strict=True)

        if reader.is_encrypted:
            raise HTTPException(status_code=400, detail="Encrypted PDFs are not supported")

        extracted_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        if not extracted_text.strip():
            raise HTTPException(
                status_code=422,
                detail="No extractable text found in PDF"
            )

        findings = scan(extracted_text)

        log_findings(
            findings,
            find_service(req.service, LOOKUP) or req.service,
            req.department
        )

        return {
            "flagged": bool(findings),
            "findings": [
                {"type": f["type"], "severity": f["severity"]}
                for f in findings
            ],
            "redacted_text": (
                redact(extracted_text, findings) if findings else extracted_text
            ),
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=422,
            detail="PDF could not be read or processed"
        )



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