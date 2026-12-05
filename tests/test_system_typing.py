"""
Automated Tests for Faah Automata System-Wide Typing
Clearly separates:
  1. Simulated Unit Tests (mocked macOS APIs)
  2. Real macOS Integration Tests (live OS checks; live keystroke injection
     is skipped unless Accessibility permission is granted).
"""

import sys
import time
import threading
import unittest
from unittest.mock import patch

import permission_manager
import focus_manager
import system_input
from typing_controller import TypingController


class TestSimulatedSystemTyping(unittest.TestCase):
    """Simulated unit tests (no live keystrokes sent to external apps)."""

    def test_mode_resolution_ide_and_multiline(self):
        ctrl = TypingController()
        ide_app = {"name": "Antigravity IDE", "bundle_id": "com.google.antigravity-ide"}
        term_app = {"name": "Terminal", "bundle_id": "com.apple.Terminal"}
        notes_app = {"name": "Notes", "bundle_id": "com.apple.Notes"}

        self.assertEqual(ctrl._resolve_mode("auto", "x = 1", ide_app), "code_typing")
        self.assertEqual(ctrl._resolve_mode("auto", "ls -la", term_app), "paste")
        self.assertEqual(ctrl._resolve_mode("auto", "line1\nline2", notes_app), "paste")
        self.assertEqual(ctrl._resolve_mode("auto", "hello", notes_app), "simulated")
        self.assertEqual(ctrl._resolve_mode("paste", "hi", notes_app), "paste")
        self.assertEqual(ctrl._resolve_mode("instant", "hi", notes_app), "instant")
        self.assertEqual(ctrl._resolve_mode("cadence", "def f():\n    pass", ide_app, content_mode="code_editor"), "code_typing")
        self.assertEqual(ctrl._resolve_mode("instant", "def f():\n    pass", ide_app, content_mode="code_editor"), "code_instant")
        self.assertEqual(ctrl._resolve_mode("cadence", "Hello, how are you today?", notes_app, content_mode="normal_text"), "simulated")

    def test_flask_type_route_preserves_newlines_in_payload(self):
        import app as faah_app
        captured = {}

        def fake_job(text, wpm=65, mode="auto", target_app="current", auto_send=False, content_mode="auto"):
            captured["text"] = text
            captured["repr"] = repr(text)
            captured["newlines"] = text.count("\n")

        with patch.object(faah_app, "execute_typing_job", side_effect=fake_job):
            client = faah_app.app.test_client()
            payload = "import asyncio\nimport hashlib\n\nfrom dataclasses import dataclass\n"
            res = client.post("/type", json={"text": payload, "mode": "cadence", "content_mode": "code_editor"})
            self.assertEqual(res.status_code, 200)
            time.sleep(0.05)
            self.assertEqual(captured["text"], payload)
            self.assertEqual(captured["newlines"], 4)

    @patch("permission_manager.check_accessibility_permission", return_value=True)
    @patch("focus_manager.get_frontmost_app", return_value={"name": "Antigravity IDE", "bundle_id": "com.google.antigravity-ide"})
    @patch("focus_manager.get_focused_element_info", return_value={"role": "AXTextArea", "is_secure": False, "is_editable": True})
    @patch("system_input.paste_text")
    @patch("system_input.press_escape")
    @patch("system_input.press_shift_tab")
    @patch("system_input.press_tab")
    @patch("system_input.press_return")
    @patch("system_input.type_unicode_string")
    def test_regression_long_python_imports_decorators_nested_blocks_and_dicts(
        self, mock_type, mock_ret, mock_tab, mock_shift_tab, mock_esc, mock_paste,
        _mock_elem, _mock_app, _mock_perm
    ):
        """Verify all 8 mandatory code structures type char-by-char with exact newlines & indentation."""
        payload = (
            "import asyncio\n"
            "import hashlib\n"
            "import json\n"
            "import logging\n"
            "\n"
            "from dataclasses import dataclass, field\n"
            "\n"
            "@dataclass\n"
            "class Pipeline:\n"
            '    """Multiline\n'
            '    docstring"""\n'
            "    config: dict = field(default_factory=lambda: {\n"
            "        'items': [1, 2, 3]\n"
            "    })\n"
            "\n"
            "    def process(self, flag: bool):\n"
            "        def inner(x):\n"
            "            if flag:\n"
            "                return x * 2\n"
            "            else:\n"
            "                return x\n"
            "        return inner(10)"
        )
        expected_newlines = payload.count("\n")
        self.assertGreater(expected_newlines, 15)
        self.assertIn("\\n", repr(payload))

        lines_buf = [""]

        def on_type(ch):
            lines_buf[-1] += ch

        def on_return():
            prev = lines_buf[-1]
            lead = prev[:len(prev) - len(prev.lstrip(" "))]
            if prev.rstrip().endswith((":", "{", "(", "[")):
                new_indent = lead + "    "
            else:
                new_indent = lead
            if prev.strip() == "":
                lines_buf[-1] = ""
            lines_buf.append(new_indent)

        def on_shift_tab():
            if lines_buf[-1].endswith("    "):
                lines_buf[-1] = lines_buf[-1][:-4]

        mock_type.side_effect = on_type
        mock_ret.side_effect = on_return
        mock_shift_tab.side_effect = on_shift_tab

        ctrl = TypingController()
        ok = ctrl.execute_typing_job(
            payload, wpm=250, mode="instant", content_mode="code_editor"
        )
        self.assertTrue(ok)
        mock_paste.assert_not_called()
        self.assertEqual(mock_ret.call_count, expected_newlines)
        self.assertEqual(mock_esc.call_count, expected_newlines)
        self.assertEqual("\n".join(lines_buf), payload)

    def test_ascii_keymap_covers_python_syntax_without_vk0_collision(self):
        for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_@:()[]{},.'\"=+-/*\\|<>?!#$%^&~` ":
            self.assertIn(ch, system_input._ASCII_KEYMAP)
            vk, _ = system_input._ASCII_KEYMAP[ch]
            if ch.lower() != "a":
                self.assertNotEqual(vk, 0, f"Char {ch!r} must not map to vk=0 (kVK_ANSI_A)")

    def test_detect_target_context_chat_vs_code_editor(self):
        ide_app = {"name": "Antigravity IDE", "bundle_id": "com.google.antigravity-ide"}
        chat_elem = {"role": "AXTextArea", "placeholder": "Ask anything, @ to mention", "description": "", "title": ""}
        code_elem = {"role": "AXTextArea", "placeholder": "", "description": "editor", "title": ""}

        self.assertEqual(focus_manager.detect_target_context(ide_app, chat_elem), "chat")
        self.assertEqual(focus_manager.detect_target_context(ide_app, code_elem), "code_editor")
        self.assertEqual(focus_manager.detect_target_context(ide_app, code_elem, explicit_target="agent chat"), "chat")

    @patch("permission_manager.check_accessibility_permission", return_value=True)
    @patch("focus_manager.get_frontmost_app", return_value={"name": "Antigravity IDE", "bundle_id": "com.google.antigravity-ide"})
    @patch("focus_manager.get_focused_element_info", return_value={
        "role": "AXTextArea", "placeholder": "Ask anything", "description": "", "title": "",
        "is_secure": False, "is_editable": True
    })
    @patch("system_input.paste_text", return_value=True)
    @patch("system_input.press_return")
    @patch("system_input.press_shift_return")
    @patch("system_input.type_unicode_string")
    def test_agent_chat_inserts_complete_prompt_in_one_paste_without_enter(
        self, mock_type, mock_shift_ret, mock_ret, mock_paste, _mock_elem, _mock_app, _mock_perm
    ):
        prompt = "Line 1: Explain this\nLine 2: List steps:\n1. First\n2. Second"
        ctrl = TypingController()
        ok = ctrl.execute_typing_job(
            prompt, wpm=65, mode="cadence", content_mode="agent_chat", auto_send=False
        )
        self.assertTrue(ok)
        mock_paste.assert_called_once()
        self.assertEqual(mock_paste.call_args[0][0], prompt)
        mock_ret.assert_not_called()
        mock_type.assert_not_called()
        self.assertEqual(ctrl.chars_typed, len(prompt))

    @patch("permission_manager.check_accessibility_permission", return_value=True)
    @patch("focus_manager.get_frontmost_app", return_value={"name": "Antigravity IDE", "bundle_id": "com.google.antigravity-ide"})
    @patch("focus_manager.get_focused_element_info", return_value={"role": "AXTextArea", "is_secure": False, "is_editable": True})
    @patch("system_input.paste_text", return_value=True)
    @patch("system_input.press_return")
    @patch("system_input.type_unicode_string")
    def test_quick_paste_uses_clipboard_without_keystrokes(
        self, mock_type, mock_ret, mock_paste, _mock_elem, _mock_app, _mock_perm
    ):
        code = "def hello():\n    return 'world'\n"
        ctrl = TypingController()
        ok = ctrl.execute_typing_job(
            code, mode="paste", content_mode="code_editor", auto_send=False
        )
        self.assertTrue(ok)
        mock_paste.assert_called_once()
        self.assertEqual(mock_paste.call_args[0][0], code)
        mock_ret.assert_not_called()
        mock_type.assert_not_called()
        self.assertEqual(ctrl.chars_typed, len(code))

    @patch("permission_manager.check_accessibility_permission", return_value=False)
    def test_blocks_when_accessibility_missing(self, _mock_perm):
        ctrl = TypingController()
        ok = ctrl.execute_typing_job("hello", mode="simulated")
        self.assertFalse(ok)
        self.assertIn("Accessibility permission", ctrl.last_error)

    @patch("permission_manager.check_accessibility_permission", return_value=True)
    @patch("focus_manager.get_frontmost_app", return_value={"name": "Safari", "bundle_id": "com.apple.Safari"})
    @patch("focus_manager.get_focused_element_info", return_value={"role": "AXSecureTextField", "is_secure": True, "is_editable": False})
    def test_blocks_secure_password_fields(self, _mock_elem, _mock_app, _mock_perm):
        ctrl = TypingController()
        ok = ctrl.execute_typing_job("secret123", mode="auto")
        self.assertFalse(ok)
        self.assertIn("password or secure text field", ctrl.last_error)

    @patch("permission_manager.check_accessibility_permission", return_value=True)
    @patch("focus_manager.get_frontmost_app", return_value={"name": "Notes", "bundle_id": "com.apple.Notes"})
    @patch("focus_manager.get_focused_element_info", return_value={"role": "AXTextArea", "is_secure": False, "is_editable": True})
    @patch("system_input.type_unicode_string")
    def test_emergency_stop_interrupts_simulated_typing(self, mock_type, _mock_elem, _mock_app, _mock_perm):
        ctrl = TypingController()
        def stop_soon(*_args, **_kwargs):
            if mock_type.call_count >= 2:
                ctrl.request_stop()

        mock_type.side_effect = stop_soon
        ok = ctrl.execute_typing_job("abcdefghij", wpm=120, mode="simulated", content_mode="normal_text")
        self.assertTrue(ok)
        self.assertLess(ctrl.chars_typed, 10)

    def test_emergency_stop_interrupts_paste(self):
        stop_ev = threading.Event()
        stop_ev.set()
        ok = system_input.paste_text("some text", stop_event=stop_ev)
        self.assertFalse(ok)

    @patch("focus_manager.get_frontmost_app")
    def test_last_active_target_tracker_ignores_self(self, mock_front):
        tracker = focus_manager.LastActiveTargetTracker()
        mock_front.return_value = {"name": "Cursor", "bundle_id": "com.todesktop.230313mzl4w4u92"}
        tracker.capture_if_not_self()
        self.assertEqual(tracker.get_last_target()["name"], "Cursor")

        mock_front.return_value = {"name": "Python", "bundle_id": "org.python.python"}
        tracker.capture_if_not_self()
        self.assertEqual(tracker.get_last_target()["name"], "Cursor")


@unittest.skipUnless(sys.platform == "darwin", "macOS-only integration tests")
class TestRealMacOSIntegration(unittest.TestCase):
    """Real macOS OS-level checks (non-destructive)."""

    def test_permission_status_structure(self):
        status = permission_manager.get_permission_status()
        self.assertIn("accessibility", status)
        self.assertIn("input_monitoring", status)
        self.assertIsInstance(status["accessibility"], bool)

    def test_frontmost_app_detection(self):
        app = focus_manager.get_frontmost_app()
        self.assertIsNotNone(app)
        self.assertTrue(len(app.get("name", "")) > 0)

    def test_live_keyboard_injection_requires_accessibility(self):
        if not permission_manager.check_accessibility_permission(prompt=False):
            self.skipTest("macOS Accessibility permission not granted in this environment.")
        self.assertFalse(system_input.type_unicode_string(""))


if __name__ == "__main__":
    unittest.main()
