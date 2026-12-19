from database import connect


def event_summary():
    with connect() as db:
        rows = db.execute(
            """SELECT event,COUNT(*) AS total,MIN(created_at) AS first_at,
                      MAX(created_at) AS last_at
               FROM location_events GROUP BY event ORDER BY event"""
        ).fetchall()
    return [dict(row) for row in rows]
