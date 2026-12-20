"""Template selection, operator configuration, and local URL helpers."""

import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from config import ROOT, TEMPLATES, TEMPLATE_IDS

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_video_id(value):
    try:
        parsed = urlparse(value.strip())
    except (AttributeError, ValueError):
        return None
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"https", "http"} or host not in {
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    }:
        return None
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    elif parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    else:
        parts = parsed.path.strip("/").split("/")
        video_id = parts[1] if len(parts) == 2 and parts[0] in {"live", "embed", "shorts"} else ""
    return video_id if YOUTUBE_ID_RE.fullmatch(video_id) else None


def read_message_file(path):
    source = Path(path).expanduser()
    if source.suffix.lower() not in {".txt", ".json"}:
        raise ValueError("Choose a .txt or .json message file.")
    if source.stat().st_size > 65536:
        raise ValueError("Message configuration must be 64 KB or smaller.")
    contents = source.read_text(encoding="utf-8-sig")
    title = "A message for you"
    if source.suffix.lower() == ".json":
        try:
            config = json.loads(contents)
        except json.JSONDecodeError as exc:
            raise ValueError("The message JSON file is invalid: {}".format(exc)) from exc
        if not isinstance(config, dict) or not isinstance(config.get("message"), str):
            raise ValueError('JSON configuration must contain a string "message" field.')
        contents = config["message"]
        configured_title = config.get("title", title)
        if isinstance(configured_title, str):
            title = configured_title[:120]
    contents = contents.strip()
    if not contents or len(contents) > 10000:
        raise ValueError("The message must contain 1 to 10,000 characters.")
    return {"message": contents, "title": title, "source_name": source.name}


def configure_template(template_id, ask=input):
    if template_id == "youtube-style":
        raw_url = ask("YouTube video URL (blank for no embedded video): ").strip()
        if not raw_url:
            return {"video_id": "", "video_url": ""}
        video_id = youtube_video_id(raw_url)
        if not video_id:
            raise ValueError("Enter a standard youtube.com or youtu.be video URL.")
        return {
            "video_id": video_id,
            "video_url": "https://www.youtube-nocookie.com/embed/{}".format(video_id),
        }
    if template_id == "birthday":
        recipient = ask("Birthday recipient's name [Friend]: ").strip() or "Friend"
        if len(recipient) > 80:
            raise ValueError("Recipient name must be 80 characters or fewer.")
        return {"recipient": recipient}
    if template_id == "secret-message":
        file_path = ask("Path to local .txt or .json message file (blank for sample note): ").strip()
        if file_path:
            return read_message_file(file_path)
        return {
            "title": "A message for you",
            "message": "You deserve patience, kindness, and a moment to breathe.",
            "source_name": "sample",
        }
    return {}


def list_templates():
    return [(number, name, template_id) for number, (name, template_id) in TEMPLATES.items()]


def local_url(port, template_id, session_id):
    if template_id not in TEMPLATE_IDS:
        raise ValueError("Unknown template.")
    return "http://127.0.0.1:{}/templates/{}/index.html?session={}".format(
        port, template_id, session_id
    )
