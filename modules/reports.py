"""Generate plain-text and JSON summaries for local sessions."""

import json
import os
from datetime import datetime, timezone

from config import REPORTS_DIR
from modules.analytics import Analytics
from modules.sessions import SessionManager


class Reports:
    def __init__(self):
        self.sessions = SessionManager()
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    def generate(self, session_id, fmt):
        if fmt not in {"json", "txt"}:
            raise ValueError("Report format must be json or txt.")
        manifest = self.sessions.get(session_id)
        if manifest is None:
            raise FileNotFoundError("Session not found.")
        summary = Analytics().summary()["sessions"].get(session_id, {})
        options = manifest.get("options", {})
        if not isinstance(options, dict):
            options = {}
        allowed_options = {
            key: value for key, value in options.items()
            if key in {"video_id", "recipient", "source_name"}
        }
        report = {
            "session": {
                key: value for key, value in manifest.items()
                if key != "options"
            },
            "template_options": allowed_options,
            "summary": summary,
            "camera_permission_results": {
                "consent_approved": summary.get("consent_approved", 0),
                "consent_denied": summary.get("consent_denied", 0),
                "browser_permission_granted": summary.get("permission_granted", 0),
                "browser_permission_denied": summary.get("permission_denied", 0),
            },
            "privacy": "No visitor IP addresses, browser identifiers, or screen dimensions are included.",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        report_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        output = REPORTS_DIR / "session_{}.{}".format(report_timestamp, fmt)
        if fmt == "json":
            output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        else:
            lines = [
                "Local Consent Lab - Session Report",
                "Session: {}".format(session_id),
                "Template: {}".format(manifest["template"]),
                "Created: {}".format(manifest["created_at"]),
                "Status: {}".format(manifest["status"]),
                "",
                "Page visits: {}".format(summary.get("visits", 0)),
                "Consent approvals: {}".format(summary.get("consent_approved", 0)),
                "Consent denials: {}".format(summary.get("consent_denied", 0)),
                "Browser permission grants: {}".format(summary.get("permission_granted", 0)),
                "Browser permission denials: {}".format(summary.get("permission_denied", 0)),
                "Approved captures saved: {}".format(summary.get("captures_saved", 0)),
                "",
                report["privacy"],
                "Generated: {}".format(report["generated_at"]),
            ]
            output.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if os.name != "nt":
            output.chmod(0o600)
        return output
