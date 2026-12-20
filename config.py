"""Application paths and privacy-preserving settings."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
LOGS_DIR = ROOT / "logs"
CAPTURES_DIR = ROOT / "captured_imgs"
CONSENT_RECORDS_FILE = DATA_DIR / "consent_records.json"
SESSIONS_DIR = DATA_DIR / "sessions"
SETTINGS_FILE = DATA_DIR / "settings.json"
PHP_ROUTER = ROOT / "server.php"
TEMPLATES = {
    "1": ("YouTube Live TV (independent demo)", "youtube-style"),
    "2": ("Birthday Wish", "birthday"),
    "3": ("Secret Message", "secret-message"),
    "4": ("Instagram Followers (fictional demo)", "social-media"),
    "5": ("AI Chatbot (offline demo)", "ai-chat"),
}
TEMPLATE_IDS = {value[1] for value in TEMPLATES.values()}

DEFAULT_SETTINGS = {
    "port": 8765,
    "template": "youtube-style",
    "storage_dir": str(DATA_DIR),
    "privacy": {
        "bind_address": "127.0.0.1",
        "camera": "explicit user click and browser permission required",
        "analytics": "anonymous local event counts only",
        "visitor_ip_logging": False,
        "public_tunnel": False,
    },
}


def load_settings():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
    try:
        loaded = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        loaded = {}
    settings = dict(DEFAULT_SETTINGS)
    if isinstance(loaded, dict):
        settings.update({key: loaded[key] for key in ("port", "template", "storage_dir") if key in loaded})
    try:
        port = int(settings["port"])
    except (TypeError, ValueError):
        port = DEFAULT_SETTINGS["port"]
    settings["port"] = port if 1024 <= port <= 65535 else DEFAULT_SETTINGS["port"]
    if settings["template"] not in TEMPLATE_IDS:
        settings["template"] = DEFAULT_SETTINGS["template"]
    storage_dir = Path(str(settings["storage_dir"])).expanduser()
    if not storage_dir.is_absolute():
        storage_dir = (ROOT / storage_dir).resolve()
    settings["storage_dir"] = str(storage_dir)
    settings["privacy"] = dict(DEFAULT_SETTINGS["privacy"])
    return settings


def save_settings(settings):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe = dict(DEFAULT_SETTINGS)
    safe.update({key: settings[key] for key in ("port", "template", "storage_dir") if key in settings})
    SETTINGS_FILE.write_text(json.dumps(safe, indent=2), encoding="utf-8")
    if os.name != "nt":
        SETTINGS_FILE.chmod(0o600)
