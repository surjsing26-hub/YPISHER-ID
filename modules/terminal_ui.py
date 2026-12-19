import time
from contextlib import contextmanager

try:
    from rich.align import Align
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    console = Console(highlight=False, soft_wrap=True)
    HAS_RICH = True
except ImportError:
    Align = Console = Panel = Table = Text = None
    console = None
    HAS_RICH = False

try:
    import colorama
    from colorama import Fore, Style

    colorama.init(autoreset=True)
    HAS_COLORAMA = True
except ImportError:
    Fore = Style = None
    HAS_COLORAMA = False

PROJECT_NAME = "YPISHER-ID"
PROJECT_VERSION = "v3.0"
DEVELOPER = "Sura-1"
GITHUB_URL = "https://github.com/surjsing26-hub/YPISHER-ID"
TAGLINE = "CONSENT-FIRST SECURITY TOOLKIT"
MENU_ITEMS = (
    ("01", "Link Generator"),
    ("02", "Click Analytics"),
    ("03", "IP Intelligence"),
    ("04", "Authorized Live Location"),
    ("05", "Device Intelligence"),
    ("06", "Activity Analytics"),
    ("07", "Session Manager"),
    ("08", "Report Generator"),
    ("09", "Settings"),
    ("10", "Project Information"),
    ("11", "Developer Information"),
    ("12", "Help & Documentation"),
    ("13", "Live Screen Sharing"),
    ("14", "Version Information"),
    ("00", "Exit"),
)
MENU_DETAILS = {
    "01": ("Create a disclosed campaign link or an optional location link.", "READY"),
    "02": ("Review continue actions recorded after visitor consent.", "LOCAL DATA"),
    "03": ("Inspect an IP address entered by the operator; no lookup is made.", "OFFLINE"),
    "04": ("Create a location session requiring consent and browser permission.", "CONSENT"),
    "05": ("Classify an operator-supplied user-agent string locally.", "OFFLINE"),
    "06": ("Review first-party consent and session events.", "LOCAL DATA"),
    "07": ("Review location sessions or deactivate campaign links.", "CONTROL"),
    "08": ("Export existing records as JSON, TXT, or CSV.", "LOCAL DATA"),
    "09": ("Review active paths, limits, and service configuration.", "CONFIG"),
    "10": ("View project identity, version, license, and repository.", "INFO"),
    "11": ("View developer and repository information.", "INFO"),
    "12": ("Review workflow guidance and privacy notes.", "HELP"),
    "13": ("Manage participant-approved screen-sharing sessions.", "CONSENT"),
    "14": ("View the current version and release status.", "INFO"),
    "00": ("Close the CLI safely.", "EXIT"),
}

_RICH_STYLES = {
    "success": "bold bright_green",
    "error": "bold bright_red",
    "warning": "bold bright_yellow",
    "info": "bold bright_cyan",
}
_FALLBACK_COLORS = {
    "success": "LIGHTGREEN_EX",
    "error": "LIGHTRED_EX",
    "warning": "LIGHTYELLOW_EX",
    "info": "LIGHTCYAN_EX",
}

_BANNER = (
    "Y   Y  PPPP  III  SSS  H   H  EEEEE  RRRR   -  III  DDDD",
    " Y Y   P   P  I  S     H   H  E      R   R  -   I  D   D",
    "  Y    PPPP   I   SSS  HHHHH  EEEE   RRRR   -   I  D   D",
    "  Y    P      I      S H   H  E      R R    -   I  D   D",
    "  Y    P     III  SSS  H   H  EEEEE  R  RR  -  III  DDDD",
)
_ACTIVE_OPERATIONS = []


def _fallback_color(value, kind="info"):
    if not HAS_COLORAMA:
        return str(value)
    color = getattr(Fore, _FALLBACK_COLORS.get(kind, "WHITE"))
    return f"{color}{value}{Style.RESET_ALL}"


def banner():
    if HAS_RICH:
        logo = Text("\n".join(_BANNER) + "\n\nYPISHER-ID", style="bold bright_cyan")
        logo.stylize("bold bright_green", 0, len(_BANNER[0]))
        console.print(
            Panel(
                Align.center(logo),
                subtitle=f"{PROJECT_VERSION}  |  {TAGLINE}",
                border_style="bright_cyan",
                padding=(1, 2),
                expand=False,
            )
        )
        return

    for index, line in enumerate(_BANNER):
        print(_fallback_color(line, "success" if index == 0 else "info"))
    print(_fallback_color("YPISHER-ID", "success"))
    print(_fallback_color(f"{PROJECT_VERSION}  |  {TAGLINE}", "warning"))


def notify(message, kind="info"):
    label = kind.upper()
    if HAS_RICH:
        style = _RICH_STYLES.get(kind, _RICH_STYLES["info"])
        console.print(Text(f"[{label}] {message}", style=style))
    else:
        print(_fallback_color(f"[{label}] {message}", kind))


def panel(title, body, border="green"):
    if HAS_RICH:
        console.print(
            Panel(
                Text(str(body)),
                title=f"[bold]{title}[/bold]",
                border_style=border,
                padding=(1, 2),
                expand=False,
            )
        )
    else:
        print(f"\n{_fallback_color('== ' + title + ' ==', 'info')}\n{body}\n")


def table(title, columns, rows, empty_message="No records found."):
    rows = list(rows)
    if not rows:
        notify(empty_message, "warning")
        return

    if HAS_RICH:
        output = Table(
            title=title,
            header_style="bold bright_cyan",
            border_style="bright_cyan",
            show_lines=False,
            expand=True,
        )
        for index, column in enumerate(columns):
            output.add_column(
                str(column),
                overflow="fold",
                style="bold bright_green" if index == 0 else None,
            )
        for row in rows:
            cells = [Text(str(value)) for value in row]
            if title.startswith("MODULE SELECT") and len(cells) >= 4:
                status_style = {
                    "READY": "bold bright_green",
                    "LOCAL DATA": "bright_cyan",
                    "OFFLINE": "bright_magenta",
                    "CONSENT": "bold bright_yellow",
                    "CONTROL": "bright_cyan",
                    "CONFIG": "bright_magenta",
                    "INFO": "bright_magenta",
                    "HELP": "bright_cyan",
                    "EXIT": "bold bright_red",
                }.get(str(row[-1]), "white")
                cells[-1].stylize(status_style)
            output.add_row(*cells)
        console.print(output)
        return

    print(f"\n{_fallback_color('== ' + title + ' ==', 'info')}")
    print(_fallback_color(" | ".join(str(column) for column in columns), "info"))
    for row in rows:
        values = [str(value) for value in row]
        if title.startswith("MODULE SELECT") and len(values) >= 4 and HAS_COLORAMA:
            color_name = "MAGENTA" if values[-1] in ("OFFLINE", "CONFIG", "INFO") else None
            if color_name:
                color = getattr(Fore, color_name)
                values[-1] = f"{color}{values[-1]}{Style.RESET_ALL}"
        print(" | ".join(values))


def project_credentials():
    panel(
        "LOCAL CLI",
        f"Version: {PROJECT_VERSION}\nMode: consent-first\n"
        "No network lookup or participant sharing starts without explicit action.",
        "bright_cyan",
    )


def dashboard(stats, daily_clicks=(), live_locations=()):
    panel(
        f"{PROJECT_NAME}  /  OPERATOR CONSOLE",
        "LOCAL CONTROL  |  EXPLICIT CONSENT  |  NO UNIQUE VISITOR TRACKING",
        "bright_green",
    )
    table(
        "LIVE SYSTEM SUMMARY  /  CURRENT DATABASE",
        ("Measure", "Current value"),
        (
            ("Campaign links", stats["links"]),
            ("Consented continue actions", stats["clicks"]),
            ("Active location sessions", stats["active_sessions"]),
            ("Active location shares", stats["active_location_shares"]),
            ("Expired location sessions", stats["expired_sessions"]),
            (
                "Unique visitors",
                stats["unique_visitors"]
                if stats["unique_visitors"] is not None
                else "Not collected",
            ),
        ),
    )

    menu_rows = (
        (code, name, MENU_DETAILS[code][0], MENU_DETAILS[code][1])
        for code, name in MENU_ITEMS
    )
    table("MODULE SELECT  /  ENTER A NUMBER", ("ID", "MODULE", "FUNCTION", "MODE"), menu_rows)

    if live_locations:
        table(
            "ACTIVE CONSENTED LOCATION UPDATES",
            ("Session", "Latitude", "Longitude", "Accuracy", "Last update"),
            (
                (
                    item["id"],
                    f"{item['latitude']:.6f}",
                    f"{item['longitude']:.6f}",
                    f"+/-{item['accuracy']:.0f} m",
                    item["updated_at"],
                )
                for item in live_locations
            ),
        )

    if daily_clicks:
        table(
            "7-DAY CONSENTED ACTIVITY",
            ("Date", "Continue actions"),
            daily_clicks,
        )

    if HAS_RICH:
        console.print(
            Text(
                "Enter a module number  |  Enter refreshes current data  |  00 exits",
                style="dim",
            )
        )
        console.print(Text("YPISHER-ID >", style="bold bright_green"), end=" ")
    else:
        print("Enter a module number | Enter refreshes current data | 00 exits")
        print(_fallback_color("YPISHER-ID >", "success"), end=" ", flush=True)


def _start_operation_status(operation_state):
    if HAS_RICH:
        operation_state["status"] = console.status(
            f"[bold bright_cyan]RUNNING[/bold bright_cyan]  {operation_state['name']}",
            spinner="dots",
            spinner_style="bright_green",
        )
        operation_state["status"].start()


def _pause_operation(operation_state):
    if not operation_state["running"]:
        return
    operation_state["elapsed"] += time.perf_counter() - operation_state["started"]
    operation_state["running"] = False
    status = operation_state.pop("status", None)
    if status:
        status.stop()


def _resume_operation(operation_state):
    if operation_state["running"]:
        return
    operation_state["started"] = time.perf_counter()
    operation_state["running"] = True
    _start_operation_status(operation_state)


def prompt(message=""):
    paused = list(_ACTIVE_OPERATIONS)
    for operation_state in paused:
        _pause_operation(operation_state)
    try:
        return input(message)
    finally:
        for operation_state in reversed(paused):
            _resume_operation(operation_state)


@contextmanager
def operation(name):
    """Show an honest running state and wall-clock duration for one operation."""
    operation_state = {
        "name": name,
        "elapsed": 0.0,
        "started": time.perf_counter(),
        "running": True,
    }
    _ACTIVE_OPERATIONS.append(operation_state)
    if not HAS_RICH:
        print(_fallback_color(f"[RUNNING] {name}", "info"))
    try:
        yield
    except (KeyboardInterrupt, EOFError):
        _pause_operation(operation_state)
        elapsed = operation_state["elapsed"]
        notify(f"Interrupted: {name}  |  {elapsed:.2f}s", "warning")
        raise
    except Exception:
        _pause_operation(operation_state)
        elapsed = operation_state["elapsed"]
        notify(f"Failed: {name}  |  {elapsed:.2f}s", "error")
        raise
    finally:
        _pause_operation(operation_state)
        _ACTIVE_OPERATIONS.remove(operation_state)
    elapsed = operation_state["elapsed"]
    notify(f"Complete: {name}  |  {elapsed:.2f}s", "success")


def transition(module):
    print()
    notify(f"Opening module: {module}", "info")


def startup():
    banner()
    project_credentials()
