import secrets
from datetime import datetime, timedelta, timezone

import config
from database import connect
from modules.link_generator import isoformat, validate_destination


class UpdateRateLimitError(Exception):
    pass


def _now():
    return datetime.now(timezone.utc)


def create_session(hours=None, destination=None):
    hours = config.LOCATION_SESSION_HOURS if hours is None else hours
    if not isinstance(hours, int) or isinstance(hours, bool) or not 1 <= hours <= 24:
        raise ValueError("Location sessions must expire within 1 to 24 hours.")
    if destination is not None:
        destination = validate_destination(destination)
    root = config.service_base_url()
    token = secrets.token_urlsafe(32)
    created = isoformat(_now())
    expires = isoformat(_now() + timedelta(hours=hours))
    with connect() as db:
        cursor = db.execute(
            """INSERT INTO location_sessions
               (token,created_at,expires_at,status,destination)
               VALUES(?,?,?,'pending',?)""",
            (token, created, expires, destination),
        )
        session_id = cursor.lastrowid
    return {
        "id": session_id,
        "token": token,
        "created_at": created,
        "expires_at": expires,
        "destination": destination,
        "url": f"{root}/location/{token}",
    }


def get_session(token):
    with connect() as db:
        row = db.execute("SELECT * FROM location_sessions WHERE token=?", (token,)).fetchone()
    if not row:
        return None
    session = dict(row)
    if session["status"] in ("pending", "sharing") and session["expires_at"] <= isoformat(_now()):
        expire_session(session["id"])
        session.update(status="expired", latitude=None, longitude=None, accuracy=None, updated_at=None)
    return session


def grant_consent(token):
    session = get_session(token)
    if not session or session["status"] != "pending":
        raise ValueError("This sharing session is invalid, expired, or no longer active.")
    now = isoformat(_now())
    with connect() as db:
        cursor = db.execute(
            "UPDATE location_sessions SET status='sharing',consent_at=? WHERE id=? AND status='pending'",
            (now, session["id"]),
        )
        if cursor.rowcount != 1:
            raise ValueError("This sharing session is no longer pending.")
        db.execute(
            "INSERT INTO location_events(session_id,event,created_at) VALUES(?,?,?)",
            (session["id"], "consent_granted", now),
        )


def update_location(token, latitude, longitude, accuracy):
    session = get_session(token)
    if not session or session["status"] != "sharing":
        raise ValueError("Location sharing has not been authorized or has ended.")
    if session["updated_at"]:
        last_update = datetime.fromisoformat(session["updated_at"].replace("Z", "+00:00"))
        if (_now() - last_update).total_seconds() < 5:
            raise UpdateRateLimitError("Location updates are limited to one every five seconds.")
    values = (latitude, longitude, accuracy)
    if not all(isinstance(value, (int, float)) for value in values):
        raise ValueError("Location values must be numeric.")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180 or not 0 <= accuracy <= 100000:
        raise ValueError("Location values are outside valid ranges.")
    now = isoformat(_now())
    with connect() as db:
        db.execute(
            """UPDATE location_sessions
               SET latitude=?,longitude=?,accuracy=?,updated_at=?
               WHERE id=? AND status='sharing'""",
            (latitude, longitude, accuracy, now, session["id"]),
        )
        if session["latitude"] is None:
            db.execute(
                "INSERT INTO location_events(session_id,event,created_at) VALUES(?,?,?)",
                (session["id"], "location_sharing_started", now),
            )


def stop_session(token):
    session = get_session(token)
    if not session:
        raise ValueError("No location session exists with that token.")
    if session["status"] in ("revoked", "expired"):
        return
    now = isoformat(_now())
    with connect() as db:
        db.execute(
            """UPDATE location_sessions SET status='revoked',latitude=NULL,longitude=NULL,
               accuracy=NULL,updated_at=NULL WHERE id=?""",
            (session["id"],),
        )
        db.execute(
            "INSERT INTO location_events(session_id,event,created_at) VALUES(?,?,?)",
            (session["id"], "sharing_stopped", now),
        )


def stop_session_by_id(session_id):
    with connect() as db:
        row = db.execute("SELECT token FROM location_sessions WHERE id=?", (session_id,)).fetchone()
    if not row:
        raise ValueError("No location session exists with that ID.")
    stop_session(row["token"])


def expire_session(session_id):
    now = isoformat(_now())
    with connect() as db:
        cursor = db.execute(
            """UPDATE location_sessions SET status='expired',latitude=NULL,longitude=NULL,
               accuracy=NULL,updated_at=NULL WHERE id=? AND status IN ('pending','sharing')""",
            (session_id,),
        )
        if cursor.rowcount:
            db.execute(
                "INSERT INTO location_events(session_id,event,created_at) VALUES(?,?,?)",
                (session_id, "session_expired", now),
            )


def purge_location_records():
    now = isoformat(_now())
    cutoff = isoformat(_now() - timedelta(days=config.LOCATION_RECORD_RETENTION_DAYS))
    with connect() as db:
        rows = db.execute(
            """SELECT id FROM location_sessions
               WHERE status IN ('pending','sharing') AND expires_at <= ?""",
            (now,),
        ).fetchall()
        for row in rows:
            db.execute(
                """UPDATE location_sessions SET status='expired',latitude=NULL,longitude=NULL,
                   accuracy=NULL,updated_at=NULL WHERE id=?""",
                (row["id"],),
            )
            db.execute(
                "INSERT INTO location_events(session_id,event,created_at) VALUES(?,?,?)",
                (row["id"], "session_expired", now),
            )
        cursor = db.execute("DELETE FROM location_sessions WHERE created_at < ?", (cutoff,))
    return cursor.rowcount


def list_sessions():
    with connect() as db:
        rows = db.execute("SELECT * FROM location_sessions ORDER BY id DESC").fetchall()
    result = []
    for row in rows:
        item = get_session(row["token"])
        if item:
            result.append(item)
    return result


