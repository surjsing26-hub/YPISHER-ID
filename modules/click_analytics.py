from datetime import datetime, timedelta, timezone

import config
from database import connect
from modules.link_generator import isoformat


def record_opted_in_click(link_id):
    with connect() as db:
        db.execute(
            "INSERT INTO analytics(link_id,event,created_at) VALUES(?,?,?)",
            (link_id, "continue_after_analytics_consent", isoformat(datetime.now(timezone.utc))),
        )


def link_summary(link_id):
    with connect() as db:
        row = db.execute(
            """SELECT COUNT(*) AS clicks, MIN(created_at) AS first_visit,
                      MAX(created_at) AS last_visit
               FROM analytics WHERE link_id=? AND event='continue_after_analytics_consent'""",
            (link_id,),
        ).fetchone()
    return dict(row)


def recent_daily_clicks(days=7):
    if not 1 <= days <= 31:
        raise ValueError("The daily activity window must be between 1 and 31 days.")
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    end = today + timedelta(days=1)
    with connect() as db:
        rows = db.execute(
            """SELECT substr(created_at,1,10) AS day,COUNT(*) AS total
               FROM analytics
               WHERE event='continue_after_analytics_consent'
                 AND created_at >= ? AND created_at < ?
               GROUP BY substr(created_at,1,10)""",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
    counts = {row["day"]: row["total"] for row in rows}
    result = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        result.append((day, counts.get(day, 0)))
    return result


def dashboard():
    with connect() as db:
        rows = db.execute(
            """SELECT l.id,l.token,l.campaign,l.destination,l.created_at,l.expires_at,l.active,
                      COUNT(a.id) AS clicks, MIN(a.created_at) AS first_visit,
                      MAX(a.created_at) AS last_visit
               FROM links l LEFT JOIN analytics a ON a.link_id=l.id
               GROUP BY l.id ORDER BY l.id DESC"""
        ).fetchall()
    result = []
    now = isoformat(datetime.now(timezone.utc))
    for row in rows:
        item = dict(row)
        item["status"] = (
            "inactive" if not item["active"] else
            "expired" if item["expires_at"] and item["expires_at"] <= now else "active"
        )
        result.append(item)
    return result


def purge_old_analytics():
    cutoff = isoformat(datetime.now(timezone.utc) - timedelta(days=config.ANALYTICS_RETENTION_DAYS))
    with connect() as db:
        cursor = db.execute("DELETE FROM analytics WHERE created_at < ?", (cutoff,))
    return cursor.rowcount
