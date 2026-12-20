import json
import io
import re
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
from xml.etree import ElementTree

from rich.console import Console

import modules.reports as reports_module
import modules.sessions as sessions_module
import modules.consent_records as records_module
import modules.cleanup as cleanup_module
from config import CAPTURES_DIR, CONSENT_RECORDS_FILE, ROOT
from modules.analytics import Analytics
from modules.cloudflare import CloudflareTunnel
from modules.cleanup import Cleanup
from modules.consent_records import read_records
from modules.ip_info import inspect_ip
from modules.php_server import PHPServer
from modules.reports import Reports
from modules.sessions import SessionManager
from modules.templates import configure_template, list_templates, read_message_file, youtube_video_id
from modules.terminal_ui import TerminalUI


class AssetParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "link" and attributes.get("rel") == "stylesheet":
            self.paths.append(attributes.get("href"))
        elif tag == "script" and attributes.get("src"):
            self.paths.append(attributes["src"])


class LocalLabTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.storage = Path(self.temporary.name) / "storage"
        self.storage.mkdir()
        self.record_file = Path(self.temporary.name) / "consent_records.json"
        self.record_file.write_text("[]", encoding="utf-8")
        self.capture_dir = Path(self.temporary.name) / "captured_imgs"
        self.capture_dir.mkdir()
        self.original_load_settings = sessions_module.load_settings
        self.original_sessions_records = sessions_module.CONSENT_RECORDS_FILE
        self.original_capture_dir = sessions_module.CAPTURES_DIR
        self.original_records_path = records_module.CONSENT_RECORDS_FILE
        sessions_module.load_settings = lambda: {"storage_dir": str(self.storage)}
        sessions_module.CONSENT_RECORDS_FILE = self.record_file
        sessions_module.CAPTURES_DIR = self.capture_dir
        records_module.CONSENT_RECORDS_FILE = self.record_file
        self.sessions = SessionManager()

    def tearDown(self):
        sessions_module.load_settings = self.original_load_settings
        sessions_module.CONSENT_RECORDS_FILE = self.original_sessions_records
        sessions_module.CAPTURES_DIR = self.original_capture_dir
        records_module.CONSENT_RECORDS_FILE = self.original_records_path
        self.temporary.cleanup()

    def test_session_lifecycle_and_data_deletion(self):
        session = self.sessions.create("birthday")
        self.assertEqual(self.sessions.get(session["id"])["status"], "created")
        self.sessions.set_status(session["id"], "running")
        self.assertEqual(self.sessions.get(session["id"])["status"], "running")
        capture_name = "cam_20261220_123456_ab12cd34.jpg"
        (self.capture_dir / capture_name).write_bytes(b"approved image")
        self.record_file.write_text(json.dumps([{
            "session_id": session["id"], "type": "capture_saved", "capture_file": capture_name
        }]), encoding="utf-8")
        self.sessions.delete(session["id"])
        self.assertIsNone(self.sessions.get(session["id"]))
        self.assertFalse((self.capture_dir / capture_name).exists())
        self.assertEqual(json.loads(self.record_file.read_text(encoding="utf-8")), [])

    def test_empty_consent_record_file_is_initialized_as_valid_json(self):
        self.record_file.write_text("", encoding="utf-8")
        self.assertEqual(read_records(self.record_file), [])
        self.assertEqual(json.loads(self.record_file.read_text(encoding="utf-8")), [])

    def test_analytics_counts_anonymous_events_by_template(self):
        session = self.sessions.create("ai-chat")
        events = [
            {"type": "visit", "template": "ai-chat", "session_id": session["id"]},
            {"type": "camera_consent_approved", "template": "ai-chat", "session_id": session["id"]},
            {"type": "camera_permission_denied", "template": "ai-chat", "session_id": session["id"]},
        ]
        self.record_file.write_text(json.dumps(events), encoding="utf-8")
        summary = Analytics().summary()
        self.assertEqual(summary["totals"]["visit"], 1)
        self.assertEqual(summary["totals"]["camera_permission_denied"], 1)
        self.assertEqual(summary["template_visits"]["ai-chat"], 1)
        self.assertIn("No IP address", summary["privacy"])

    def test_reports_generate_both_formats_and_include_permission_results(self):
        session = self.sessions.create("birthday")
        self.record_file.write_text(json.dumps([{
            "type": "camera_consent_denied", "template": "birthday", "session_id": session["id"]
        }]), encoding="utf-8")
        report_dir = Path(self.temporary.name) / "reports"
        original_reports_dir = reports_module.REPORTS_DIR
        original_sessions_dir = reports_module.SessionManager
        reports_module.REPORTS_DIR = report_dir
        reports_module.SessionManager = lambda: self.sessions
        try:
            reports = Reports()
            json_path = reports.generate(session["id"], "json")
            text_path = reports.generate(session["id"], "txt")
        finally:
            reports_module.REPORTS_DIR = original_reports_dir
            reports_module.SessionManager = original_sessions_dir
        self.assertRegex(json_path.name, r"^session_\d{8}_\d{6}_\d+\.json$")
        self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["camera_permission_results"]["consent_denied"], 1)
        self.assertIn("Consent denials: 1", text_path.read_text(encoding="utf-8"))

    def test_templates_are_five_unique_page_ids(self):
        ids = [template_id for _, _, template_id in list_templates()]
        self.assertEqual(len(ids), 5)
        self.assertEqual(len(set(ids)), 5)
        for template_id in ids:
            directory = ROOT / "templates" / template_id
            for name in ("index.html", "style.css", "script.js"):
                self.assertTrue((directory / name).is_file(), "{} is missing".format(directory / name))
            html = (directory / "index.html").read_text(encoding="utf-8")
            for control in ("camera-start", "camera-decline", "camera-capture", "camera-stop",
                            "browser-info-button", "screen-info-button"):
                self.assertIn('id="{}"'.format(control), html)
            parser = AssetParser()
            parser.feed(html)
            for asset in parser.paths:
                self.assertTrue((directory / asset).resolve().is_file(), "{} is broken in {}".format(asset, template_id))
            self.assertIn("aria-live", html)

        self.assertIn("youtube-nocookie.com/embed/", (ROOT / "templates/youtube-style/script.js").read_text(encoding="utf-8"))
        self.assertIn("request camera", (ROOT / "templates/youtube-style/index.html").read_text(encoding="utf-8").lower())
        birthday_script = (ROOT / "templates/birthday/script.js").read_text(encoding="utf-8")
        self.assertIn("AudioContext", birthday_script)
        self.assertIn("confetti", birthday_script)
        self.assertIn("@keyframes float", (ROOT / "templates/birthday/style.css").read_text(encoding="utf-8"))
        self.assertIn("options.message", (ROOT / "templates/secret-message/script.js").read_text(encoding="utf-8"))
        social_html = (ROOT / "templates/social-media/index.html").read_text(encoding="utf-8")
        self.assertIn("FICTIONAL PROFILE", social_html)
        self.assertNotIn('type="password"', social_html)
        chat_script = (ROOT / "templates/ai-chat/script.js").read_text(encoding="utf-8")
        self.assertIn("typing.hidden = false", chat_script)
        self.assertIn("history.push", chat_script)
        consent_script = (ROOT / "static/consent.js").read_text(encoding="utf-8")
        self.assertIn('getUserMedia({ video:', consent_script)
        self.assertIn('sendEvent("capture_approved")', consent_script)
        self.assertIn('"image/jpeg"', consent_script)

    def test_rich_dashboard_has_keyboard_menu_and_loopback_status(self):
        output = io.StringIO()
        terminal = TerminalUI(Console(file=output, width=120, color_system=None))

        class FakeServer:
            running = False
            port = None

        class FakeSessions:
            @staticmethod
            def list_sessions():
                return []

        terminal.console.print(terminal.dashboard(FakeServer(), FakeSessions(), {"port": 8765}))
        rendered = output.getvalue()
        self.assertIn("LIVE MODULE STATUS", rendered)
        self.assertIn("KEYBOARD MENU", rendered)
        self.assertIn("Launch consent demo", rendered)
        self.assertIn("127.0.0.1:8765", rendered)
        self.assertIn("Disabled by design", rendered)

    def test_branding_files_are_valid_image_and_video_containers(self):
        assets = ROOT / "assets"
        png = (assets / "banner.png").read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        svg_root = ElementTree.parse(str(assets / "banner.svg")).getroot()
        self.assertTrue(svg_root.tag.endswith("svg"))
        gif = (assets / "cli-preview.gif").read_bytes()
        self.assertIn(gif[:6], {b"GIF87a", b"GIF89a"})
        self.assertGreater(len(gif), 1000)
        mp4 = (assets / "consent-demo.mp4").read_bytes()
        self.assertEqual(mp4[4:8], b"ftyp")
        self.assertIn(b"moov", mp4)
        self.assertIn(b"mdat", mp4)
        self.assertIn(b"avc1", mp4)
        self.assertGreater(struct.unpack(">I", png[16:20])[0], 0)

    def test_operator_configuration_parses_safe_video_and_message_files(self):
        self.assertEqual(youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ"), "dQw4w9WgXcQ")
        self.assertEqual(youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=5"), "dQw4w9WgXcQ")
        self.assertIsNone(youtube_video_id("https://youtube.com.attacker.invalid/watch?v=dQw4w9WgXcQ"))
        youtube_options = configure_template(
            "youtube-style", ask=lambda prompt: "https://youtu.be/dQw4w9WgXcQ"
        )
        self.assertEqual(
            youtube_options["video_url"],
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
        )
        birthday_options = configure_template("birthday", ask=lambda prompt: "Ada")
        self.assertEqual(birthday_options["recipient"], "Ada")
        text_path = Path(self.temporary.name) / "message.txt"
        text_path.write_text("A local note", encoding="utf-8")
        self.assertEqual(read_message_file(text_path)["message"], "A local note")
        secret_options = configure_template("secret-message", ask=lambda prompt: str(text_path))
        self.assertEqual(secret_options["message"], "A local note")
        json_path = Path(self.temporary.name) / "message.json"
        json_path.write_text('{"title":"Local title","message":"From JSON"}', encoding="utf-8")
        self.assertEqual(read_message_file(json_path)["title"], "Local title")
        self.assertEqual(read_message_file(json_path)["message"], "From JSON")

    def test_bulk_cleanup_removes_session_data_and_orphaned_outputs(self):
        session = self.sessions.create("birthday")
        filename = "cam_20261220_123456_ab12cd34.jpg"
        (self.capture_dir / filename).write_bytes(b"capture")
        self.record_file.write_text(json.dumps([{
            "session_id": session["id"], "type": "capture_saved", "capture_file": filename
        }]), encoding="utf-8")
        report_dir = Path(self.temporary.name) / "reports"
        report_dir.mkdir()
        (report_dir / "session_orphan.json").write_text("{}", encoding="utf-8")
        (report_dir / "notes.txt").write_text("keep unrelated file", encoding="utf-8")
        original_capture_dir = cleanup_module.CAPTURES_DIR
        original_records_file = cleanup_module.CONSENT_RECORDS_FILE
        original_reports_dir = cleanup_module.REPORTS_DIR
        cleanup_module.CAPTURES_DIR = self.capture_dir
        cleanup_module.CONSENT_RECORDS_FILE = self.record_file
        cleanup_module.REPORTS_DIR = report_dir
        try:
            cleanup = Cleanup(server=object())
            removed = cleanup.remove_all_sessions()
        finally:
            cleanup_module.CAPTURES_DIR = original_capture_dir
            cleanup_module.CONSENT_RECORDS_FILE = original_records_file
            cleanup_module.REPORTS_DIR = original_reports_dir
        self.assertEqual(removed, [session["id"]])
        self.assertEqual(list(self.capture_dir.iterdir()), [])
        self.assertEqual(json.loads(self.record_file.read_text(encoding="utf-8")), [])
        self.assertFalse((report_dir / "session_orphan.json").exists())
        self.assertTrue((report_dir / "notes.txt").exists())

    def test_ip_lookup_requires_user_supplied_literal_and_uses_local_metadata(self):
        result = inspect_ip("8.8.8.8")
        self.assertEqual(result["version"], "IPv4")
        self.assertEqual(result["scope"], "public")
        self.assertIn("No network lookup", result["network_note"])
        with self.assertRaises(ValueError):
            inspect_ip("not-an-ip")

    def test_public_tunnel_is_explicitly_disabled(self):
        tunnel = CloudflareTunnel()
        self.assertFalse(tunnel.status()["available"])
        with self.assertRaises(RuntimeError):
            tunnel.start()

    def test_php_server_reports_missing_runtime_clearly(self):
        server = PHPServer()
        if not shutil.which("php"):
            with self.assertRaisesRegex(RuntimeError, "PHP CLI was not found"):
                server.start(8765)
        php_source = (ROOT / "server.php").read_text(encoding="utf-8")
        self.assertIn("capture_approved", php_source)
        self.assertIn("camera_consent_approved", php_source)
        self.assertIn("data:image\\/jpeg;base64", php_source)
        self.assertIn("'cam_'", php_source)
        self.assertIn("captured_imgs", php_source)
        self.assertIn("camera_unavailable", php_source)


if __name__ == "__main__":
    unittest.main()
