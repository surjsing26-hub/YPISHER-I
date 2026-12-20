"""Create and manage local, user-controlled demo sessions."""

import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from config import CAPTURES_DIR, CONSENT_RECORDS_FILE, load_settings
from modules.common import read_json, utc_now, valid_session_id
from modules.consent_records import remove_session_records


class SessionManager:
    def __init__(self):
        self.storage = Path(load_settings()["storage_dir"])
        self.sessions_dir = self.storage / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name != "nt":
            self.sessions_dir.chmod(0o700)

    def create(self, template_id, options=None):
        from config import TEMPLATE_IDS

        if template_id not in TEMPLATE_IDS:
            raise ValueError("Unknown template.")
        session_id = str(uuid.uuid4())
        session_dir = self.sessions_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
        manifest = {
            "id": session_id,
            "template": template_id,
            "created_at": utc_now(),
            "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
            "status": "created",
            "description": "Local, consent-based demonstration session.",
            "options": options or {},
        }
        self._write_manifest(session_dir, manifest)
        return manifest

    def list_sessions(self):
        sessions = []
        if not self.sessions_dir.exists():
            return sessions
        for folder in sorted(self.sessions_dir.iterdir(), key=lambda item: item.name, reverse=True):
            if folder.is_dir() and valid_session_id(folder.name):
                manifest = read_json(folder / "session.json")
                if isinstance(manifest, dict) and manifest.get("id") == folder.name:
                    sessions.append(manifest)
        return sessions

    def get(self, session_id):
        if not valid_session_id(session_id):
            return None
        manifest = read_json(self.sessions_dir / session_id / "session.json")
        return manifest if isinstance(manifest, dict) and manifest.get("id") == session_id else None

    def set_status(self, session_id, status):
        if status not in {"created", "running", "stopped"}:
            raise ValueError("Invalid session status.")
        manifest = self.get(session_id)
        if manifest is None:
            raise FileNotFoundError("Session not found.")
        manifest["status"] = status
        manifest["updated_at"] = utc_now()
        self._write_manifest(self.sessions_dir / session_id, manifest)
        return manifest

    def delete(self, session_id):
        manifest = self.get(session_id)
        if manifest is None:
            raise FileNotFoundError("Session not found.")
        session_path = (self.sessions_dir / session_id).resolve()
        if session_path.parent != self.sessions_dir.resolve():
            raise ValueError("Invalid session path.")
        self._delete_captures(session_id)
        self._delete_consent_records(session_id)
        self._delete_reports(session_id)
        shutil.rmtree(session_path)
        return manifest

    @staticmethod
    def _delete_captures(session_id):
        CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
        records = read_json(CONSENT_RECORDS_FILE, [])
        if not isinstance(records, list):
            return
        for record in records:
            if not isinstance(record, dict) or record.get("session_id") != session_id:
                continue
            filename = record.get("capture_file")
            if (
                isinstance(filename, str)
                and re.fullmatch(r"cam_\d{8}_\d{6}_[0-9a-f]{8}\.jpg", filename)
            ):
                (CAPTURES_DIR / filename).unlink(missing_ok=True)

    @staticmethod
    def _delete_consent_records(session_id):
        remove_session_records(session_id, CONSENT_RECORDS_FILE)

    @staticmethod
    def _delete_reports(session_id):
        reports_dir = Path(__file__).resolve().parent.parent / "reports"
        if not reports_dir.exists():
            return
        for report in reports_dir.glob("session_*"):
            if not report.is_file() or report.suffix.lower() not in {".json", ".txt"}:
                continue
            try:
                contents = report.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            if session_id in contents:
                report.unlink()

    @staticmethod
    def _write_manifest(folder, manifest):
        path = Path(folder) / "session.json"
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if os.name != "nt":
            path.chmod(0o600)
