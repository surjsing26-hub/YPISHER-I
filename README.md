# YPISHER.I — Linux CLI

A native terminal-first Linux tool for privacy demonstrations on a computer you control. The Rich dashboard, numbered keyboard menu, animated startup banner, dependency checks, session management, reports, and cleanup run in the terminal. Browser pages are supporting demonstrations only.

## Safety and scope

The reference project describes a silent camera-phishing workflow. This independent implementation deliberately does **not** reproduce that behavior:

- Every page clearly identifies itself as a local demo and is not affiliated with any platform.
- Camera access is requested only after a visitor reads the disclosure and presses the consent button. The browser's normal permission prompt is used.
- A visible preview is shown. A separate **Capture image** action is required to save a JPEG locally.
- Pages are served only on `127.0.0.1`; there is no public tunnel. The Cloudflare menu reports that public tunneling is disabled.
- No credentials, visitor IP addresses, user-agent strings, chat text, or device fingerprints are collected.
- Browser/OS and screen dimensions are displayed in the page only after separate user actions and are never uploaded.
- The local consent record contains only session ID, template ID, timestamp, consent/event type, and (for saved images) the local filename.
- Session deletion removes its consent records, saved captures, session manifest, and generated reports. Bulk cleanup includes orphaned local captures.
- The optional video embed uses YouTube's privacy-enhanced `youtube-nocookie.com` embed host; opening it makes a connection to YouTube.

Use the demos only with people who understand the test and agree to participate.

## Supported platforms and requirements

- Kali Linux
- Parrot OS
- Ubuntu
- Debian
- Python 3.9+, Bash, PHP CLI, and Rich

`install.sh` installs `python3-rich` and `php-cli` from apt when needed. Cloudflared is not required: public tunnels are disabled by design.

## 🚀 Installation

### 1. Clone the repository

```bash
git clone https://github.com/surjsing26-hub/YPISHER-I.git
```

### 2. Go to the **YPISHER.I** directory

```bash
cd YPISHER.I
```

### 3. Run

```bash
./Ypisher.sh
```

The launcher installs missing supported system dependencies automatically, creates the local data folders, and starts the app.

For a separate install step:

```bash
bash install.sh
./Ypisher.sh
```

For installation and startup in one command:

```bash
bash install.sh --run
```

`Ypisher.sh` is the Linux launcher and can also bootstrap missing supported system dependencies. `run.sh` is a compatibility alias.

Run the CLI directly after installing requirements:

```bash
python3 main.py
```

No desktop, Electron, Tkinter, or Qt application is included.

## Terminal workflow

1. Choose **Start a consent demo** and select one of the five local templates.
2. Open the printed `http://127.0.0.1:<port>/...` URL in a browser on the same computer.
3. Camera access is optional. Read the page disclosure, click the explicit consent action, and then accept or decline the browser prompt.
4. If permission is granted, the visible preview can be stopped at any time. Press **Capture image** to save an approved still.
5. Return to the terminal to view anonymous analytics, create a TXT/JSON session report, stop the server, or delete session data.

The terminal UI uses the numbered keyboard menu, Rich panels/tables, live module states, a startup animation, and a progress bar when the local PHP server starts. It only advertises loopback URLs. There is no public URL or tunnel action.

Supporting browser templates:

| Template | Description |
|---|---|
| YouTube Live TV | Streaming-inspired layout, with an operator-supplied YouTube URL embedded through the privacy-enhanced host; clearly independent of YouTube |
| Birthday Wish | Operator-personalized greeting, animated balloons and confetti, cake, and user-controlled synthesized music |
| Secret Message | Operator-selected local `.txt` or JSON message file, revealed on click |
| Instagram Followers | Fictional social profile and follower statistics; no Instagram credentials or real account actions |
| AI Chatbot | Offline sample responses, typing indicator, and in-tab chat history; no external AI service |

When creating a session, the terminal prompts for the video URL, birthday recipient, or local message file as appropriate. The message JSON format is:

```json
{
  "title": "A message for you",
  "message": "Your message text goes here."
}
```

Video URLs are validated to standard YouTube hosts and reduced to a video ID before embedding. Message files must be `.txt` or `.json` and are limited to 64 KB.

## Storage

- `captured_imgs/cam_<timestamp>_<unique-id>.jpg` — only an explicitly approved camera capture, saved after the visitor presses **Capture image**
- `data/consent_records.json` — JSON array of minimal local consent/session events; no IP addresses or browser details
- `data/settings.json` — local port and storage preferences
- `data/sessions/<id>/session.json` — session metadata and operator-supplied template configuration
- `reports/session_<timestamp>.json` or `.txt` — generated local session summaries, without message text or visitor identifiers
- `logs/` — reserved for local application diagnostics; visitor identifiers are not written here

## Branding assets

- `assets/banner.png` — static terminal banner
- `assets/banner.svg` — scalable banner artwork
- `assets/cli-preview.gif` — animated 12-frame terminal preview
- `assets/consent-demo.mp4` — H.264 MP4 demonstration clip
- The ASCII startup mark animates directly in the terminal; no image viewer is opened.

On Unix-like systems, session folders, consent records, reports, and saved captures are created with owner-only permissions. The storage location can be changed in **Settings** when no sessions exist. Session deletion is explicit and requires typing `DELETE`. **Cleanup** stops the server; type `DELETE` again there to remove all session data, reports, consent records, and captured images.

## Development checks

Run tests and syntax checks:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q config.py main.py modules tests
```

PHP routes are restricted to loopback requests, validate session/template IDs, enforce recorded consent, browser permission, and the separate capture approval before accepting a JPEG, and limit image size.

The current development environment is Windows, not Kali/Parrot/Ubuntu/Debian. The Rich CLI, tests, and template interactions were checked here, but the apt installer and PHP server/camera path still need validation on a supported Linux host with PHP and a camera-capable browser.
