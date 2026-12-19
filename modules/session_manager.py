from datetime import datetime, timezone

from database import connect
from modules.link_generator import list_links
from modules.location_sharing import list_sessions, stop_session, stop_session_by_id


def dashboard_stats():
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with connect() as db:
        links = db.execute("SELECT COUNT(*) FROM links").fetchone()[0]
        clicks = db.execute(
            "SELECT COUNT(*) FROM analytics WHERE event='continue_after_analytics_consent'"
        ).fetchone()[0]
        active_sessions = db.execute(
            """SELECT COUNT(*) FROM location_sessions
               WHERE status IN ('pending','sharing') AND expires_at > ?""",
            (now,),
        ).fetchone()[0]
        expired_sessions = db.execute(
            """SELECT COUNT(*) FROM location_sessions
               WHERE status='expired' OR
                     (status IN ('pending','sharing') AND expires_at <= ?)""",
            (now,),
        ).fetchone()[0]
        active_location_shares = db.execute(
            """SELECT COUNT(*) FROM location_sessions
               WHERE status='sharing' AND expires_at > ?""",
            (now,),
        ).fetchone()[0]
    return {
        "links": links,
        "clicks": clicks,
        "unique_visitors": None,
        "active_sessions": active_sessions,
        "expired_sessions": expired_sessions,
        "active_location_shares": active_location_shares,
    }


def overview():
    return {"links": list_links(), "location_sessions": list_sessions()}


def active_location_details():
    return [
        {
            "id": session["id"],
            "latitude": session["latitude"],
            "longitude": session["longitude"],
            "accuracy": session["accuracy"],
            "updated_at": session["updated_at"],
        }
        for session in list_sessions()
        if session["status"] == "sharing" and session["latitude"] is not None
    ]


def revoke_location(token):
    stop_session(token)


def revoke_location_by_id(session_id):
    stop_session_by_id(session_id)
