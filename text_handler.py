"""Text processing and typing functionality for Phone Keyboard to PC"""
import time
import random
import pyperclip
from pynput.keyboard import Key, Controller as KeyboardController
import permission_manager
import focus_manager
import system_input


def bring_chrome_to_front():
    """
    Deprecated: Kept only for backwards compatibility if explicitly called.
    System-wide typing now preserves the currently focused application.
    """
    return focus_manager.activate_app_if_requested("Google Chrome")


class TextHandler:
    """Handles text processing, clipboard operations, and typing simulation"""
    
    def __init__(self):
        self.keyboard_controller = KeyboardController()
        self.simulate_enter = False
        self.copy_to_clipboard = True
        
        # Update buffering for voice-to-text corrections
        self.update_buffer = []
        self.buffer_update_count = 0
        self.buffer_timer = None
        self.last_typed_text = ""
        self.last_buffered_text = ""
        self.buffer_timeout = 0.5
        self.buffer_size = 2
    
    def find_new_text(self, old_text, new_text):
        """Find the new portion of text that was added"""
        if not old_text:
            return new_text
        
        if new_text.startswith(old_text):
            return new_text[len(old_text):]
        
        # Find the longest common prefix
        common_length = 0
        min_len = min(len(old_text), len(new_text))
        for i in range(min_len):
            if old_text[i] == new_text[i]:
                common_length += 1
            else:
                break
        
        return new_text[common_length:]
    
    def copy_text(self, text):
        """Copy text to clipboard"""
        if self.copy_to_clipboard:
            try:
                pyperclip.copy(text)
            except Exception as e:
                print(f"Clipboard error: {e}")
    
    def type_text(self, text, on_display_update=None):
        """Type text into the currently focused application without stealing focus."""
        if not text:
            return

        if not permission_manager.check_accessibility_permission(prompt=False):
            print("[Permission] macOS Accessibility permission is required to type.")
            return

        elem_info = focus_manager.get_focused_element_info()
        if elem_info.get("is_secure"):
            print("[Safety] Blocked typing into password/secure text field.")
            return

        if on_display_update:
            on_display_update(text)

        try:
            app_info = focus_manager.get_frontmost_app()
            app_kind = focus_manager.classify_app(app_info)
            # For IDEs, terminals, or multiline code, use safe clipboard paste
            if app_kind in ("ide", "terminal") or "\n" in text or len(text) > 150:
                system_input.paste_text(text, restore_clipboard=not self.copy_to_clipboard)
                if self.simulate_enter:
                    system_input.press_return()
                return

            for char in text:
                if char == '\n':
                    if self.simulate_enter:
                        system_input.press_return()
                elif char == '\t':
                    system_input.press_tab()
                else:
                    system_input.type_unicode_string(char)
                
                # Human-like randomized delay between keystrokes
                delay = random.uniform(0.03, 0.08)
                
                # Natural micro-pauses at punctuation, newlines, or word boundaries
                if char in ('.', '!', '?', '\n'):
                    delay += random.uniform(0.2, 0.45)
                elif char in (',', ';', ':'):
                    delay += random.uniform(0.1, 0.2)
                elif char == ' ':
                    delay += random.uniform(0.02, 0.06)
                
                time.sleep(delay)
        except Exception as e:
            print(f"Error typing text: {e}")
    
    def add_to_buffer(self, text):
        """Add text update to buffer for voice-to-text corrections"""
        if text != self.last_buffered_text:
            self.buffer_update_count += 1
            self.last_buffered_text = text
        
        if not self.update_buffer or self.update_buffer[-1] != text:
            self.update_buffer.append(text)
    
    def process_buffer(self, on_process):
        """Process buffered updates - use the latest complete text"""
        if not self.update_buffer:
            return
        
        latest_text = self.update_buffer[-1]
        
        # Clear buffer
        self.update_buffer = []
        self.buffer_update_count = 0
        self.last_buffered_text = ""
        self.buffer_timer = None
        
        # Find what's new
        new_text_portion = self.find_new_text(self.last_typed_text, latest_text)
        
        if new_text_portion and on_process:
            on_process(new_text_portion)
            self.last_typed_text = latest_text
        
        return latest_text
    
    def should_process_buffer(self):
        """Check if buffer should be processed immediately"""
        return self.buffer_update_count >= self.buffer_size
    
    def reset_typing_state(self, current_text="", cancel_timer=None):
        """Reset typing state"""
        self.last_typed_text = current_text
        self.update_buffer = []
        self.buffer_update_count = 0
        self.last_buffered_text = ""
        if self.buffer_timer and cancel_timer:
            cancel_timer(self.buffer_timer)
            self.buffer_timer = None

