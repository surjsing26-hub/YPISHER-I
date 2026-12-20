#!/usr/bin/env python3
"""Local Consent Lab - a loopback-only browser permission demonstration."""

import os
import signal
import sys
import textwrap

from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from config import (
    CAPTURES_DIR,
    CONSENT_RECORDS_FILE,
    REPORTS_DIR,
    ROOT,
    TEMPLATES,
    load_settings,
    save_settings,
)
from modules.analytics import Analytics
from modules.browser_info import privacy_note
from modules.cleanup import Cleanup
from modules.cloudflare import CloudflareTunnel
from modules.dependencies import check_dependencies, install_required
from modules.ip_info import inspect_ip
from modules.php_server import PHPServer
from modules.reports import Reports
from modules.sessions import SessionManager
from modules.terminal_ui import MENU_ITEMS, ui
from modules.templates import configure_template, list_templates, local_url


GREEN = "\033[92m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"


def clear_screen():
    if sys.stdout.isatty():
        ui.console.clear()


def banner():
    ui.console.print(ui.banner())


def pause():
    ui.console.input("\n[dim]Press Enter to continue...[/]")


def choose_template(default_template=None):
    table = Table(box=None, show_header=True, header_style="bold bright_cyan")
    table.add_column("Key", style="bright_cyan")
    table.add_column("Template")
    table.add_column("ID", style="dim")
    default_number = None
    for number, name, template_id in list_templates():
        marker = " [default]" if template_id == default_template else ""
        if marker:
            default_number = number
        table.add_row(number, name + marker, template_id)
    ui.console.print(Panel(table, title="[bright_green]DEMO TEMPLATES[/]", border_style="bright_cyan"))
    choice = Prompt.ask("[bright_cyan]Select template [1-5][/]").strip()
    if not choice and default_number:
        choice = default_number
    if choice not in TEMPLATES:
        print(RED + "Choose a number from 1 to 5." + RESET)
        return None
    return TEMPLATES[choice][1]


def print_sessions(sessions):
    if not sessions:
        ui.console.print("[dim]No sessions yet.[/]")
        return
    table = Table(title="Local sessions", box=None, header_style="bold bright_cyan", expand=True)
    table.add_column("SESSION ID", style="cyan", overflow="fold")
    table.add_column("TEMPLATE")
    table.add_column("STATUS")
    table.add_column("CREATED")
    for session in sessions:
        state_style = "bright_green" if session.get("status") == "running" else "yellow"
        table.add_row(
            session.get("id", ""),
            session.get("template", ""),
            "[{}]{}[/]".format(state_style, session.get("status", "")),
            session.get("created_at", ""),
        )
    ui.console.print(table)


def start_demo(server, sessions, settings):
    template_id = choose_template(settings["template"])
    if template_id is None:
        return settings
    try:
        options = configure_template(template_id)
        session = sessions.create(template_id, options)
        if server.running:
            port = server.port
        else:
            with Progress(
                SpinnerColumn(style="bright_cyan"),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(complete_style="bright_green", finished_style="bright_green"),
                TimeElapsedColumn(),
                console=ui.console,
                transient=True,
            ) as progress:
                task_id = progress.add_task("Starting loopback PHP server", total=30)

                def update_progress(completed, total):
                    progress.update(task_id, total=total, completed=completed)

                port = server.start(settings["port"], progress_callback=update_progress)
        sessions.set_status(session["id"], "running")
        print(GREEN + "\nLocal server is ready." + RESET)
        print("Session: {}".format(session["id"]))
        print("URL: {}".format(local_url(port, template_id, session["id"])))
        print("Scope: 127.0.0.1 only; no public tunnel.")
        print("The page itself explains all local event logging and camera consent.")
    except (RuntimeError, ValueError, OSError) as exc:
        print(RED + "Could not start demo: {}".format(exc) + RESET)
        print("Any created session remains available to review or delete.")
    return settings


def server_menu(server, sessions):
    status = server.status()
    if status["running"]:
        print("Status: running at http://127.0.0.1:{}".format(status["port"]))
        if input("Stop this local server? [y/N]: ").strip().lower() == "y":
            server.stop()
            for active in sessions.list_sessions():
                if active.get("status") == "running":
                    sessions.set_status(active["id"], "stopped")
            print(GREEN + "Local server stopped." + RESET)
        return
    stopped = [s for s in sessions.list_sessions() if s.get("status") in {"created", "stopped"}]
    if not stopped:
        print("Create a session from the template menu first.")
        return
    print_sessions(stopped)
    session_id = input("Session ID to start (blank to cancel): ").strip()
    session = sessions.get(session_id)
    if not session:
        print(RED + "Session not found." + RESET)
        return
    try:
        port = server.start(load_settings()["port"])
        sessions.set_status(session_id, "running")
        print("URL: {}".format(local_url(port, session["template"], session_id)))
    except (RuntimeError, ValueError, OSError) as exc:
        print(RED + "Could not start server: {}".format(exc) + RESET)


def session_menu(server, sessions):
    all_sessions = sessions.list_sessions()
    print_sessions(all_sessions)
    if not all_sessions:
        return
    session_id = input("\nSession ID to delete (blank to return): ").strip()
    if not session_id:
        return
    if not sessions.get(session_id):
        print(RED + "Session not found." + RESET)
        return
    print("Deleting removes its consent records, session metadata, reports, and approved camera captures.")
    if input("Type DELETE to confirm: ").strip() != "DELETE":
        print("Deletion cancelled.")
        return
    active = next((s for s in sessions.list_sessions() if s["id"] == session_id), None)
    if active and active.get("status") == "running":
        server.stop()
        for other in sessions.list_sessions():
            if other.get("status") == "running":
                sessions.set_status(other["id"], "stopped")
    try:
        sessions.delete(session_id)
        print(GREEN + "Session data deleted." + RESET)
    except (OSError, ValueError, FileNotFoundError) as exc:
        print(RED + "Could not delete session: {}".format(exc) + RESET)


def analytics_menu():
    summary = Analytics().summary()
    totals = summary["totals"]
    table = Table(title="Anonymous local analytics", box=None, header_style="bold bright_cyan")
    table.add_column("Metric")
    table.add_column("Count", justify="right", style="bright_green")
    table.add_row("Page visits", str(totals.get("visit", 0)))
    table.add_row("Consent approvals", str(totals.get("camera_consent_approved", 0)))
    table.add_row("Consent denials", str(totals.get("camera_consent_denied", 0)))
    table.add_row("Browser permission grants", str(totals.get("camera_permission_granted", 0)))
    table.add_row("Browser permission denials", str(totals.get("camera_permission_denied", 0)))
    table.add_row("Approved captures saved", str(totals.get("capture_saved", 0)))
    ui.console.print(table)
    template_table = Table(title="Visits by template", box=None, header_style="bold bright_cyan")
    template_table.add_column("Template")
    template_table.add_column("Visits", justify="right", style="bright_green")
    for template_id, count in sorted(summary["template_visits"].items()):
        template_table.add_row(template_id, str(count))
    ui.console.print(template_table)
    ui.console.print("[dim]{}[/]".format(summary["privacy"]))


def reports_menu(sessions):
    available = sessions.list_sessions()
    print_sessions(available)
    if not available:
        return
    session_id = input("\nSession ID to report: ").strip()
    fmt = input("Format [txt/json]: ").strip().lower()
    try:
        output = Reports().generate(session_id, fmt)
        print(GREEN + "Report saved to {}".format(output) + RESET)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(RED + "Could not generate report: {}".format(exc) + RESET)


def settings_menu(settings):
    print("\nSETTINGS")
    print("1. Local port: {}".format(settings["port"]))
    print("2. Default template: {}".format(settings["template"]))
    print("3. Storage directory: {}".format(settings["storage_dir"]))
    print("4. Privacy defaults (read-only)")
    print("5. Return")
    choice = input("Select setting: ").strip()
    if choice == "1":
        raw = input("Port (1024-65535): ").strip()
        try:
            port = int(raw)
            if not 1024 <= port <= 65535:
                raise ValueError
            settings["port"] = port
        except ValueError:
            print(RED + "Invalid port." + RESET)
    elif choice == "2":
        template_id = choose_template(settings["template"])
        if template_id:
            settings["template"] = template_id
    elif choice == "3":
        raw = input("Storage directory (blank to cancel): ").strip()
        if raw:
            if SessionManager().list_sessions():
                print(RED + "Delete or export existing sessions before changing storage location." + RESET)
                save_settings(settings)
                return load_settings()
            try:
                from pathlib import Path
                directory = Path(raw).expanduser().resolve()
                directory.mkdir(parents=True, exist_ok=True)
                settings["storage_dir"] = str(directory)
            except OSError as exc:
                print(RED + "Could not use that directory: {}".format(exc) + RESET)
    elif choice == "4":
        privacy = settings["privacy"]
        print("Bind address: {}".format(privacy["bind_address"]))
        print("Camera: {}".format(privacy["camera"]))
        print("Analytics: {}".format(privacy["analytics"]))
        print("Visitor IP logging: {}".format(privacy["visitor_ip_logging"]))
        print("Public tunnel: {}".format(privacy["public_tunnel"]))
    save_settings(settings)
    return load_settings()


def main():
    for directory in (ROOT / "data", REPORTS_DIR, ROOT / "logs", CAPTURES_DIR):
        directory.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            directory.chmod(0o700)
    if not CONSENT_RECORDS_FILE.exists():
        CONSENT_RECORDS_FILE.write_text("[]\n", encoding="utf-8")
        if os.name != "nt":
            CONSENT_RECORDS_FILE.chmod(0o600)
    settings = load_settings()
    sessions = SessionManager()
    server = PHPServer()
    cleanup = Cleanup(server)
    tunnel = CloudflareTunnel()

    def interrupt_handler(signum, frame):
        cleanup.stop_processes()
        for running in sessions.list_sessions():
            if running.get("status") == "running":
                sessions.set_status(running["id"], "stopped")
        ui.console.print("\n[bold bright_yellow]Stopped local processes. Goodbye.[/]")
        raise SystemExit(130)

    signal.signal(signal.SIGINT, interrupt_handler)
    ui.animate_startup()

    while True:
        clear_screen()
        ui.console.print(ui.dashboard(server, sessions, settings))
        choice = Prompt.ask(
            "\n[bold bright_cyan]Select an option[/]",
            choices=[key for key, _ in MENU_ITEMS],
            default="0",
            show_choices=False,
        ).strip()

        if choice == "1":
            start_demo(server, sessions, settings)
            pause()
        elif choice == "2":
            server_menu(server, sessions)
            pause()
        elif choice == "3":
            session_menu(server, sessions)
            pause()
        elif choice == "4":
            analytics_menu()
            pause()
        elif choice == "5":
            reports_menu(sessions)
            pause()
        elif choice == "6":
            raw = input("Enter an IP address you are authorized to inspect: ").strip()
            try:
                for key, value in inspect_ip(raw).items():
                    print("{}: {}".format(key.replace("_", " ").title(), value))
            except ValueError as exc:
                print(RED + str(exc) + RESET)
            pause()
        elif choice == "7":
            print("\nBROWSER INFORMATION")
            print(textwrap.fill(privacy_note(), width=78))
            print("Open a locally launched demo and use its dedicated information button.")
            pause()
        elif choice == "8":
            dependency_results = check_dependencies()
            dependency_table = Table(title="Dependency status", box=None, header_style="bold bright_cyan")
            dependency_table.add_column("Dependency")
            dependency_table.add_column("State")
            dependency_table.add_column("Details")
            for item in dependency_results:
                state = "[bright_green]READY[/]" if item["installed"] else (
                    "[red]MISSING[/]" if item["required"] else "[yellow]DISABLED[/]"
                )
                dependency_table.add_row(item["name"], state, item["detail"])
            ui.console.print(dependency_table)
            if any(item["required"] and not item["installed"] for item in dependency_results):
                confirmed = input("Install missing requirements using the supported OS package manager? [y/N]: ").strip().lower() == "y"
            else:
                confirmed = False
            try:
                print(install_required(confirmed=confirmed))
            except (RuntimeError, OSError, TimeoutError) as exc:
                print(RED + str(exc) + RESET)
            pause()
        elif choice == "9":
            settings = settings_menu(settings)
        elif choice == "10":
            cleanup.stop_processes()
            for running in sessions.list_sessions():
                if running.get("status") == "running":
                    sessions.set_status(running["id"], "stopped")
            print(GREEN + "Local server and child process stopped." + RESET)
            if input("Type DELETE to remove ALL session data, reports, and captured images: ").strip() == "DELETE":
                removed = cleanup.remove_all_sessions()
                print("Deleted {} session(s), all captures, consent records, and generated reports.".format(len(removed)))
            else:
                print("Data cleanup cancelled.")
            pause()
        elif choice == "11":
            state = tunnel.status()
            print(state["message"])
            pause()
        elif choice == "0":
            cleanup.stop_processes()
            for running in sessions.list_sessions():
                if running.get("status") == "running":
                    sessions.set_status(running["id"], "stopped")
            print("Local server stopped. Goodbye.")
            return
        else:
            print(RED + "Unknown menu option." + RESET)
            pause()


if __name__ == "__main__":
    main()
