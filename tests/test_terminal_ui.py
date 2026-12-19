import io
import time
import builtins
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

import main
from modules import terminal_ui


class TerminalUiTests(unittest.TestCase):
    def _render_dashboard(self, daily_clicks=(), live_locations=()):
        output = io.StringIO()
        stats = {
            "links": 12,
            "clicks": 8,
            "unique_visitors": None,
            "active_sessions": 2,
            "expired_sessions": 0,
            "active_location_shares": 1,
        }
        with patch.object(terminal_ui, "HAS_RICH", False), patch.object(
            terminal_ui, "HAS_COLORAMA", False
        ), redirect_stdout(output):
            terminal_ui.dashboard(stats, daily_clicks, live_locations)
        return output.getvalue()

    def test_banner_shows_the_terminal_wordmark(self):
        output = io.StringIO()
        with patch.object(terminal_ui, "HAS_RICH", False), patch.object(
            terminal_ui, "HAS_COLORAMA", False
        ), redirect_stdout(output):
            terminal_ui.banner()
        self.assertIn("YPISHER", output.getvalue())
        self.assertIn("YPISHER-ID", output.getvalue())
        self.assertIn(terminal_ui.PROJECT_VERSION, output.getvalue())

    def test_dashboard_shows_options_and_basic_metrics(self):
        output = self._render_dashboard()
        for code, label in terminal_ui.MENU_ITEMS:
            self.assertIn(code, output)
            self.assertIn(label, output)
        self.assertIn("FUNCTION", output)
        self.assertIn("CONSENT", output)
        self.assertIn("Unique visitors | Not collected", output)
        self.assertIn("YPISHER-ID >", output)

    def test_dashboard_includes_descriptions_and_current_data_heading(self):
        output = self._render_dashboard()
        self.assertIn("CURRENT DATABASE", output)
        self.assertIn("Inspect an IP address entered by the operator", output)
        self.assertIn("OFFLINE", output)

    def test_fallback_menu_uses_purple_for_offline_status(self):
        output = io.StringIO()
        stats = {
            "links": 0,
            "clicks": 0,
            "unique_visitors": None,
            "active_sessions": 0,
            "expired_sessions": 0,
            "active_location_shares": 0,
        }
        with patch.object(terminal_ui, "HAS_RICH", False), patch.object(
            terminal_ui, "HAS_COLORAMA", True
        ), patch.object(
            terminal_ui,
            "Fore",
            SimpleNamespace(
                LIGHTGREEN_EX="<green>",
                LIGHTCYAN_EX="<cyan>",
                LIGHTYELLOW_EX="<yellow>",
                LIGHTRED_EX="<red>",
                WHITE="<white>",
                MAGENTA="<purple>",
            ),
        ), patch.object(
            terminal_ui, "Style", SimpleNamespace(RESET_ALL="<reset>")
        ), redirect_stdout(output):
            terminal_ui.dashboard(stats)
        self.assertIn("<purple>OFFLINE<reset>", output.getvalue())

    def test_dashboard_shows_opt_in_activity(self):
        output = self._render_dashboard(daily_clicks=[("2026-12-18", 3)])
        self.assertIn("7-DAY CONSENTED ACTIVITY", output)
        self.assertIn("Consented continue actions", output)
        self.assertIn("2026-12-18 | 3", output)

    def test_dashboard_shows_supplied_live_location_details(self):
        output = self._render_dashboard(
            live_locations=[
                {
                    "id": 7,
                    "latitude": 51.5,
                    "longitude": -0.12,
                    "accuracy": 8,
                    "updated_at": "2026-12-18T12:00:00Z",
                }
            ]
        )
        self.assertIn("ACTIVE CONSENTED LOCATION UPDATES", output)
        self.assertIn("51.500000", output)
        self.assertIn("-0.120000", output)
        self.assertIn("2026-12-18T12:00:00Z", output)

    def test_operation_reports_real_completion_duration(self):
        output = io.StringIO()
        with patch.object(terminal_ui, "HAS_RICH", False), redirect_stdout(output):
            with terminal_ui.operation("database check"):
                time.sleep(0.01)
        rendered = output.getvalue()
        self.assertIn("[RUNNING] database check", rendered)
        self.assertIn("[SUCCESS] Complete: database check", rendered)
        self.assertRegex(rendered, r"\|\s+\d+\.\d{2}s")

    def test_operation_reports_failure_then_reraises(self):
        output = io.StringIO()
        with patch.object(terminal_ui, "HAS_RICH", False), redirect_stdout(output):
            with self.assertRaisesRegex(ValueError, "invalid input"):
                with terminal_ui.operation("validate input"):
                    raise ValueError("invalid input")
        self.assertIn("[ERROR] Failed: validate input", output.getvalue())

    def test_prompts_pause_module_execution_timer(self):
        output = io.StringIO()
        with patch.object(terminal_ui, "HAS_RICH", False), redirect_stdout(output):
            with terminal_ui.operation("interactive module"):
                with patch.object(
                    builtins, "input", side_effect=lambda _: time.sleep(0.02) or "answer"
                ):
                    self.assertEqual(terminal_ui.prompt("Input: "), "answer")
                state = terminal_ui._ACTIVE_OPERATIONS[-1]
                self.assertLess(state["elapsed"], 0.01)

    def test_every_menu_option_dispatches_to_its_existing_handler(self):
        handlers = {
            "01": "create_campaign",
            "02": "show_click_analytics",
            "03": "show_ip_intelligence",
            "04": "create_location_session",
            "05": "show_device_intelligence",
            "06": "show_activity_analytics",
            "07": "manage_sessions",
            "08": "report_generator",
            "09": "show_settings",
            "10": "show_project_info",
            "11": "show_developer_info",
            "12": "show_help",
            "13": "screen_sharing_menu",
            "14": "show_version_info",
        }
        for choice, handler_name in handlers.items():
            action = Mock()
            with self.subTest(choice=choice), patch.object(
                main, handler_name, action
            ), patch.object(terminal_ui, "HAS_RICH", False), redirect_stdout(io.StringIO()):
                self.assertTrue(main.dispatch(choice))
            action.assert_called_once_with()

    def test_menu_exit_does_not_dispatch_a_module(self):
        self.assertFalse(main.dispatch("00"))
        with patch.object(terminal_ui, "HAS_RICH", False), redirect_stdout(io.StringIO()):
            self.assertTrue(main.dispatch("99"))


if __name__ == "__main__":
    unittest.main()
