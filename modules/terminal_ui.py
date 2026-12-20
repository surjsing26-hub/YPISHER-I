"""Rich-based full-screen CLI presentation for the local consent lab."""

import shutil
import time

from rich import box
from rich.align import Align
from rich.columns import Columns
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


LOGO = (
    "  __      ___   ___   _   _ _____ _   _ _____   _      ___   ___\n"
    "  \\ \\    / / | | | \\ | | |_   _| | | | ____| |    / _ \\ / _ \\\n"
    "   \\ \\/\\/ /| |_| |  \\| |   | | | |_| |  _|   |__ | (_) | | | |\n"
    "    \\_/\\_/  \\___/|_|\\__|   |_|  \\___/|_____|____|\\___/|_| |_|"
)

MENU_ITEMS = (
    ("1", "Launch consent demo"),
    ("2", "Server control / live status"),
    ("3", "Session management"),
    ("4", "Anonymous analytics"),
    ("5", "Generate report"),
    ("6", "Inspect supplied IP"),
    ("7", "Browser privacy information"),
    ("8", "Dependency manager"),
    ("9", "Settings"),
    ("10", "Cleanup and data deletion"),
    ("11", "Public tunnel status (disabled)"),
    ("0", "Exit"),
)


class TerminalUI:
    def __init__(self, console=None):
        self.console = console or Console()
        self.logo_frames = ("◉", "◎", "⊙", "◎")

    def banner(self, frame=0):
        icon = self.logo_frames[frame % len(self.logo_frames)]
        header = Text("  {}  LOCAL CONSENT LAB  |  NATIVE LINUX TERMINAL".format(icon), style="bold bright_cyan")
        return Panel(
            Group(Text(LOGO, style="bold bright_green"), Align.left(header)),
            border_style="bright_cyan",
            box=box.ROUNDED,
            padding=(0, 1),
        )

    def animate_startup(self):
        if not self.console.is_terminal:
            return
        with Live(
            self.banner(),
            console=self.console,
            screen=True,
            transient=True,
            refresh_per_second=12,
        ) as live:
            for frame in range(12):
                live.update(self.banner(frame), refresh=True)
                time.sleep(0.06)

    def dashboard(self, server, sessions, settings):
        session_list = sessions.list_sessions()
        active = sum(1 for session in session_list if session.get("status") == "running")
        php_available = bool(shutil.which("php"))

        modules = Table(box=None, show_header=False, padding=(0, 1))
        modules.add_column("Module", style="white")
        modules.add_column("State", justify="right")
        modules.add_row("Python 3 / Rich", "[bold bright_green]READY[/]")
        modules.add_row(
            "PHP local server",
            "[bold bright_green]RUNNING[/]" if server.running else (
                "[bold bright_yellow]READY[/]" if php_available else "[bold red]MISSING[/]"
            ),
        )
        modules.add_row("Camera", "[bold bright_cyan]CONSENT-GATED[/]")
        modules.add_row("Sessions", "[bold bright_cyan]{} ACTIVE[/]".format(active))
        modules.add_row("Cloudflare", "[bold bright_yellow]DISABLED[/]")
        module_panel = Panel(modules, title="[bright_green]LIVE MODULE STATUS[/]", border_style="bright_green")

        menu_tables = []
        for offset in (0, 6):
            menu = Table(box=None, show_header=False, padding=(0, 1))
            menu.add_column("Key", width=5)
            menu.add_column("Action", style="white")
            for key, label in MENU_ITEMS[offset:offset + 6]:
                menu.add_row(Text("[{}]".format(key), style="bold bright_cyan"), label)
            menu_tables.append(menu)
        menu_panel = Panel(
            Columns(menu_tables, equal=True, expand=True, padding=0),
            title="[bright_cyan]KEYBOARD MENU[/]",
            border_style="bright_cyan",
        )

        local_address = (
            "http://127.0.0.1:{}".format(server.port)
            if server.running
            else "http://127.0.0.1:{} (server starts with a demo)".format(settings["port"])
        )
        endpoint = Table.grid()
        endpoint.add_column()
        endpoint.add_row(Text("LOCAL URL", style="bold bright_cyan"))
        endpoint.add_row(Text(local_address, style="bright_green"))
        endpoint.add_row(Text("PUBLIC URL   Disabled by design", style="dim"))
        endpoint.add_row(Text("Storage      captured_imgs/  •  data/consent_records.json  •  reports/", style="dim"))
        endpoint_panel = Panel(endpoint, border_style="bright_cyan", padding=(0, 2))

        return Group(
            self.banner(),
            Columns([module_panel, menu_panel], equal=True, expand=True, padding=1),
            endpoint_panel,
            Align.center(Text("Type a menu number  •  Ctrl+C safely stops local processes", style="dim")),
        )


ui = TerminalUI()