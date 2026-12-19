import argparse
import sqlite3
import sys
import webbrowser
from pathlib import Path

import config
import database
from modules.activity_analytics import event_summary
from modules.click_analytics import dashboard as link_dashboard, recent_daily_clicks
from modules.click_analytics import purge_old_analytics
from modules.device_intelligence import classify_user_agent
from modules.ip_intelligence import inspect_operator_supplied_address
from modules.link_generator import create_link, set_link_active
from modules.location_sharing import create_session, list_sessions, purge_location_records
from modules.report_generator import export_report
from modules.session_manager import (
    active_location_details,
    dashboard_stats,
    revoke_location_by_id,
)
from modules.screen_sharing import (
    create_screen_session,
    list_saved_screenshots,
    list_screen_sessions,
    request_screenshot_by_id,
    screen_session_urls,
    stop_screen_session_by_id,
)
from modules.terminal_ui import (
    DEVELOPER,
    GITHUB_URL,
    MENU_ITEMS,
    PROJECT_NAME,
    PROJECT_VERSION,
    TAGLINE,
    dashboard as show_dashboard,
    notify,
    operation,
    panel,
    prompt,
    startup,
    table,
    transition,
)

PROJECT_STATUS = "Development"
PROJECT_LICENSE = "MIT License"


def show_click_analytics():
    rows = link_dashboard()
    table(
        "CONSENTED CLICK ANALYTICS",
        ("ID", "Campaign", "Status", "Clicks", "First action", "Last action"),
        (
            (
                row["id"],
                row["campaign"],
                row["status"],
                row["clicks"],
                row["first_visit"] or "-",
                row["last_visit"] or "-",
            )
            for row in rows
        ),
        "No campaign links yet. Click counts reflect only visitors who opted in.",
    )
    notify("Counts are consented continue actions. Unique visitors are not collected.", "info")


def notify_link_access():
    if config.PUBLIC_BASE_URL:
        notify(
            f"Ensure your HTTPS deployment is running at {config.PUBLIC_BASE_URL}.",
            "warning",
        )
    else:
        notify(
            "Local-only link: open it on this computer. Start the web service in "
            "another terminal with `ypisher --serve` before visiting it.",
            "warning",
        )


def create_campaign():
    panel(
        "LINK GENERATOR",
        "Create a disclosed campaign link or an optional, consent-based location-sharing link.",
        "bright_cyan",
    )
    link_type = prompt(
        "Link type [1] campaign analytics  [2] optional live location [1]: "
    ).strip() or "1"
    if link_type == "2":
        destination = prompt("Destination URL to show (http/https): ").strip()
        hours_text = prompt(
            f"Location-session lifetime in hours (1-24, default {config.LOCATION_SESSION_HOURS}): "
        ).strip()
        hours = int(hours_text) if hours_text else config.LOCATION_SESSION_HOURS
        session = create_session(hours, destination=destination)
        notify(f"Unique consent-based location link: {session['url']}", "success")
        notify(f"Destination shown to the recipient: {session['destination']}", "info")
        notify(
            "The recipient can decline, or explicitly consent and grant browser "
            "location permission. Sharing can be stopped at any time.",
            "info",
        )
        notify_link_access()
        return
    if link_type != "1":
        raise ValueError("Choose 1 for a campaign link or 2 for a location-sharing link.")

    campaign = prompt("Campaign name: ").strip()
    destination = prompt("Destination URL (http/https): ").strip()
    days_text = prompt("Expire after days (blank = no expiry): ").strip()
    days = int(days_text) if days_text else None
    link = create_link(campaign, destination, days)
    notify(f"Campaign link created: {link['url']}", "success")
    notify(f"Destination: {link['destination']}", "info")
    notify("No click is recorded until a visitor chooses analytics consent.", "info")
    notify_link_access()


def show_ip_intelligence():
    panel(
        "IP INTELLIGENCE",
        "Local address parsing only. No external lookup, geolocation, or network request is performed.",
        "bright_cyan",
    )
    value = prompt("IP address (blank to cancel): ").strip()
    if value:
        result = inspect_operator_supplied_address(value)
        table("LOCAL ADDRESS FACTS", ("Property", "Value"), result.items())


def show_device_intelligence():
    panel(
        "DEVICE INTELLIGENCE",
        "Classifies a user-agent string you provide. It is processed locally and never saved.",
        "bright_cyan",
    )
    value = prompt("User-agent string (blank to cancel): ").strip()
    if value:
        result = classify_user_agent(value)
        table("LOCAL CLASSIFICATION", ("Property", "Value"), result.items())


def create_location_session():
    panel(
        "AUTHORIZED LIVE LOCATION",
        "Creates a consent page. The participant must agree and then grant their browser's location permission.",
        "bright_cyan",
    )
    hours_text = prompt(
        f"Session lifetime in hours (1-24, default {config.LOCATION_SESSION_HOURS}): "
    ).strip()
    hours = int(hours_text) if hours_text else config.LOCATION_SESSION_HOURS
    item = create_session(hours)
    notify(f"Consent page: {item['url']}", "success")
    notify(f"Expires at: {item['expires_at']}", "info")
    notify("Treat this URL as a secret; share only with the intended participant.", "warning")


def show_activity_analytics():
    events = event_summary()
    table(
        "FIRST-PARTY ACTIVITY EVENTS",
        ("Event", "Count", "First seen", "Last seen"),
        ((row["event"], row["total"], row["first_at"], row["last_at"]) for row in events),
        "No consent or location-session events recorded.",
    )
    notify("Events are limited to consent and session activity on YPISHER-ID2 pages.", "info")


def session_rows():
    links = link_dashboard()
    sessions = list_sessions()
    table(
        "CAMPAIGN LINKS",
        ("ID", "Campaign", "Status", "Consented clicks", "Expires"),
        (
            (row["id"], row["campaign"], row["status"], row["clicks"], row["expires_at"] or "Never")
            for row in links
        ),
        "No campaign links created.",
    )
    table(
        "LOCATION SESSIONS",
        ("ID", "Status", "Created", "Last update", "Expires", "Consent", "Latest authorized location"),
        (
            (
                row["id"],
                row["status"],
                row["created_at"],
                row["updated_at"] or "-",
                row["expires_at"],
                row["consent_at"] or "-",
                (
                    f"{row['latitude']:.5f}, {row['longitude']:.5f} (±{row['accuracy']:.0f} m)"
                    if row["status"] == "sharing" and row["latitude"] is not None
                    else "-"
                ),
            )
            for row in sessions
        ),
        "No location sessions created.",
    )
    return links, sessions


def manage_sessions():
    links, sessions = session_rows()
    print("\nSession action: [R] revoke location session  [D] deactivate campaign link  [Enter] back")
    action = prompt("SESSION MANAGER > ").strip().lower()
    if action == "r":
        if not sessions:
            notify("There are no location sessions to revoke.", "warning")
            return
        session_id = int(prompt("Location session ID to revoke: ").strip())
        revoke_location_by_id(session_id)
        notify("Session revoked; stored coordinates were erased.", "success")
    elif action == "d":
        if not links:
            notify("There are no campaign links to deactivate.", "warning")
            return
        link_id = int(prompt("Campaign link ID to deactivate: ").strip())
        set_link_active(link_id, False)
        notify(f"Campaign link {link_id} deactivated.", "success")


def show_settings():
    settings = (
        ("Database", str(config.DATABASE_PATH)),
        ("Analytics retention (days)", config.ANALYTICS_RETENTION_DAYS),
        ("Location record retention (days)", config.LOCATION_RECORD_RETENTION_DAYS),
        ("Default location session (hours)", config.LOCATION_SESSION_HOURS),
        ("Default screen session (hours)", config.SCREEN_SESSION_HOURS),
        ("Screen inactivity timeout (seconds)", config.SCREEN_INACTIVE_SECONDS),
        ("Service bind address", f"{config.HOST}:{config.PORT}"),
        ("Public URL configured", "yes" if config.PUBLIC_BASE_URL else "no"),
        ("Unique visitor tracking", "disabled / not collected"),
        ("GPS sharing", "explicit consent + browser permission"),
    )
    table("OPERATOR SETTINGS", ("Setting", "Value"), settings)


def show_project_info():
    panel(
        "PROJECT INFORMATION",
        f"Tool Name: {PROJECT_NAME}\n"
        f"GitHub: {GITHUB_URL}\n"
        f"License: {PROJECT_LICENSE}",
        "bright_cyan",
    )


def show_developer_info():
    panel(
        "DEVELOPER INFORMATION",
        f"Developer: {DEVELOPER}\n"
        f"GitHub: {GITHUB_URL}",
        "bright_cyan",
    )


def show_version_info():
    panel(
        "VERSION INFORMATION",
        f"Tool: {PROJECT_NAME}\n"
        f"Version: {PROJECT_VERSION}\n"
        f"Status: {PROJECT_STATUS}",
        "bright_cyan",
    )


def show_help():
    panel(
        "HELP & DOCUMENTATION",
        "01: Create campaign links or explicit-consent location-sharing links.\n"
        "02: Review opted-in campaign click counts.\n"
        "03, 05: Inspect operator-supplied IP and device strings locally.\n"
        "04: Create a standalone location-sharing session.\n"
        "06-08: Review activity, manage sessions, and export reports.\n"
        "13: Create and manage participant-approved screen-sharing sessions.\n"
        "09: View active operator settings.\n"
        "10-11: View project and developer information.\n"
        "12: Show this help page.\n"
        "14: View project version and development status.\n"
        "00: Exit safely.\n\n"
        "Full documentation: README.md in the project folder.",
        "bright_cyan",
    )


def report_generator():
    fmt = prompt("Export format [json/txt/csv]: ").strip().lower()
    path = export_report(fmt)
    notify(f"Report written to {path}", "success")


def link_generator_preview():
    panel(
        "LINK GENERATOR · PREVIEW",
        "No records are created in preview mode.\n\n"
        "Campaign name: entered by operator\n"
        "Destination: validated http:// or https:// URL\n"
        "Expiry: optional, 1–365 days\n"
        "Output: unique disclosed campaign URL\n"
        "Optional: generate a separate, consent-based location link",
        "bright_cyan",
    )


def _show_screen_sessions():
    rows = list_screen_sessions()
    table(
        "LIVE SCREEN-SHARING SESSIONS",
        ("ID", "Status", "Created", "Last activity", "Expires", "Sharing started", "Stopped"),
        (
            (
                row["id"],
                row["status"],
                row["created_at"],
                row["last_activity"],
                row["expires_at"],
                row["sharing_started_at"] or "-",
                row["stopped_at"] or "-",
            )
            for row in rows
        ),
        "No screen-sharing sessions yet.",
    )
    return rows


def generate_screen_sharing_link():
    hours_text = prompt(
        f"Session lifetime in hours (1-24, default {config.SCREEN_SESSION_HOURS}): "
    ).strip()
    hours = int(hours_text) if hours_text else config.SCREEN_SESSION_HOURS
    session = create_screen_session(hours)
    panel(
        "LIVE SCREEN-SHARING LINKS",
        f"Participant invitation (share only with the intended participant):\n{session['share_url']}\n\n"
        f"Authorized viewer link (keep private):\n{session['viewer_url']}\n\n"
        f"Session ID: {session['id']}  |  Expires: {session['expires_at']}",
        "bright_green",
    )
    notify("The participant must select a screen/window and approve the browser's permission prompt.", "info")
    notify("Send only the participant invitation to the person sharing; keep the viewer link private.", "warning")
    notify("Cross-device screen capture requires HTTPS. Configure the service's public HTTPS origin before sharing.", "warning")
    if not config.PUBLIC_BASE_URL:
        notify("No public HTTPS origin is configured; the default localhost links work only on this computer.", "warning")


def open_live_screen_viewer():
    _show_screen_sessions()
    session_id = int(prompt("Session ID to open (blank is not accepted): ").strip())
    links = screen_session_urls(session_id)
    if links["status"] not in ("pending", "sharing"):
        notify(f"Session is {links['status']} and cannot be viewed.", "warning")
        return
    if webbrowser.open(links["viewer_url"]):
        notify("Authorized viewer opened. Keep this viewer link private.", "success")
    else:
        notify(f"Open this authorized viewer link in a browser: {links['viewer_url']}", "warning")


def take_screen_screenshot():
    _show_screen_sessions()
    session_id = int(prompt("Active session ID to request a screenshot: ").strip())
    request_id = request_screenshot_by_id(session_id)
    notify(
        f"Screenshot request {request_id} sent. The participant must approve it before one frame is captured and saved on this host.",
        "success",
    )


def view_saved_screenshots():
    screenshots = list_saved_screenshots()
    table(
        "PARTICIPANT-APPROVED SCREENSHOTS",
        ("Request", "Session", "Requested", "Saved", "Local file"),
        (
            (
                row["request_id"],
                row["session_id"],
                row["requested_at"],
                row["saved_at"],
                row["image_path"],
            )
            for row in screenshots
        ),
        "No participant-approved screenshots have been saved.",
    )
    if screenshots:
        request_id = prompt("Screenshot request ID to open (Enter to return): ").strip()
        if request_id:
            selected = next(
                (item for item in screenshots if item["request_id"] == int(request_id)), None
            )
            if not selected:
                raise ValueError("No saved screenshot exists with that request ID.")
            if not webbrowser.open(Path(selected["image_path"]).resolve().as_uri()):
                notify(f"Saved screenshot: {selected['image_path']}", "warning")


def manage_screen_sharing():
    sessions = _show_screen_sessions()
    active = [item for item in sessions if item["status"] in ("pending", "sharing")]
    if not active:
        notify("There are no active screen-sharing sessions to stop.", "warning")
        return
    session_id = int(prompt("Active session ID to stop: ").strip())
    stop_screen_session_by_id(session_id)
    notify(f"Screen-sharing session {session_id} stopped.", "success")


def screen_sharing_menu():
    actions = {
        "01": generate_screen_sharing_link,
        "02": _show_screen_sessions,
        "03": open_live_screen_viewer,
        "04": take_screen_screenshot,
        "05": view_saved_screenshots,
        "06": manage_screen_sharing,
        "07": report_generator,
    }
    while True:
        panel(
            "LIVE SCREEN-SHARING WORKFLOW",
            "[01] Create session and print separate participant/viewer links.\n"
            "[02] List session IDs, status, expiry, and activity.\n"
            "[03] Open the authorized viewer after the participant joins.\n"
            "[04] Request one screenshot; capture happens only after approval.\n"
            "[05] Open a screenshot already approved and saved on this host.\n"
            "[06] Stop an active session and clear its signaling queue.\n"
            "[07] Export a report of sessions and approved screenshots.\n"
            "[00] Return to the main menu.",
            "bright_green",
        )
        choice = prompt("Select Option: ").strip()
        if choice == "00":
            return True
        action = actions.get(choice)
        if action is None:
            notify("Unknown option. Choose a listed menu number.", "error")
            continue
        try:
            with operation(f"Screen sharing / {dict(MENU_ITEMS).get(choice, choice)}"):
                result = action()
            if result is False:
                return False
        except (ValueError, OSError, sqlite3.Error) as exc:
            notify(str(exc), "error")


def analytics_preview():
    panel(
        "CLICK ANALYTICS · PREVIEW",
        "Showing current SQLite records only. Empty database means zero rows; "
        "no sample clicks or visitors are inserted.",
        "bright_cyan",
    )
    show_click_analytics()


def session_preview():
    panel(
        "SESSION MANAGER · PREVIEW",
        "Showing current links and location sessions. Capability tokens are intentionally hidden.",
        "bright_cyan",
    )
    session_rows()


def visual_demo():
    database.initialize()
    startup()
    notify("VISUAL DEMO — current database values; no sample records are inserted.", "warning")
    show_dashboard(
        dashboard_stats(),
        recent_daily_clicks(),
        active_location_details(),
    )
    link_generator_preview()
    analytics_preview()
    session_preview()
    notify("End of visual demo. Run without --demo to use the interactive menu.", "success")


def dispatch(choice):
    actions = {
        "01": create_campaign,
        "02": show_click_analytics,
        "03": show_ip_intelligence,
        "04": create_location_session,
        "05": show_device_intelligence,
        "06": show_activity_analytics,
        "07": manage_sessions,
        "08": report_generator,
        "09": show_settings,
        "10": show_project_info,
        "11": show_developer_info,
        "12": show_help,
        "13": screen_sharing_menu,
        "14": show_version_info,
    }
    if choice == "00":
        return False
    action = actions.get(choice)
    if action is None:
        notify("Unknown option. Choose a listed menu number.", "error")
        return True
    try:
        transition(dict(MENU_ITEMS).get(choice, ""))
        if choice == "13":
            result = action()
        else:
            with operation(dict(MENU_ITEMS).get(choice, "Operation")):
                result = action()
        if result is False:
            return False
    except (ValueError, OSError, sqlite3.Error) as exc:
        notify(str(exc), "error")
    return True


def run_menu():
    with operation("Preparing local database and retention cleanup"):
        database.initialize()
        purge_old_analytics()
        purge_location_records()
    startup()
    while True:
        show_dashboard(
            dashboard_stats(),
            recent_daily_clicks(),
            active_location_details(),
        )
        choice = prompt().strip()
        if not choice:
            continue
        if not dispatch(choice):
            notify("Session closed. Privacy-first by design.", "success")
            return


def main():
    parser = argparse.ArgumentParser(
        description=f"{PROJECT_NAME} {PROJECT_VERSION} — {TAGLINE}"
    )
    parser.add_argument("--serve", action="store_true", help="run the local Flask server")
    parser.add_argument("--demo", action="store_true", help="show a visual tour using current data only")
    args = parser.parse_args()
    try:
        if args.serve:
            from app import run

            run()
            return 0
        if args.demo:
            visual_demo()
        else:
            run_menu()
    except (KeyboardInterrupt, EOFError):
        print("\n\nYPISHER-ID2 // safely terminated.")
        return 130
    except OSError as exc:
        notify(str(exc), "error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
