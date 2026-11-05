"""Private settings, read from settings.local.json (never committed)."""
import hashlib
import hmac
import json
from pathlib import Path

_PATH = Path(__file__).parent / "settings.local.json"


def load():
    if not _PATH.exists():
        raise SystemExit("settings.local.json is missing. Run:  python make_settings.py")
    return json.loads(_PATH.read_text(encoding="utf-8"))


def device_id(raw):
    """Scrambled device ID: HMAC-SHA256 with a private key, first 8 characters."""
    key = load()["device_key"].encode()
    return hmac.new(key, str(raw).encode(), hashlib.sha256).hexdigest()[:8]