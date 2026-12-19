import json
import secrets
from datetime import datetime, timedelta, timezone

import config
from database import connect
from modules.link_generator import isoformat

MAX_SIGNAL_BYTES = 192 * 1024
MAX_QUEUED_SIGNALS = 250
MAX_SCREENSHOT_BYTES = 5 * 1024 * 1024
SCREENSHOT_RESPONSE_SECONDS = 120


def _now():
    return datetime.now(timezone.utc)


def _expire_row(db, row, now):
    if row["status"] not in ("pending", "sharing"):
        return row["status"]
    expiry = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
    last_activity = datetime.fromisoformat(row["last_activity"].replace("Z", "+00:00"))
    inactive = (
        row["status"] == "sharing"
        and (now - last_activity).total_seconds() >= config.SCREEN_INACTIVE_SECONDS
    )
    if expiry <= now or inactive:
        now_text = isoformat(now)
        db.execute(
            """UPDATE screen_sessions SET status='expired',stopped_at=?
               WHERE id=? AND status IN ('pending','sharing')""",
            (now_text, row["id"]),
        )
        db.execute(
            """UPDATE screenshot_requests SET status='expired',updated_at=?
               WHERE session_id=? AND status IN ('requested','approved')""",
            (now_text, row["id"]),
        )
        db.execute("DELETE FROM screen_signals WHERE session_id=?", (row["id"],))
        return "expired"
    return row["status"]


def expire_screen_sessions():
    now = _now()
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM screen_sessions WHERE status IN ('pending','sharing')"
        ).fetchall()
        for row in rows:
            _expire_row(db, row, now)


def create_screen_session(hours=None):
    hours = config.SCREEN_SESSION_HOURS if hours is None else hours
    if not isinstance(hours, int) or isinstance(hours, bool) or not 1 <= hours <= 24:
        raise ValueError("Screen-sharing sessions must expire within 1 to 24 hours.")
    if config.SCREEN_INACTIVE_SECONDS < 30:
        raise ValueError("Screen-sharing inactivity timeout must be at least 30 seconds.")
    root = config.service_base_url()
    share_token = secrets.token_urlsafe(32)
    viewer_token = secrets.token_urlsafe(32)
    created = isoformat(_now())
    expires = isoformat(_now() + timedelta(hours=hours))
    with connect() as db:
        cursor = db.execute(
            """INSERT INTO screen_sessions
               (share_token,viewer_token,created_at,expires_at,last_activity,status)
               VALUES(?,?,?,?,?,'pending')""",
            (share_token, viewer_token, created, expires, created),
        )
        session_id = cursor.lastrowid
    return {
        "id": session_id,
        "share_token": share_token,
        "viewer_token": viewer_token,
        "created_at": created,
        "expires_at": expires,
        "share_url": f"{root}/screen/{share_token}",
        "viewer_url": f"{root}/screen/view/{viewer_token}",
    }


def _session_for_token(token, role):
    token_column = {"share": "share_token", "viewer": "viewer_token"}.get(role)
    if token_column is None:
        raise ValueError("Unknown screen-sharing role.")
    now = _now()
    with connect() as db:
        row = db.execute(
            f"SELECT * FROM screen_sessions WHERE {token_column}=?", (token,)
        ).fetchone()
        if row:
            status = _expire_row(db, row, now)
    if not row:
        return None
    result = dict(row)
    result["status"] = status
    result["share_status"] = result["status"]
    result.pop("share_token")
    result.pop("viewer_token")
    return result


def get_share_session(token):
    return _session_for_token(token, "share")


def get_viewer_session(token):
    return _session_for_token(token, "viewer")


def touch_session(token, role):
    session = _session_for_token(token, role)
    if not session or session["share_status"] not in ("pending", "sharing"):
        raise ValueError("This screen-sharing session has expired or stopped.")
    now = isoformat(_now())
    with connect() as db:
        cursor = db.execute(
            """UPDATE screen_sessions SET last_activity=?
               WHERE id=? AND status IN ('pending','sharing')""",
            (now, session["id"]),
        )
        if cursor.rowcount != 1:
            raise ValueError("This screen-sharing session has expired or stopped.")
    return session


def start_screen_sharing(token):
    session = touch_session(token, "share")
    if session["share_status"] == "sharing":
        return
    now = isoformat(_now())
    with connect() as db:
        cursor = db.execute(
            """UPDATE screen_sessions SET status='sharing',sharing_started_at=?,last_activity=?
               WHERE id=? AND status='pending'""",
            (now, now, session["id"]),
        )
        if cursor.rowcount != 1:
            current = get_share_session(token)
            if current and current["share_status"] == "sharing":
                return
            raise ValueError("This screen-sharing session is no longer available.")


def stop_screen_session(token, role):
    session = _session_for_token(token, role)
    if not session:
        raise ValueError("No screen-sharing session exists with that link.")
    if session["share_status"] in ("stopped", "expired"):
        return
    now = isoformat(_now())
    with connect() as db:
        db.execute(
            """UPDATE screen_sessions SET status='stopped',stopped_at=?,last_activity=?
               WHERE id=? AND status IN ('pending','sharing')""",
            (now, now, session["id"]),
        )
        db.execute(
            """UPDATE screenshot_requests SET status='expired',updated_at=?
               WHERE session_id=? AND status IN ('requested','approved')""",
            (now, session["id"]),
        )
        db.execute("DELETE FROM screen_signals WHERE session_id=?", (session["id"],))


def stop_screen_session_by_id(session_id):
    expire_screen_sessions()
    with connect() as db:
        row = db.execute("SELECT id,status FROM screen_sessions WHERE id=?", (session_id,)).fetchone()
        if not row:
            raise ValueError("No screen-sharing session exists with that ID.")
        if row["status"] in ("pending", "sharing"):
            now = isoformat(_now())
            db.execute(
                """UPDATE screen_sessions SET status='stopped',stopped_at=?,last_activity=?
                   WHERE id=?""",
                (now, now, session_id),
            )
            db.execute(
                """UPDATE screenshot_requests SET status='expired',updated_at=?
                   WHERE session_id=? AND status IN ('requested','approved')""",
                (now, session_id),
            )
            db.execute("DELETE FROM screen_signals WHERE session_id=?", (session_id,))


def list_screen_sessions():
    expire_screen_sessions()
    with connect() as db:
        rows = db.execute(
            """SELECT id,created_at,expires_at,last_activity,status,sharing_started_at,stopped_at
               FROM screen_sessions ORDER BY id DESC"""
        ).fetchall()
    return [dict(row) for row in rows]


def screen_session_urls(session_id):
    expire_screen_sessions()
    with connect() as db:
        row = db.execute(
            """SELECT share_token,viewer_token,status FROM screen_sessions WHERE id=?""",
            (session_id,),
        ).fetchone()
    if not row:
        raise ValueError("No screen-sharing session exists with that ID.")
    root = config.service_base_url()
    return {
        "status": row["status"],
        "share_url": f"{root}/screen/{row['share_token']}",
        "viewer_url": f"{root}/screen/view/{row['viewer_token']}",
    }


def request_screenshot_by_id(session_id):
    with connect() as db:
        row = db.execute(
            "SELECT viewer_token FROM screen_sessions WHERE id=?", (session_id,)
        ).fetchone()
    if not row:
        raise ValueError("No screen-sharing session exists with that ID.")
    return request_screenshot(row["viewer_token"])


def enqueue_signal(token, role, kind, payload):
    session = touch_session(token, role)
    if session["share_status"] != "sharing":
        raise ValueError("Screen sharing has not started yet.")
    if not isinstance(payload, dict) or kind not in ("offer", "answer", "candidate"):
        raise ValueError("Invalid WebRTC signaling message.")
    if kind in ("offer", "answer"):
        if payload.get("type") != kind or not isinstance(payload.get("sdp"), str):
            raise ValueError("Invalid WebRTC session description.")
    elif (
        not isinstance(payload.get("candidate"), str)
        or len(payload["candidate"]) > 4096
    ):
        raise ValueError("Invalid WebRTC ICE candidate.")
    encoded = json.dumps(payload, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > MAX_SIGNAL_BYTES:
        raise ValueError("WebRTC signaling message is too large.")
    recipient = "viewer" if role == "share" else "share"
    with connect() as db:
        queued = db.execute(
            "SELECT COUNT(*) FROM screen_signals WHERE session_id=?",
            (session["id"],),
        ).fetchone()[0]
        if queued >= MAX_QUEUED_SIGNALS:
            raise ValueError("This session has too many queued signaling messages.")
        db.execute(
            """INSERT INTO screen_signals(session_id,recipient,kind,payload,created_at)
               VALUES(?,?,?,?,?)""",
            (session["id"], recipient, kind, encoded, isoformat(_now())),
        )


def poll_signals(token, role, after_id):
    session = touch_session(token, role)
    if not isinstance(after_id, int) or after_id < 0:
        raise ValueError("Signal cursor must be a non-negative integer.")
    with connect() as db:
        rows = db.execute(
            """SELECT id,kind,payload FROM screen_signals
               WHERE session_id=? AND recipient=? AND id>? ORDER BY id LIMIT 100""",
            (session["id"], role, after_id),
        ).fetchall()
        db.executemany("DELETE FROM screen_signals WHERE id=?", ((row["id"],) for row in rows))
    return [
        {"id": row["id"], "kind": row["kind"], "payload": json.loads(row["payload"])}
        for row in rows
    ]


def request_screenshot(viewer_token):
    session = touch_session(viewer_token, "viewer")
    if session["share_status"] != "sharing":
        raise ValueError("Screenshots are available only during an active share.")
    now = isoformat(_now())
    with connect() as db:
        cutoff = isoformat(_now() - timedelta(seconds=SCREENSHOT_RESPONSE_SECONDS))
        db.execute(
            """UPDATE screenshot_requests SET status='expired',updated_at=?
               WHERE session_id=? AND status IN ('requested','approved') AND created_at<=?""",
            (now, session["id"], cutoff),
        )
        pending = db.execute(
            """SELECT 1 FROM screenshot_requests
               WHERE session_id=? AND status IN ('requested','approved','saving') LIMIT 1""",
            (session["id"],),
        ).fetchone()
        if pending:
            raise ValueError("A screenshot request is already awaiting the participant.")
        cursor = db.execute(
            """INSERT INTO screenshot_requests(session_id,status,created_at,updated_at)
               VALUES(?,'requested',?,?)""",
            (session["id"], now, now),
        )
        return cursor.lastrowid


def pending_screenshot_requests(share_token):
    session = touch_session(share_token, "share")
    now = isoformat(_now())
    cutoff = isoformat(_now() - timedelta(seconds=SCREENSHOT_RESPONSE_SECONDS))
    with connect() as db:
        db.execute(
            """UPDATE screenshot_requests SET status='expired',updated_at=?
               WHERE session_id=? AND status IN ('requested','approved') AND created_at<=?""",
            (now, session["id"], cutoff),
        )
        rows = db.execute(
            """SELECT id,created_at FROM screenshot_requests
               WHERE session_id=? AND status='requested' ORDER BY id""",
            (session["id"],),
        ).fetchall()
    return [dict(row) for row in rows]


def respond_to_screenshot(share_token, request_id, approved):
    session = touch_session(share_token, "share")
    if not isinstance(approved, bool):
        raise ValueError("Screenshot decision must be approved or denied.")
    now = isoformat(_now())
    new_status = "approved" if approved else "denied"
    with connect() as db:
        cursor = db.execute(
            """UPDATE screenshot_requests SET status=?,updated_at=?
               WHERE id=? AND session_id=? AND status='requested'""",
            (new_status, now, request_id, session["id"]),
        )
        if cursor.rowcount != 1:
            raise ValueError("This screenshot request is no longer pending.")


def screenshot_request_status(viewer_token, request_id):
    session = touch_session(viewer_token, "viewer")
    with connect() as db:
        row = db.execute(
            """SELECT id,status,created_at,updated_at FROM screenshot_requests
               WHERE id=? AND session_id=?""",
            (request_id, session["id"]),
        ).fetchone()
    if not row:
        raise ValueError("No screenshot request exists with that ID.")
    return dict(row)


def save_approved_screenshot(share_token, request_id, image):
    session = touch_session(share_token, "share")
    if not isinstance(image, bytes) or not image.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Only valid PNG screenshots are accepted.")
    if not image or len(image) > MAX_SCREENSHOT_BYTES:
        raise ValueError("Screenshot must be no larger than 5 MB.")
    config.SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    filename = (
        f"screen-session-{session['id']}-"
        f"{_now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}.png"
    )
    path = config.SCREENSHOTS_DIR / filename
    try:
        with connect() as db:
            cursor = db.execute(
                """UPDATE screenshot_requests SET status='saving',updated_at=?
                   WHERE id=? AND session_id=? AND status='approved'""",
                (isoformat(_now()), request_id, session["id"]),
            )
            if cursor.rowcount != 1:
                raise ValueError("The participant has not approved this screenshot.")
            path.write_bytes(image)
            db.execute(
                """UPDATE screenshot_requests SET status='saved',image_path=?,updated_at=?
                   WHERE id=?""",
                (str(path), isoformat(_now()), request_id),
            )
    except Exception:
        if path.exists():
            path.unlink()
        raise
    return path


def list_saved_screenshots():
    with connect() as db:
        rows = db.execute(
            """SELECT r.id AS request_id,s.id AS session_id,r.created_at AS requested_at,
                      r.updated_at AS saved_at,r.image_path
               FROM screenshot_requests r
               JOIN screen_sessions s ON s.id=r.session_id
               WHERE r.status='saved' ORDER BY r.id DESC"""
        ).fetchall()
    return [dict(row) for row in rows]
