import sqlite3
from contextlib import contextmanager

import config


@contextmanager
def connect():
    config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(config.DATABASE_PATH), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize():
    with connect() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY,
                token TEXT NOT NULL UNIQUE,
                campaign TEXT NOT NULL,
                destination TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT,
                active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS analytics (
                id INTEGER PRIMARY KEY,
                link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE,
                event TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS analytics_link_date
                ON analytics(link_id, created_at);
            CREATE TABLE IF NOT EXISTS location_sessions (
                id INTEGER PRIMARY KEY,
                token TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL,
                consent_at TEXT,
                latitude REAL,
                longitude REAL,
                accuracy REAL,
                updated_at TEXT,
                destination TEXT
            );
            CREATE TABLE IF NOT EXISTS location_events (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL REFERENCES location_sessions(id) ON DELETE CASCADE,
                event TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS location_events_session
                ON location_events(session_id, created_at);
            CREATE TABLE IF NOT EXISTS screen_sessions (
                id INTEGER PRIMARY KEY,
                share_token TEXT NOT NULL UNIQUE,
                viewer_token TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                last_activity TEXT NOT NULL,
                status TEXT NOT NULL,
                sharing_started_at TEXT,
                stopped_at TEXT
            );
            CREATE TABLE IF NOT EXISTS screen_signals (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL REFERENCES screen_sessions(id) ON DELETE CASCADE,
                recipient TEXT NOT NULL,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS screen_signals_recipient
                ON screen_signals(session_id, recipient, id);
            CREATE TABLE IF NOT EXISTS screenshot_requests (
                id INTEGER PRIMARY KEY,
                session_id INTEGER NOT NULL REFERENCES screen_sessions(id) ON DELETE CASCADE,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                image_path TEXT
            );
            CREATE INDEX IF NOT EXISTS screenshot_requests_session
                ON screenshot_requests(session_id, id);
            """
        )
        location_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(location_sessions)")
        }
        if "destination" not in location_columns:
            db.execute("ALTER TABLE location_sessions ADD COLUMN destination TEXT")

