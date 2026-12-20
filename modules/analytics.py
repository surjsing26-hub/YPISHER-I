"""Aggregate anonymous local demo events without recording visitor identifiers."""

from collections import Counter

from modules.consent_records import read_records
from modules.sessions import SessionManager


class Analytics:
    def __init__(self):
        self.sessions = SessionManager()

    def summary(self):
        totals = Counter()
        by_template = Counter()
        session_summaries = {}
        records = read_records()
        for session in self.sessions.list_sessions():
            session_id = session["id"]
            events = [
                event for event in records
                if isinstance(event, dict) and event.get("session_id") == session_id
            ]
            template = session.get("template", "unknown")
            for event in events:
                kind = event.get("type")
                if kind in {"visit", "camera_consent_approved", "camera_consent_denied",
                            "camera_permission_granted", "camera_permission_denied",
                            "camera_unavailable", "capture_approved", "capture_saved"}:
                    totals[kind] += 1
                if kind == "visit":
                    by_template[template] += 1
            session_summaries[session_id] = {
                "template": template,
                "visits": sum(1 for event in events if event.get("type") == "visit"),
                "consent_approved": sum(1 for event in events if event.get("type") == "camera_consent_approved"),
                "consent_denied": sum(1 for event in events if event.get("type") == "camera_consent_denied"),
                "permission_granted": sum(1 for event in events if event.get("type") == "camera_permission_granted"),
                "permission_denied": sum(1 for event in events if event.get("type") == "camera_permission_denied"),
                "camera_unavailable": sum(1 for event in events if event.get("type") == "camera_unavailable"),
                "capture_approved": sum(1 for event in events if event.get("type") == "capture_approved"),
                "captures_saved": sum(1 for event in events if event.get("type") == "capture_saved"),
            }
        return {
            "totals": dict(totals),
            "template_visits": dict(by_template),
            "sessions": session_summaries,
            "privacy": "No IP address, user-agent string, or device fingerprint is stored.",
        }
