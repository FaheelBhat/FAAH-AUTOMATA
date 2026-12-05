"""
Focus Manager for Faah Automata
Detects the active macOS application and focused UI element without stealing focus,
checks for secure/password fields, and optionally restores or activates a target app.
"""

import sys
import time
import subprocess

CODE_EDITOR_KEYWORDS = (
    "cursor",
    "antigravity",
    "code",
    "visual studio code",
    "pycharm",
    "intellij",
    "xcode",
    "sublime",
    "zed",
    "neovim",
    "vim",
)

TERMINAL_KEYWORDS = (
    "terminal",
    "iterm",
    "warp",
    "alacritty",
    "kitty",
    "hyper",
)


def get_frontmost_app():
    """
    Return info about the currently active macOS application without stealing focus.
    Returns dict: {name, bundle_id, pid, ns_app} or None.
    """
    if sys.platform != "darwin":
        return None

    try:
        from AppKit import NSWorkspace
        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app is None:
            return None
        return {
            "name": app.localizedName() or "",
            "bundle_id": app.bundleIdentifier() or "",
            "pid": int(app.processIdentifier()),
            "ns_app": app,
        }
    except Exception:
        return None


def classify_app(app_info):
    """Classify the active app as 'ide', 'terminal', 'browser', or 'general'."""
    if not app_info:
        return "general"
    name = (app_info.get("name") or "").lower()
    bundle = (app_info.get("bundle_id") or "").lower()
    combined = f"{name} {bundle}"

    if any(k in combined for k in TERMINAL_KEYWORDS):
        return "terminal"
    if any(k in combined for k in CODE_EDITOR_KEYWORDS):
        return "ide"
    if any(b in combined for b in ("chrome", "safari", "firefox", "arc", "brave", "edge")):
        return "browser"
    return "general"


CHAT_APP_KEYWORDS = (
    "slack",
    "discord",
    "whatsapp",
    "messages",
    "telegram",
    "chatgpt",
    "claude",
)

CHAT_ELEMENT_KEYWORDS = (
    "ask anything",
    "agent",
    "chat",
    "prompt",
    "message",
    "composer",
    "reply",
    "mention",
)


def get_focused_element_info():
    """
    Inspect the currently focused UI element via macOS Accessibility API.
    Returns dict: {role, subrole, description, placeholder, title, is_secure, is_editable}.
    """
    info = {
        "role": None,
        "subrole": None,
        "description": "",
        "placeholder": "",
        "title": "",
        "is_secure": False,
        "is_editable": True,  # Default optimistic unless proven secure/non-editable
    }
    if sys.platform != "darwin":
        return info

    try:
        import ApplicationServices as AS
        system_wide = AS.AXUIElementCreateSystemWide()
        err, focused = AS.AXUIElementCopyAttributeValue(
            system_wide, AS.kAXFocusedUIElementAttribute, None
        )
        if err != 0 or focused is None:
            return info

        for key, attr in (
            ("role", AS.kAXRoleAttribute),
            ("subrole", AS.kAXSubroleAttribute),
            ("description", AS.kAXDescriptionAttribute),
            ("title", AS.kAXTitleAttribute),
        ):
            err_a, val = AS.AXUIElementCopyAttributeValue(focused, attr, None)
            if err_a == 0 and val is not None:
                info[key] = str(val)

        if hasattr(AS, "kAXPlaceholderValueAttribute"):
            err_p, ph = AS.AXUIElementCopyAttributeValue(
                focused, AS.kAXPlaceholderValueAttribute, None
            )
            if err_p == 0 and ph is not None:
                info["placeholder"] = str(ph)

        # Never type into password / secure text fields
        if info["role"] == "AXSecureTextField" or info["subrole"] == "AXSecureTextField":
            info["is_secure"] = True
            info["is_editable"] = False
            return info

        # Check if AXValue is settable
        err_set, settable = AS.AXUIElementIsAttributeSettable(
            focused, AS.kAXValueAttribute, None
        )
        if err_set == 0 and settable is not None:
            info["is_editable"] = bool(settable)
    except Exception:
        pass

    return info


def detect_target_context(app_info, elem_info, explicit_target=None):
    """
    Determine whether the target is:
      - 'chat' (Antigravity Agent Chat, Slack, Discord, etc.) -> Shift+Enter for newlines
      - 'code_editor' (Antigravity/Cursor/VS Code editor) -> Enter for new code line
      - 'terminal' (Terminal / iTerm2)
      - 'text' (Notes, TextEdit, browsers)
    """
    if explicit_target:
        t = str(explicit_target).strip().lower()
        if any(k in t for k in ("agent chat", "chat", "composer")):
            return "chat"
        if any(k in t for k in CODE_EDITOR_KEYWORDS):
            return "code_editor"
        if any(k in t for k in TERMINAL_KEYWORDS):
            return "terminal"

    app_kind = classify_app(app_info)
    if app_kind == "terminal":
        return "terminal"

    app_name = ((app_info or {}).get("name") or "").lower()
    if any(k in app_name for k in CHAT_APP_KEYWORDS):
        return "chat"

    elem_text = " ".join([
        (elem_info or {}).get("description") or "",
        (elem_info or {}).get("placeholder") or "",
        (elem_info or {}).get("title") or "",
    ]).lower()
    if any(k in elem_text for k in CHAT_ELEMENT_KEYWORDS):
        return "chat"

    if app_kind == "ide":
        return "code_editor"

    return "text"


def activate_app_if_requested(target_app=None):
    """
    Only switch focus if a specific target application is explicitly requested.
    If target_app is None, '', 'current', 'active', 'none', 'auto', or 'agent chat',
    preserve current focus!
    """
    if not target_app or str(target_app).strip().lower() in (
        "current", "active", "none", "auto", "agent chat", "chat", "composer"
    ):
        return True

    if sys.platform == "darwin":
        try:
            applescript = f'''
            tell application "System Events"
                set appRunning to (exists (processes where name is "{target_app}"))
            end tell
            if appRunning then
                tell application "{target_app}" to activate
                return "activated"
            else
                try
                    tell application "{target_app}" to activate
                    return "activated"
                on error
                    return "not_found"
                end try
            end if
            '''
            subprocess.run(["osascript", "-e", applescript], capture_output=True, text=True, check=False)
            time.sleep(0.35)
            return True
        except Exception:
            return False

    return True


def restore_app_focus(app_info):
    """Restore focus to a previously captured NSRunningApplication if needed."""
    if sys.platform != "darwin" or not app_info:
        return False
    try:
        ns_app = app_info.get("ns_app")
        if ns_app is not None:
            # NSApplicationActivateIgnoringOtherApps = 1 << 1
            ns_app.activateWithOptions_(2)
            time.sleep(0.1)
            return True
    except Exception:
        pass
    return False


class LastActiveTargetTracker:
    """Tracks the last non-Faah macOS application so local UI clicks don't steal target focus."""

    def __init__(self):
        self._last_app = None

    def capture_if_not_self(self, own_process_names=("python", "python3", "faah automata", "tk")):
        app = get_frontmost_app()
        if app is None:
            return None
        name = (app.get("name") or "").lower()
        if not any(own in name for own in own_process_names):
            self._last_app = app
        return self._last_app

    def get_last_target(self):
        return self._last_app


target_tracker = LastActiveTargetTracker()
