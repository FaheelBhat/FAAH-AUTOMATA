"""
System-Wide macOS Keyboard & Clipboard Input Engine for Faah Automata
Uses Quartz CGEvent with native macOS virtual keycodes for ASCII characters,
CGEventKeyboardSetUnicodeString for non-ASCII Unicode/emojis, and NSPasteboard + Cmd+V
for explicit Quick Paste.
"""

import sys
import time
import threading

# macOS virtual key codes (US ANSI layout)
VK_RETURN = 0x24
VK_TAB = 0x30
VK_SPACE = 0x31
VK_ESCAPE = 0x35
VK_V = 0x09
VK_UNICODE_FALLBACK = 0xFF

# Map ASCII characters -> (virtual_keycode, needs_shift)
_ASCII_KEYMAP = {
    'a': (0x00, False), 's': (0x01, False), 'd': (0x02, False), 'f': (0x03, False),
    'h': (0x04, False), 'g': (0x05, False), 'z': (0x06, False), 'x': (0x07, False),
    'c': (0x08, False), 'v': (0x09, False), 'b': (0x0B, False), 'q': (0x0C, False),
    'w': (0x0D, False), 'e': (0x0E, False), 'r': (0x0F, False), 'y': (0x10, False),
    't': (0x11, False), '1': (0x12, False), '2': (0x13, False), '3': (0x14, False),
    '4': (0x15, False), '6': (0x16, False), '5': (0x17, False), '=': (0x18, False),
    '9': (0x19, False), '7': (0x1A, False), '-': (0x1B, False), '8': (0x1C, False),
    '0': (0x1D, False), ']': (0x1E, False), 'o': (0x1F, False), 'u': (0x20, False),
    '[': (0x21, False), 'i': (0x22, False), 'p': (0x23, False), 'l': (0x25, False),
    'j': (0x26, False), "'": (0x27, False), 'k': (0x28, False), ';': (0x29, False),
    '\\': (0x2A, False), ',': (0x2B, False), '/': (0x2C, False), 'n': (0x2D, False),
    'm': (0x2E, False), '.': (0x2F, False), ' ': (0x31, False), '`': (0x32, False),
    # Shifted ASCII
    'A': (0x00, True), 'S': (0x01, True), 'D': (0x02, True), 'F': (0x03, True),
    'H': (0x04, True), 'G': (0x05, True), 'Z': (0x06, True), 'X': (0x07, True),
    'C': (0x08, True), 'V': (0x09, True), 'B': (0x0B, True), 'Q': (0x0C, True),
    'W': (0x0D, True), 'E': (0x0E, True), 'R': (0x0F, True), 'Y': (0x10, True),
    'T': (0x11, True), '!': (0x12, True), '@': (0x13, True), '#': (0x14, True),
    '$': (0x15, True), '^': (0x16, True), '%': (0x17, True), '+': (0x18, True),
    '(': (0x19, True), '&': (0x1A, True), '_': (0x1B, True), '*': (0x1C, True),
    ')': (0x1D, True), '}': (0x1E, True), 'O': (0x1F, True), 'U': (0x20, True),
    '{': (0x21, True), 'I': (0x22, True), 'P': (0x23, True), 'L': (0x25, True),
    'J': (0x26, True), '"': (0x27, True), 'K': (0x28, True), ':': (0x29, True),
    '|': (0x2A, True), '<': (0x2B, True), '?': (0x2C, True), 'N': (0x2D, True),
    'M': (0x2E, True), '>': (0x2F, True), '~': (0x32, True),
}

# Strict sequential lock so CGEvent down/up pairs never interleave
_EVENT_LOCK = threading.Lock()


def _post_key_pair(vk_code, flags=0, hold_s=0.005, settle_s=0.005):
    """Post a sequential keyDown -> hold -> keyUp -> settle sequence."""
    import Quartz
    non_coalesced = getattr(Quartz, "kCGEventFlagMaskNonCoalesced", 0x100)
    effective_flags = flags | non_coalesced
    with _EVENT_LOCK:
        down = Quartz.CGEventCreateKeyboardEvent(None, vk_code, True)
        Quartz.CGEventSetFlags(down, effective_flags)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
        if hold_s > 0:
            time.sleep(hold_s)

        up = Quartz.CGEventCreateKeyboardEvent(None, vk_code, False)
        Quartz.CGEventSetFlags(up, effective_flags)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)
        if settle_s > 0:
            time.sleep(settle_s)


def press_return():
    """Press and release the Return key."""
    if sys.platform == "darwin":
        _post_key_pair(VK_RETURN, flags=0, hold_s=0.008, settle_s=0.015)


def press_shift_return():
    """Press and release Shift+Return (inserts newline in chat composers without submitting)."""
    if sys.platform == "darwin":
        import Quartz
        _post_key_pair(VK_RETURN, flags=Quartz.kCGEventFlagMaskShift, hold_s=0.008, settle_s=0.015)


def press_tab():
    """Press and release the Tab key."""
    if sys.platform == "darwin":
        _post_key_pair(VK_TAB, flags=0, hold_s=0.006, settle_s=0.006)


def press_shift_tab():
    """Press and release Shift+Tab (safe outdent in IDEs)."""
    if sys.platform == "darwin":
        import Quartz
        _post_key_pair(VK_TAB, flags=Quartz.kCGEventFlagMaskShift, hold_s=0.006, settle_s=0.01)


def press_escape():
    """Press and release Escape (dismisses IDE autocomplete suggest popup)."""
    if sys.platform == "darwin":
        _post_key_pair(VK_ESCAPE, flags=0, hold_s=0.005, settle_s=0.01)


def type_unicode_string(text):
    """
    Type a single character or short Unicode string sequentially.
    Uses native macOS virtual keycodes for ASCII (eliminating Electron/Chromium
    keyCode=0 corruption) and CGEventKeyboardSetUnicodeString for non-ASCII/emojis.
    """
    if not text or sys.platform != "darwin":
        return False

    import Quartz

    # Fast path: single ASCII character mapped to real macOS virtual keycode
    if len(text) == 1 and text in _ASCII_KEYMAP:
        vk, needs_shift = _ASCII_KEYMAP[text]
        flags = Quartz.kCGEventFlagMaskShift if needs_shift else 0
        _post_key_pair(vk, flags=flags, hold_s=0.003, settle_s=0.003)
        return True

    # Unicode / Emoji / non-ASCII fallback via CGEventKeyboardSetUnicodeString
    utf16_len = len(text.encode("utf-16-le")) // 2
    with _EVENT_LOCK:
        down = Quartz.CGEventCreateKeyboardEvent(None, VK_UNICODE_FALLBACK, True)
        Quartz.CGEventSetFlags(down, 0)
        Quartz.CGEventKeyboardSetUnicodeString(down, utf16_len, text)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
        time.sleep(0.004)

        up = Quartz.CGEventCreateKeyboardEvent(None, VK_UNICODE_FALLBACK, False)
        Quartz.CGEventSetFlags(up, 0)
        Quartz.CGEventKeyboardSetUnicodeString(up, utf16_len, text)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)
        time.sleep(0.004)
    return True


def _get_clipboard_string():
    """Read current plain-text clipboard content via NSPasteboard."""
    try:
        from AppKit import NSPasteboard, NSPasteboardTypeString
        pb = NSPasteboard.generalPasteboard()
        return pb.stringForType_(NSPasteboardTypeString)
    except Exception:
        return None


def _set_clipboard_string(text):
    """Write plain-text string to NSPasteboard."""
    try:
        from AppKit import NSPasteboard, NSPasteboardTypeString
        pb = NSPasteboard.generalPasteboard()
        pb.clearContents()
        pb.setString_forType_(text, NSPasteboardTypeString)
        return True
    except Exception:
        return False


def paste_text(text, restore_clipboard=True, restore_delay=0.65, stop_event=None):
    """
    Insert text into the currently focused application using NSPasteboard + Cmd+V.
    Preserves multiline formatting, indentation, tabs, spaces, and Unicode.
    Safely restores the user's previous clipboard content afterwards.
    """
    if not text:
        return True

    if stop_event is not None and stop_event.is_set():
        return False

    if sys.platform != "darwin":
        import pyperclip
        import pyautogui
        prev = None
        if restore_clipboard:
            try:
                prev = pyperclip.paste()
            except Exception:
                pass
        pyperclip.copy(text)
        time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")
        if restore_clipboard and prev is not None:
            time.sleep(restore_delay)
            try:
                pyperclip.copy(prev)
            except Exception:
                pass
        return True

    import Quartz
    previous_clipboard = _get_clipboard_string() if restore_clipboard else None

    if not _set_clipboard_string(text):
        return False

    time.sleep(0.05)
    _post_key_pair(VK_V, flags=Quartz.kCGEventFlagMaskCommand, hold_s=0.01, settle_s=0.02)

    if restore_clipboard and previous_clipboard is not None:
        time.sleep(restore_delay)
        _set_clipboard_string(previous_clipboard)

    return True
