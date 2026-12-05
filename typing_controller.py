"""
Typing Controller for Faah Automata
Orchestrates Mode A (Universal Paste), Mode B (Simulated Typing), and
Mode C (Application-Aware Input) with permission checks, focus preservation,
secure-field protection, and instant interruption.
"""

import time
import random
import threading

import permission_manager
import focus_manager
import system_input


class TypingController:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.is_typing = False
        self.total_chars = 0
        self.chars_typed = 0
        self.current_wpm = 65
        self.current_preview = ""
        self.start_time = 0.0
        self.target_app = "current"
        self.last_error = None

    def get_status(self):
        elapsed = time.time() - self.start_time if self.is_typing else 0
        percent = int((self.chars_typed / self.total_chars * 100)) if self.total_chars > 0 else 0
        return {
            "is_typing": self.is_typing,
            "total_chars": self.total_chars,
            "chars_typed": self.chars_typed,
            "percent": percent,
            "wpm": self.current_wpm,
            "target_app": self.target_app,
            "elapsed_seconds": round(elapsed, 1),
            "preview": self.current_preview,
            "last_error": self.last_error,
        }

    def request_stop(self):
        if self.is_typing:
            self.stop_event.set()
            return True
        return False

    def _resolve_mode(self, mode, text, app_info, content_mode="auto", target_context=None):
        """
        Resolve input mode:
          - 'paste' / 'universal_paste' -> Quick Paste (Cmd+V bulk clipboard insertion)
          - 'agent_chat' -> One complete Cmd+V insertion without pressing Enter
          - 'code_editor' -> Dedicated character-by-character Code Typing Engine (NO clipboard)
          - 'instant' -> Fastest character-by-character simulated typing
          - 'cadence' / 'simulated' -> Character-by-character simulated typing at WPM
        """
        normalized_mode = (mode or "auto").strip().lower()
        normalized_content = (content_mode or "auto").strip().lower()

        if normalized_mode in ("paste", "universal_paste"):
            return "paste"
        if normalized_content == "agent_chat" or (normalized_content == "auto" and target_context == "chat"):
            return "agent_chat_paste"
        if normalized_content == "code_editor" or (normalized_content == "auto" and target_context == "code_editor"):
            return "code_instant" if normalized_mode == "instant" else "code_typing"
        if normalized_mode == "instant":
            return "instant"
        if normalized_mode in ("cadence", "simulated", "type"):
            return "simulated"

        # Mode C: Application-Aware Input fallback
        app_kind = focus_manager.classify_app(app_info)
        if app_kind == "ide":
            return "code_typing"
        if app_kind == "terminal" or "\n" in text or len(text) > 150:
            return "paste"

        return "simulated"

    def _execute_code_typing(self, normalized_text, wpm, is_instant=False):
        """
        Character-by-character Code Typing Engine for IDEs.
        Preserves newlines, blank lines, spaces, tabs, and Python/JS indentation
        while avoiding IDE auto-indent doubling and autocomplete Return swallowing.
        Never uses clipboard paste.
        """
        try:
            wpm_val = max(15, min(250, int(wpm)))
        except (ValueError, TypeError):
            wpm_val = 65

        base_delay = 12.0 / wpm_val
        lines = normalized_text.split("\n")
        uses_tabs = any(ln.startswith("\t") for ln in lines)
        indent_unit = "\t" if uses_tabs else "    "
        ide_auto_indent = ""
        typed_count = 0

        for line_idx, line in enumerate(lines):
            if self.stop_event.is_set():
                break

            leading_len = len(line) - len(line.lstrip(" \t"))
            leading_ws = line[:leading_len]
            body = line[leading_len:]

            if line_idx > 0 and line != "":
                if leading_ws.startswith(ide_auto_indent):
                    ws_to_type = leading_ws[len(ide_auto_indent):]
                elif len(ide_auto_indent) > len(leading_ws):
                    diff = len(ide_auto_indent) - len(leading_ws)
                    steps = diff if uses_tabs else max(1, diff // 4)
                    for _ in range(steps):
                        if self.stop_event.is_set():
                            break
                        system_input.press_shift_tab()
                        time.sleep(0.015)
                    ws_to_type = ""
                else:
                    ws_to_type = leading_ws

                for ch in ws_to_type:
                    if self.stop_event.is_set():
                        break
                    if ch == "\t":
                        system_input.press_tab()
                    else:
                        system_input.type_unicode_string(ch)
                    time.sleep(0.002 if is_instant else base_delay * 0.5)

            typed_count += len(leading_ws)
            self.chars_typed = typed_count

            for ch in body:
                if self.stop_event.is_set():
                    break
                if ch == "\t":
                    system_input.press_tab()
                    delay = 0.004 if is_instant else base_delay * random.uniform(1.0, 1.5)
                else:
                    system_input.type_unicode_string(ch)
                    if is_instant:
                        delay = 0.002
                    else:
                        delay = base_delay * random.uniform(0.75, 1.25)
                typed_count += 1
                self.chars_typed = typed_count
                time.sleep(delay)

            if line_idx < len(lines) - 1 and not self.stop_event.is_set():
                # Dismiss IDE autocomplete suggest popup so Return creates a genuine newline
                system_input.press_escape()
                time.sleep(0.030)
                system_input.press_return()
                time.sleep(0.045)
                typed_count += 1
                self.chars_typed = typed_count

                if line.strip() != "":
                    if line.rstrip().endswith((":", "{", "(", "[")):
                        ide_auto_indent = leading_ws + indent_unit
                    else:
                        ide_auto_indent = leading_ws

                time.sleep(0.01 if is_instant else base_delay * random.uniform(2.0, 3.5))

        return True

    def execute_typing_job(
        self,
        text,
        wpm=65,
        mode="auto",
        target_app="current",
        restore_clipboard=True,
        auto_send=False,
        content_mode="auto",
    ):
        """
        Execute a typing job safely into the focused application (or requested target_app).
        """
        if not text:
            return False

        # Prevent duplicate concurrent typing jobs
        if not self.lock.acquire(blocking=False):
            self.last_error = "Typing already in progress."
            return False

        try:
            self.stop_event.clear()
            self.is_typing = True
            self.last_error = None
            self.total_chars = len(text)
            self.chars_typed = 0
            self.current_wpm = wpm
            self.current_preview = f"{len(text)} chars"
            self.start_time = time.time()
            self.target_app = target_app or "current"

            # 1. Check macOS Accessibility permission
            if not permission_manager.check_accessibility_permission(prompt=False):
                self.last_error = (
                    "macOS Accessibility permission is required to type into other applications. "
                    "Enable it in System Settings -> Privacy & Security -> Accessibility."
                )
                return False

            # 2. Preserve current focus unless a specific target_app was explicitly requested
            focus_manager.activate_app_if_requested(target_app)

            app_info = focus_manager.get_frontmost_app()
            if app_info and (not target_app or target_app.lower() in ("current", "active", "none", "auto")):
                self.target_app = app_info.get("name") or "Active App"

            # 3. Safety: Never type into password / secure text fields
            elem_info = focus_manager.get_focused_element_info()
            if elem_info.get("is_secure"):
                self.last_error = "Blocked: cannot type into a password or secure text field."
                return False

            # 4. Detect target context ('chat', 'code_editor', 'terminal', 'text')
            target_context = focus_manager.detect_target_context(
                app_info, elem_info, explicit_target=target_app
            )

            # 5. Normalize line endings
            normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")

            # 6. Select input mode
            resolved_mode = self._resolve_mode(
                mode, normalized_text, app_info,
                content_mode=content_mode, target_context=target_context
            )

            if resolved_mode in ("paste", "agent_chat_paste"):
                ok = system_input.paste_text(
                    normalized_text,
                    restore_clipboard=restore_clipboard,
                    stop_event=self.stop_event,
                )
                if ok:
                    self.chars_typed = len(normalized_text)
                    if (
                        auto_send
                        and target_context == "chat"
                        and not self.stop_event.is_set()
                    ):
                        system_input.press_return()
                else:
                    self.last_error = "Clipboard paste failed."
                return ok

            if resolved_mode in ("code_typing", "code_instant"):
                return self._execute_code_typing(
                    normalized_text, wpm, is_instant=(resolved_mode == "code_instant")
                )

            # Mode B / Instant: Sequential Character-by-Character Typing
            is_instant = (resolved_mode == "instant")

            try:
                wpm_val = max(15, min(250, int(wpm)))
            except (ValueError, TypeError):
                wpm_val = 65

            base_delay = 12.0 / wpm_val

            for i, char in enumerate(normalized_text):
                if self.stop_event.is_set():
                    break

                if char == "\n":
                    if target_context == "chat":
                        # Shift+Return inserts a newline in chat composers without submitting
                        system_input.press_shift_return()
                    else:
                        system_input.press_return()
                    time.sleep(0.035)
                    delay = 0.01 if is_instant else base_delay * random.uniform(2.5, 4.5)
                elif char == "\t":
                    system_input.press_tab()
                    delay = 0.004 if is_instant else base_delay * random.uniform(1.0, 2.0)
                else:
                    system_input.type_unicode_string(char)
                    if is_instant:
                        delay = 0.002
                    else:
                        jitter = random.uniform(0.75, 1.25)
                        delay = base_delay * jitter
                        if char in (".", "!", "?"):
                            delay += base_delay * random.uniform(2.5, 4.0)
                        elif char in (",", ";", ":"):
                            delay += base_delay * random.uniform(1.2, 2.2)
                        elif char == " ":
                            delay += base_delay * random.uniform(0.4, 1.0)

                self.chars_typed = i + 1
                time.sleep(delay)

            if auto_send and target_context == "chat" and not self.stop_event.is_set():
                system_input.press_return()

            return True
        except Exception as e:
            self.last_error = str(e)
            return False
        finally:
            self.is_typing = False
            self.stop_event.clear()
            self.lock.release()
