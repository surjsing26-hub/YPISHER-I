"""Stop local processes and explicitly clean user-selected session data."""

import os
from pathlib import Path

from config import CAPTURES_DIR, CONSENT_RECORDS_FILE, REPORTS_DIR
from modules.sessions import SessionManager


class Cleanup:
    def __init__(self, server):
        self.server = server
        self.sessions = SessionManager()

    def stop_processes(self):
        self.server.stop()

    def delete_session(self, session_id):
        return self.sessions.delete(session_id)

    def remove_all_sessions(self):
        removed = []
        for session in self.sessions.list_sessions():
            removed.append(self.sessions.delete(session["id"])["id"])
        CAPTURES_DIR.mkdir(parents=True, exist_ok=True)
        for path in CAPTURES_DIR.glob("cam_*.jpg"):
            if path.is_file():
                path.unlink()
        CONSENT_RECORDS_FILE.parent.mkdir(parents=True, exist_ok=True)
        CONSENT_RECORDS_FILE.write_text("[]\n", encoding="utf-8")
        if os.name != "nt":
            Path(CONSENT_RECORDS_FILE).chmod(0o600)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        for path in REPORTS_DIR.iterdir():
            generated_report = path.suffix.lower() in {".json", ".txt"} and (
                path.name.startswith("session_") or path.name.startswith("session-")
            )
            if path.is_file() and generated_report:
                path.unlink()
        return removed
