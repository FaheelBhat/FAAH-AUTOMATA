"""
macOS Permission Manager for Faah Automata
Checks Accessibility and Input Monitoring permissions and provides helpers
to open the relevant System Settings panes.
"""

import sys
import subprocess


def is_macos():
    return sys.platform == "darwin"


def check_accessibility_permission(prompt=False):
    """
    Check if the current process has macOS Accessibility permissions.
    If prompt=True, macOS may show the system prompt to grant access.
    """
    if not is_macos():
        return True

    try:
        import ApplicationServices
        if prompt:
            options = {ApplicationServices.kAXTrustedCheckOptionPrompt: True}
            return bool(ApplicationServices.AXIsProcessTrustedWithOptions(options))
        return bool(ApplicationServices.AXIsProcessTrusted())
    except Exception:
        # Fallback: try Quartz/HIServices via ctypes if PyObjC import fails
        try:
            import ctypes
            app_services = ctypes.cdll.LoadLibrary(
                "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
            )
            app_services.AXIsProcessTrusted.restype = ctypes.c_bool
            return bool(app_services.AXIsProcessTrusted())
        except Exception:
            return False


def check_input_monitoring_permission():
    """
    Check if the current process has macOS Input Monitoring permissions
    (required for global hotkeys via CGEventTap / pynput).
    """
    if not is_macos():
        return True

    try:
        import Quartz
        if hasattr(Quartz, "CGPreflightListenEventAccess"):
            return bool(Quartz.CGPreflightListenEventAccess())
    except Exception:
        pass

    # If CGPreflightListenEventAccess is unavailable, Accessibility usually covers it
    return check_accessibility_permission(prompt=False)


def open_accessibility_settings():
    """Open macOS System Settings -> Privacy & Security -> Accessibility."""
    if not is_macos():
        return False
    try:
        subprocess.run(
            ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"],
            check=False,
        )
        return True
    except Exception:
        return False


def open_input_monitoring_settings():
    """Open macOS System Settings -> Privacy & Security -> Input Monitoring."""
    if not is_macos():
        return False
    try:
        subprocess.run(
            ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent"],
            check=False,
        )
        return True
    except Exception:
        return False


def get_permission_status():
    """Return a structured dictionary of macOS permission states."""
    accessibility = check_accessibility_permission(prompt=False)
    input_monitoring = check_input_monitoring_permission()
    return {
        "platform": sys.platform,
        "accessibility": accessibility,
        "input_monitoring": input_monitoring,
        "all_granted": accessibility and input_monitoring,
        "instructions": (
            "Enable Accessibility (and Input Monitoring for global hotkeys) in "
            "System Settings -> Privacy & Security for your Terminal or Python/Faah Automata app."
        ),
    }
