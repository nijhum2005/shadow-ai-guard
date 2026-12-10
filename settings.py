
"""Automatically create and load private local settings."""
import os
import hashlib
import hmac
import json
import secrets
from pathlib import Path

_PATH = Path(os.environ.get(
    "SHADOW_AI_GUARD_SETTINGS",
    Path(__file__).resolve().parent / "settings.local.json"))


def load():
    """Load existing settings or safely create a private device key."""

    if not _PATH.exists():
        new_settings = {
            "device_key": secrets.token_hex(32)
        }

        try:
            with _PATH.open("x", encoding="utf-8") as file:
                json.dump(new_settings, file, indent=2)
        except FileExistsError:
            # Another process created the file first.
            pass
        except OSError as exc:
            raise RuntimeError(
                "Shadow AI Guard could not create its local settings file. "
                "Check that its data folder is writable."
            ) from exc

    try:
        settings = json.loads(_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "Shadow AI Guard could not read settings.local.json. "
            "Check or restore the local settings file."
        ) from exc

    if not isinstance(settings, dict):
        raise RuntimeError("The local settings file has an invalid format.")

    key = settings.get("device_key")

    if not isinstance(key, str) or len(key) < 32:
        raise RuntimeError(
            "The local device key is missing or invalid. "
            "Check settings.local.json."
        )

    return settings


def device_id(raw):
    """Create a scrambled device identifier using the private local key."""
    key = load()["device_key"].encode()

    return hmac.new(
        key,
        str(raw).encode(),
        hashlib.sha256
    ).hexdigest()[:8]
