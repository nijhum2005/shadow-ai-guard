"""Creates settings.local.json with a fresh private key. Safe to re-run: it never overwrites."""
import json
import secrets
from pathlib import Path

path = Path("settings.local.json")
if path.exists():
    print("settings.local.json already exists - leaving it alone.")
else:
    path.write_text(json.dumps({"device_key": secrets.token_hex(32)}, indent=2), encoding="utf-8")
    print("Created settings.local.json")