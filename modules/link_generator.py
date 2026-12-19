import re
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import config
from database import connect


def utc_now():
    return datetime.now(timezone.utc)


def isoformat(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_destination(value):
    if not isinstance(value, str):
        raise ValueError("Destination must be an absolute http:// or https:// URL.")
    value = value.strip()
    if any(ord(char) < 32 for char in value):
        raise ValueError("Destination contains invalid control characters.")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Destination must be a valid http:// or https:// URL.") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Destination must be an absolute http:// or https:// URL.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed.")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Destination port must be between 1 and 65535.")
    return value


def create_link(campaign, destination, expiration_days=None):
    if not isinstance(campaign, str):
        raise ValueError("Campaign name must be between 1 and 80 characters.")
    campaign = re.sub(r"\s+", " ", campaign.strip())
    if not campaign or len(campaign) > 80:
        raise ValueError("Campaign name must be between 1 and 80 characters.")
    destination = validate_destination(destination)
    expires_at = None
    if expiration_days is not None:
        if (
            not isinstance(expiration_days, int)
            or isinstance(expiration_days, bool)
            or not 1 <= expiration_days <= 365
        ):
            raise ValueError("Expiration must be between 1 and 365 days.")
        expires_at = isoformat(utc_now() + timedelta(days=expiration_days))
    base = config.service_base_url()
    token = secrets.token_urlsafe(24)
    created_at = isoformat(utc_now())
    with connect() as db:
        cursor = db.execute(
            """INSERT INTO links(token,campaign,destination,created_at,expires_at)
               VALUES(?,?,?,?,?)""",
            (token, campaign, destination, created_at, expires_at),
        )
        link_id = cursor.lastrowid
    return {
        "id": link_id,
        "token": token,
        "campaign": campaign,
        "destination": destination,
        "created_at": created_at,
        "expires_at": expires_at,
        "url": base + f"/s/{token}",
    }


def get_link(token):
    with connect() as db:
        row = db.execute("SELECT * FROM links WHERE token=?", (token,)).fetchone()
    return dict(row) if row else None


def is_link_active(link):
    if not link or not link["active"]:
        return False
    return not link["expires_at"] or link["expires_at"] > isoformat(utc_now())


def set_link_active(link_id, active):
    with connect() as db:
        cursor = db.execute("UPDATE links SET active=? WHERE id=?", (int(active), link_id))
        if cursor.rowcount == 0:
            raise ValueError("No link exists with that ID.")


def list_links():
    with connect() as db:
        rows = db.execute("SELECT * FROM links ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]
