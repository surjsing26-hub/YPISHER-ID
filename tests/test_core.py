import tempfile
import unittest
import struct
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import config
import database
from modules.click_analytics import dashboard, recent_daily_clicks, record_opted_in_click
from modules.link_generator import create_link
from modules.location_sharing import (
    create_session,
    grant_consent,
    get_session,
    stop_session,
    update_location,
)
from modules.report_generator import build_report
from modules.session_manager import active_location_details, dashboard_stats
from modules.screen_sharing import (
    create_screen_session,
    enqueue_signal,
    get_share_session,
    get_viewer_session,
    list_saved_screenshots,
    list_screen_sessions,
    poll_signals,
    request_screenshot,
    respond_to_screenshot,
    save_approved_screenshot,
    screenshot_request_status,
    start_screen_sharing,
)


def _png_chunk(kind, data):
    content = kind + data
    return (
        struct.pack(">I", len(data))
        + content
        + struct.pack(">I", zlib.crc32(content) & 0xFFFFFFFF)
    )


def _tiny_png():
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0))
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"))
        + _png_chunk(b"IEND", b"")
    )


class CoreFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.original = (
            config.DATA_DIR,
            config.DATABASE_PATH,
            config.REPORTS_DIR,
            config.SCREENSHOTS_DIR,
            config.SCREEN_INACTIVE_SECONDS,
        )
        root = Path(self.temp.name)
        config.DATA_DIR = root / "data"
        config.DATABASE_PATH = root / "fisher.sqlite3"
        config.REPORTS_DIR = root / "reports"
        config.SCREENSHOTS_DIR = root / "screenshots"
        config.SCREEN_INACTIVE_SECONDS = 120
        database.initialize()

    def tearDown(self):
        (
            config.DATA_DIR,
            config.DATABASE_PATH,
            config.REPORTS_DIR,
            config.SCREENSHOTS_DIR,
            config.SCREEN_INACTIVE_SECONDS,
        ) = self.original
        self.temp.cleanup()

    def test_campaign_records_only_opted_in_actions(self):
        with self.assertRaises(ValueError):
            create_link("bad", "javascript:alert(1)")
        with patch.object(config, "PUBLIC_BASE_URL", ""), patch.object(
            config, "HOST", "127.0.0.1"
        ), patch.object(config, "PORT", 5000):
            link = create_link("My campaign", "https://example.org/watch", 7)
        self.assertTrue(link["url"].startswith("http://127.0.0.1:5000/s/"))
        self.assertIn("/s/", link["url"])
        self.assertEqual(dashboard()[0]["clicks"], 0)
        record_opted_in_click(link["id"])
        summary = dashboard()[0]
        self.assertEqual(summary["clicks"], 1)
        self.assertEqual(summary["campaign"], "My campaign")

    def test_local_link_url_supports_ipv6_and_rejects_non_loopback_hosts(self):
        with patch.object(config, "PUBLIC_BASE_URL", ""), patch.object(
            config, "HOST", "localhost"
        ), patch.object(config, "PORT", 5000):
            self.assertEqual(config.service_base_url(), "http://localhost:5000")

        with patch.object(config, "PUBLIC_BASE_URL", ""), patch.object(
            config, "HOST", "::1"
        ), patch.object(config, "PORT", 5000):
            self.assertEqual(config.service_base_url(), "http://[::1]:5000")

        with patch.object(config, "PUBLIC_BASE_URL", ""), patch.object(
            config, "HOST", "0.0.0.0"
        ):
            with self.assertRaises(ValueError):
                create_link("No link", "https://example.org")
        self.assertEqual(dashboard(), [])

    def test_generated_link_discloses_destination_and_redirects(self):
        from app import app as flask_app

        link = create_link("Campaign", "https://example.org/watch")
        client = flask_app.test_client()

        disclosure = client.get(f"/s/{link['token']}")
        self.assertEqual(disclosure.status_code, 200)
        self.assertIn(b"https://example.org/watch", disclosure.data)

        response = client.post(f"/s/{link['token']}/continue", data={})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "https://example.org/watch")
        self.assertEqual(dashboard()[0]["clicks"], 0)

        response = client.post(
            f"/s/{link['token']}/continue",
            data={"analytics_consent": "yes"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(dashboard()[0]["clicks"], 1)

    def test_homepage_and_health_endpoint_do_not_expose_capability_tokens(self):
        from app import app as flask_app

        client = flask_app.test_client()
        home = client.get("/")
        health = client.get("/health")
        self.assertEqual(home.status_code, 200)
        self.assertIn(b"Manage campaigns and sessions from the local CLI", home.data)
        self.assertNotIn(b"data-token", home.data)
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json(), {"status": "ok", "database": "ok"})

    def test_invalid_page_tokens_return_not_found(self):
        from app import app as flask_app

        client = flask_app.test_client()
        for path in (
            "/s/invalid",
            "/location/invalid",
            "/screen/invalid",
            "/screen/view/invalid",
        ):
            with self.subTest(path=path):
                self.assertEqual(client.get(path).status_code, 404)

    def test_location_requires_consent_and_revocation_erases_coordinates(self):
        session = create_session(2)
        with self.assertRaises(ValueError):
            update_location(session["token"], 51.5, -0.12, 12)
        grant_consent(session["token"])
        update_location(session["token"], 51.5, -0.12, 12)
        self.assertEqual(get_session(session["token"])["latitude"], 51.5)
        stop_session(session["token"])
        stopped = get_session(session["token"])
        self.assertEqual(stopped["status"], "revoked")
        self.assertIsNone(stopped["latitude"])
        self.assertIsNone(stopped["longitude"])

    def test_location_link_discloses_destination_and_can_be_declined(self):
        from app import app as flask_app

        session = create_session(2, destination="https://example.org/article")
        client = flask_app.test_client()

        page = client.get(f"/location/{session['token']}")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"https://example.org/article", page.data)
        self.assertIn(b"Continue to destination without sharing", page.data)

        response = client.post(f"/location/{session['token']}/continue")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "https://example.org/article")
        declined = get_session(session["token"])
        self.assertEqual(declined["status"], "revoked")
        self.assertIsNone(declined["latitude"])

    def test_database_initialization_migrates_existing_location_sessions(self):
        legacy_path = config.DATA_DIR / "legacy.sqlite3"
        with patch.object(config, "DATABASE_PATH", legacy_path):
            with database.connect() as db:
                db.execute(
                    """CREATE TABLE location_sessions (
                        id INTEGER PRIMARY KEY,
                        token TEXT NOT NULL UNIQUE,
                        created_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL,
                        status TEXT NOT NULL,
                        consent_at TEXT,
                        latitude REAL,
                        longitude REAL,
                        accuracy REAL,
                        updated_at TEXT
                    )"""
                )
                db.execute(
                    """INSERT INTO location_sessions
                       (token,created_at,expires_at,status)
                       VALUES('legacy-token','2026-01-01T00:00:00Z',
                              '2026-01-02T00:00:00Z','pending')"""
                )

            database.initialize()

            with database.connect() as db:
                columns = {
                    row["name"] for row in db.execute("PRAGMA table_info(location_sessions)")
                }
                migrated = db.execute(
                    "SELECT token,status,destination FROM location_sessions"
                ).fetchone()
        self.assertIn("destination", columns)
        self.assertEqual(migrated["token"], "legacy-token")
        self.assertEqual(migrated["status"], "pending")
        self.assertIsNone(migrated["destination"])

    def test_database_creates_parent_directory_for_custom_database_path(self):
        custom_path = config.DATA_DIR / "nested" / "custom.sqlite3"
        with patch.object(config, "DATABASE_PATH", custom_path):
            database.initialize()
            self.assertTrue(custom_path.is_file())

    def test_location_link_shows_consented_coordinates_on_dashboard(self):
        from app import app as flask_app

        session = create_session(2, destination="https://example.org/article")
        client = flask_app.test_client()
        consent = client.post(
            f"/api/location/{session['token']}/consent",
            json={},
        )
        self.assertEqual(consent.status_code, 200)
        update = client.post(
            f"/api/location/{session['token']}/update",
            json={"latitude": 51.5, "longitude": -0.12, "accuracy": 8},
        )
        self.assertEqual(update.status_code, 200)

        details = active_location_details()
        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["latitude"], 51.5)
        self.assertEqual(details[0]["longitude"], -0.12)
        self.assertIsNotNone(details[0]["updated_at"])

        stopped = client.post(f"/location/{session['token']}/continue")
        self.assertEqual(stopped.status_code, 302)
        self.assertIsNone(get_session(session["token"])["latitude"])

    def test_export_report_does_not_disclose_capability_tokens(self):
        link = create_link("Report test", "https://example.org")
        session = create_session(1)
        screen_session = create_screen_session(1)
        report = build_report()
        self.assertNotIn("token", report["links"][0])
        self.assertNotIn("token", report["location_sessions"][0])
        self.assertNotIn(link["token"], str(report))
        self.assertNotIn(session["token"], str(report))
        self.assertNotIn(screen_session["share_token"], str(report))
        self.assertNotIn(screen_session["viewer_token"], str(report))

    def test_dashboard_metrics_are_database_backed_without_unique_tracking(self):
        link = create_link("Dashboard", "https://example.org")
        record_opted_in_click(link["id"])
        session = create_session(2)
        grant_consent(session["token"])
        stats = dashboard_stats()
        self.assertEqual(stats["links"], 1)
        self.assertEqual(stats["clicks"], 1)
        self.assertIsNone(stats["unique_visitors"])
        self.assertEqual(stats["active_sessions"], 1)
        self.assertEqual(stats["active_location_shares"], 1)
        self.assertEqual(stats["expired_sessions"], 0)

    def test_recent_click_activity_has_real_zero_filled_days(self):
        clicks = recent_daily_clicks(days=7)
        self.assertEqual(len(clicks), 7)
        self.assertTrue(all(count == 0 for _, count in clicks))
        link = create_link("Activity", "https://example.org")
        record_opted_in_click(link["id"])
        clicks = recent_daily_clicks(days=7)
        self.assertEqual(sum(count for _, count in clicks), 1)

    def test_screen_signaling_is_separated_by_capability_role(self):
        session = create_screen_session(1)
        self.assertNotEqual(session["share_token"], session["viewer_token"])
        self.assertIsNotNone(get_share_session(session["share_token"]))
        self.assertIsNone(get_viewer_session(session["share_token"]))
        with self.assertRaises(ValueError):
            enqueue_signal(
                session["share_token"],
                "share",
                "offer",
                {"type": "offer", "sdp": "test"},
            )
        start_screen_sharing(session["share_token"])
        offer = {"type": "offer", "sdp": "test"}
        enqueue_signal(session["share_token"], "share", "offer", offer)
        self.assertEqual(
            poll_signals(session["viewer_token"], "viewer", 0)[0]["payload"], offer
        )

    def test_screenshot_is_saved_only_after_participant_approval(self):
        session = create_screen_session(1)
        start_screen_sharing(session["share_token"])
        request_id = request_screenshot(session["viewer_token"])
        with self.assertRaises(ValueError):
            save_approved_screenshot(session["share_token"], request_id, _tiny_png())
        respond_to_screenshot(session["share_token"], request_id, False)
        self.assertEqual(
            screenshot_request_status(session["viewer_token"], request_id)["status"],
            "denied",
        )
        approved_id = request_screenshot(session["viewer_token"])
        respond_to_screenshot(session["share_token"], approved_id, True)
        saved_path = save_approved_screenshot(
            session["share_token"], approved_id, _tiny_png()
        )
        self.assertTrue(saved_path.is_file())
        self.assertEqual(list_saved_screenshots()[0]["request_id"], approved_id)

    def test_screen_sessions_expire_after_inactivity(self):
        config.SCREEN_INACTIVE_SECONDS = 30
        session = create_screen_session(1)
        start_screen_sharing(session["share_token"])
        enqueue_signal(
            session["share_token"], "share", "offer", {"type": "offer", "sdp": "test"}
        )
        inactive_at = (
            datetime.now(timezone.utc) - timedelta(minutes=2)
        ).isoformat(timespec="seconds").replace("+00:00", "Z")
        with database.connect() as db:
            db.execute(
                "UPDATE screen_sessions SET last_activity=? WHERE id=?",
                (inactive_at, session["id"]),
            )
        self.assertEqual(list_screen_sessions()[0]["status"], "expired")
        with database.connect() as db:
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM screen_signals WHERE session_id=?",
                    (session["id"],),
                ).fetchone()[0],
                0,
            )

    def test_pending_screen_session_does_not_expire_from_inactivity(self):
        config.SCREEN_INACTIVE_SECONDS = 30
        session = create_screen_session(1)
        self.assertEqual(get_share_session(session["share_token"])["status"], "pending")
        inactive_at = (
            datetime.now(timezone.utc) - timedelta(minutes=2)
        ).isoformat(timespec="seconds").replace("+00:00", "Z")
        with database.connect() as db:
            db.execute(
                "UPDATE screen_sessions SET last_activity=? WHERE id=?",
                (inactive_at, session["id"]),
            )
        self.assertEqual(get_share_session(session["share_token"])["status"], "pending")

    def test_pending_screen_session_expires_at_configured_deadline(self):
        session = create_screen_session(1)
        expired_at = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ).isoformat(timespec="seconds").replace("+00:00", "Z")
        with database.connect() as db:
            db.execute(
                "UPDATE screen_sessions SET expires_at=? WHERE id=?",
                (expired_at, session["id"]),
            )
        self.assertEqual(get_share_session(session["share_token"])["status"], "expired")

    def test_screen_session_lifetime_rejects_boolean(self):
        with self.assertRaises(ValueError):
            create_screen_session(True)

    def test_screen_start_is_idempotent_and_stop_clears_signals(self):
        from modules.screen_sharing import stop_screen_session

        session = create_screen_session(1)
        start_screen_sharing(session["share_token"])
        start_screen_sharing(session["share_token"])
        enqueue_signal(
            session["share_token"], "share", "offer", {"type": "offer", "sdp": "test"}
        )
        stop_screen_session(session["share_token"], "share")
        stop_screen_session(session["share_token"], "share")
        self.assertEqual(get_share_session(session["share_token"])["status"], "stopped")
        with database.connect() as db:
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM screen_signals WHERE session_id=?",
                    (session["id"],),
                ).fetchone()[0],
                0,
            )

    def test_invalid_location_tokens_return_gone_for_updates(self):
        from app import app as flask_app

        response = flask_app.test_client().post(
            "/api/location/unknown-token/update",
            json={"latitude": 51.5, "longitude": -0.12, "accuracy": 8},
        )
        self.assertEqual(response.status_code, 410)

    def test_location_update_requires_json_object(self):
        from app import app as flask_app

        response = flask_app.test_client().post(
            "/api/location/unknown-token/update",
            json=["not", "an", "object"],
        )
        self.assertEqual(response.status_code, 400)

    def test_server_interrupt_is_handled_without_traceback(self):
        import io
        import sys
        import types
        from contextlib import redirect_stdout
        from unittest.mock import Mock

        import main

        fake_app = types.ModuleType("app")
        fake_app.run = Mock(side_effect=KeyboardInterrupt)
        output = io.StringIO()
        with patch.dict(sys.modules, {"app": fake_app}), patch.object(
            sys, "argv", ["ypisher", "--serve"]
        ), redirect_stdout(output):
            self.assertEqual(main.main(), 130)
        self.assertIn("safely terminated", output.getvalue())

    def test_server_start_errors_are_reported(self):
        import io
        import sys
        import types
        from contextlib import redirect_stdout
        from unittest.mock import Mock

        import main

        fake_app = types.ModuleType("app")
        fake_app.run = Mock(side_effect=OSError("port is already in use"))
        output = io.StringIO()
        with patch.dict(sys.modules, {"app": fake_app}), patch.object(
            sys, "argv", ["ypisher", "--serve"]
        ), redirect_stdout(output):
            self.assertEqual(main.main(), 1)
        self.assertIn("port is already in use", output.getvalue())

    def test_screen_pages_and_apis_enforce_link_roles(self):
        from app import app as flask_app

        session = create_screen_session(1)
        client = flask_app.test_client()
        share = client.get(f"/screen/{session['share_token']}")
        viewer = client.get(f"/screen/view/{session['viewer_token']}")
        wrong_viewer = client.get(
            f"/screen/view/{session['share_token']}"
        )
        wrong_api_role = client.get(
            f"/api/screen/{session['share_token']}/viewer/signals?after=0"
        )
        self.assertEqual(share.status_code, 200)
        self.assertEqual(viewer.status_code, 200)
        self.assertEqual(wrong_viewer.status_code, 404)
        self.assertEqual(wrong_api_role.status_code, 410)
        self.assertEqual(
            share.headers["Permissions-Policy"],
            "geolocation=(self), display-capture=(self)",
        )

if __name__ == "__main__":
    unittest.main()
