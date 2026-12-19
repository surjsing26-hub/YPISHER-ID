import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import config
from database import connect
from modules.click_analytics import dashboard
from modules.location_sharing import list_sessions
from modules.screen_sharing import list_saved_screenshots, list_screen_sessions


def build_report():
    with connect() as db:
        events = db.execute(
            """SELECT s.id,s.created_at,s.expires_at,s.status,s.consent_at,
                      e.event,e.created_at AS event_at
               FROM location_sessions s LEFT JOIN location_events e ON e.session_id=s.id
               ORDER BY s.id,e.id"""
        ).fetchall()
    links = dashboard()
    sessions = list_sessions()
    screen_sessions = list_screen_sessions()
    screenshots = list_saved_screenshots()
    for link in links:
        link.pop("token", None)
    for session in sessions:
        session.pop("token", None)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": (
            "first-party consented analytics; no IP/user-agent analytics are stored. "
            "WebRTC signaling may transiently relay network candidates."
        ),
        "links": links,
        "location_sessions": sessions,
        "location_events": [dict(row) for row in events],
        "screen_sessions": screen_sessions,
        "approved_screenshots": screenshots,
    }


def export_report(fmt, output=None):
    fmt = fmt.lower()
    if fmt not in ("json", "txt", "csv"):
        raise ValueError("Format must be json, txt, or csv.")
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if output is None:
        output = config.REPORTS_DIR / (
            "fisher-report-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "." + fmt
        )
    path = Path(output).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    report = build_report()
    if fmt == "json":
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    elif fmt == "txt":
        lines = ["YPISHER-ID2 - CONSENTED FIRST-PARTY REPORT", f"Generated: {report['generated_at']}", ""]
        lines.append("LINK ANALYTICS (counts are consented continue actions, not unique visitors)")
        for link in report["links"]:
            lines.append(
                f"ID {link['id']} | {link['campaign']} | status={link['status']} | "
                f"clicks={link['clicks']} | first={link['first_visit'] or '-'} | "
                f"last={link['last_visit'] or '-'} | destination={link['destination']}"
            )
        lines.extend(["", "LOCATION SESSIONS"])
        for session in report["location_sessions"]:
            lines.append(
                f"ID {session['id']} | status={session['status']} | "
                f"created={session['created_at']} | expires={session['expires_at']} | "
                f"consent={session['consent_at'] or '-'}"
            )
        lines.extend(["", "LIVE SCREEN-SHARING SESSIONS"])
        for session in report["screen_sessions"]:
            lines.append(
                f"ID {session['id']} | status={session['status']} | "
                f"created={session['created_at']} | started={session['sharing_started_at'] or '-'} | "
                f"stopped={session['stopped_at'] or '-'} | expires={session['expires_at']}"
            )
        lines.extend(["", "PARTICIPANT-APPROVED SCREENSHOTS"])
        for screenshot in report["approved_screenshots"]:
            lines.append(
                f"Request {screenshot['request_id']} | session={screenshot['session_id']} | "
                f"saved={screenshot['saved_at']} | file={screenshot['image_path']}"
            )
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                ["record_type", "id", "campaign", "status", "count", "created_at",
                 "expires_at", "consent_at", "latitude", "longitude", "accuracy_m"]
            )
            for link in report["links"]:
                writer.writerow(
                    ["link", link["id"], link["campaign"], link["status"], link["clicks"],
                     link["created_at"], link["expires_at"] or "", "", "", "", ""]
                )
            for session in report["location_sessions"]:
                writer.writerow(
                    ["location_session", session["id"], "", session["status"], "",
                     session["created_at"], session["expires_at"], session["consent_at"] or "",
                     session["latitude"] if session["latitude"] is not None else "",
                     session["longitude"] if session["longitude"] is not None else "",
                     session["accuracy"] if session["accuracy"] is not None else ""]
                )
            for session in report["screen_sessions"]:
                writer.writerow(
                    ["screen_session", session["id"], "", session["status"], "",
                     session["created_at"], session["expires_at"], session["sharing_started_at"] or "",
                     "", "", ""]
                )
            for screenshot in report["approved_screenshots"]:
                writer.writerow(
                    ["approved_screenshot", screenshot["request_id"], "", "saved", "",
                     screenshot["requested_at"], "", screenshot["saved_at"], "", "", ""]
                )
    return path
