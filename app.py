"""
Faah Autonomous (FAAH-AUTOMATA)
--------------------------------
Cross-platform phone-to-PC auto-typer with human-like cadence, WPM speed control,
unicode/emoji support, live progress tracking, and intelligent application focus.
"""

import os
import sys
import time
import random
import subprocess
import socket
import threading
from flask import Flask, request, jsonify, render_template_string, send_from_directory
import qrcode
import pyautogui
import pyperclip
from typing_controller import TypingController
import permission_manager
import focus_manager

# Disable PyAutoGUI fail-safe crash on corner hover for smoother typing experience
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.0

app = Flask(__name__, static_folder='assets')

# --- Global State & Typing Manager ---
engine = TypingController()


def execute_typing_job(text, wpm=65, mode="auto", target_app="current", auto_send=False, content_mode="auto"):
    return engine.execute_typing_job(
        text=text,
        wpm=wpm,
        mode=mode,
        target_app=target_app,
        auto_send=auto_send,
        content_mode=content_mode,
    )


import secrets

PAIRING_TOKEN = secrets.token_urlsafe(16)
pairing_state = {
    "connected": False,
    "client_ip": None,
    "connected_at": None,
}

def get_local_ip():
    """Returns active Wi-Fi/LAN IPv4 address, or None if not on a LAN."""
    if sys.platform == "darwin":
        for iface in ("en0", "en1"):
            try:
                res = subprocess.run(
                    ["ipconfig", "getifaddr", iface],
                    capture_output=True, text=True, check=False, timeout=2
                )
                ip = res.stdout.strip()
                if ip and not ip.startswith("127."):
                    return ip
            except Exception:
                pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    return None


# --- HTML5 Glassmorphism Web Interface ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
    <title>Faah Autonomous ⚡ Remote Auto-Typer</title>
    <link rel="icon" type="image/png" href="/assets/favicon.png">
    <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
    <meta name="theme-color" content="#0b0f19">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">

    <style>
        :root {
            --bg-color: #070a13;
            --surface: rgba(22, 31, 54, 0.65);
            --surface-border: rgba(255, 255, 255, 0.08);
            --surface-hover: rgba(30, 41, 70, 0.8);
            --primary: #10b981;
            --primary-glow: rgba(16, 185, 129, 0.35);
            --accent: #06b6d4;
            --danger: #ef4444;
            --danger-glow: rgba(239, 68, 68, 0.4);
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
        }

        * {
            box-sizing: border-box;
            -webkit-tap-highlight-color: transparent;
            user-select: none;
        }

        input, textarea {
            user-select: text;
        }

        body {
            margin: 0;
            padding: 0;
            min-height: 100dvh;
            background-color: var(--bg-color);
            background-image: 
                radial-gradient(circle at 10% 15%, rgba(16, 185, 129, 0.18) 0%, transparent 45%),
                radial-gradient(circle at 90% 20%, rgba(6, 182, 212, 0.15) 0%, transparent 40%),
                radial-gradient(circle at 50% 85%, rgba(99, 102, 241, 0.12) 0%, transparent 50%);
            background-attachment: fixed;
            font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, Helvetica, sans-serif;
            color: var(--text-main);
            display: flex;
            flex-direction: column;
            align-items: center;
        }

        .wrapper {
            width: 100%;
            max-width: 520px;
            padding: 16px 20px calc(24px + env(safe-area-inset-bottom));
            display: flex;
            flex-direction: column;
            gap: 16px;
        }

        /* Top Header */
        header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 4px 0;
        }

        .brand {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .brand-icon {
            width: 36px;
            height: 36px;
            border-radius: 10px;
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(6, 182, 212, 0.2));
            border: 1px solid rgba(16, 185, 129, 0.4);
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 0 16px var(--primary-glow);
        }

        .brand-title {
            font-size: 19px;
            font-weight: 700;
            letter-spacing: -0.3px;
            background: linear-gradient(135deg, #ffffff 40%, #a7f3d0 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .ping-pill {
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 11px;
            font-weight: 600;
            padding: 5px 12px;
            border-radius: 20px;
            background: rgba(16, 185, 129, 0.1);
            border: 1px solid rgba(16, 185, 129, 0.3);
            color: #34d399;
            backdrop-filter: blur(10px);
            -webkit-backdrop-filter: blur(10px);
        }

        .pulse-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background-color: #10b981;
            box-shadow: 0 0 8px #10b981;
            animation: pulse 2s infinite;
        }

        @keyframes pulse {
            0% { transform: scale(0.95); opacity: 0.8; }
            50% { transform: scale(1.3); opacity: 1; }
            100% { transform: scale(0.95); opacity: 0.8; }
        }

        /* Glass Cards */
        .glass-card {
            background: var(--surface);
            backdrop-filter: blur(24px);
            -webkit-backdrop-filter: blur(24px);
            border: 1px solid var(--surface-border);
            border-radius: 18px;
            padding: 16px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.35);
        }

        /* Text Input Area */
        .textarea-container {
            position: relative;
            display: flex;
            flex-direction: column;
        }

        textarea {
            width: 100%;
            height: 170px;
            padding: 14px 14px 40px 14px;
            background: rgba(11, 15, 25, 0.7);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            color: #ffffff;
            font-size: 16px;
            line-height: 1.5;
            resize: none;
            outline: none;
            transition: all 0.2s ease;
        }

        textarea:focus {
            border-color: rgba(16, 185, 129, 0.6);
            box-shadow: 0 0 20px rgba(16, 185, 129, 0.2);
            background: rgba(11, 15, 25, 0.85);
        }

        .textarea-footer {
            position: absolute;
            bottom: 8px;
            left: 12px;
            right: 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            pointer-events: none;
        }

        .char-counter {
            font-size: 11px;
            font-weight: 500;
            color: var(--text-muted);
        }

        .quick-actions {
            display: flex;
            gap: 6px;
            pointer-events: auto;
        }

        .btn-mini {
            padding: 4px 9px;
            font-size: 11px;
            font-weight: 600;
            border-radius: 6px;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.1);
            color: var(--text-muted);
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 4px;
            transition: all 0.15s ease;
        }

        .btn-mini:active {
            background: rgba(255, 255, 255, 0.2);
            color: #fff;
            transform: scale(0.96);
        }

        /* Controls Section */
        .controls-grid {
            display: flex;
            flex-direction: column;
            gap: 14px;
        }

        .control-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 10px;
        }

        .control-label {
            font-size: 13px;
            font-weight: 600;
            color: #e2e8f0;
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
        }

        select.app-select {
            background: rgba(11, 15, 25, 0.8);
            border: 1px solid rgba(255, 255, 255, 0.12);
            color: #e2e8f0;
            padding: 8px 12px;
            border-radius: 10px;
            font-size: 13px;
            font-weight: 600;
            outline: none;
            cursor: pointer;
            max-width: 100%;
            min-width: 0;
            flex: 1 1 180px;
        }

        /* WPM Slider & Badges */
        .wpm-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }

        .wpm-value {
            font-size: 13px;
            font-weight: 700;
            padding: 3px 10px;
            border-radius: 12px;
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(6, 182, 212, 0.2));
            border: 1px solid rgba(16, 185, 129, 0.4);
            color: #34d399;
        }

        input[type="range"] {
            width: 100%;
            height: 6px;
            border-radius: 4px;
            background: rgba(255, 255, 255, 0.12);
            outline: none;
            -webkit-appearance: none;
            margin: 8px 0;
        }

        input[type="range"]::-webkit-slider-thumb {
            -webkit-appearance: none;
            width: 22px;
            height: 22px;
            border-radius: 50%;
            background: linear-gradient(135deg, #10b981, #06b6d4);
            box-shadow: 0 0 12px var(--primary-glow);
            border: 2px solid #ffffff;
            cursor: pointer;
        }

        .presets-bar {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(62px, 1fr));
            gap: 6px;
            margin-top: 6px;
        }

        .preset-chip {
            padding: 7px 4px;
            border-radius: 8px;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            font-size: 11px;
            font-weight: 600;
            color: var(--text-muted);
            text-align: center;
            cursor: pointer;
            transition: all 0.15s ease;
            white-space: nowrap;
        }

        .preset-chip.active {
            background: rgba(16, 185, 129, 0.2);
            border-color: rgba(16, 185, 129, 0.5);
            color: #34d399;
        }

        /* Action Buttons */
        .action-row {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 4px;
        }

        .btn-primary {
            flex: 1 1 160px;
            min-width: 0;
            padding: 15px;
            border-radius: 14px;
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            border: none;
            color: #ffffff;
            font-size: 16px;
            font-weight: 700;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            cursor: pointer;
            box-shadow: 0 6px 24px var(--primary-glow);
            transition: all 0.15s ease;
        }

        .btn-primary:active {
            transform: scale(0.97);
            filter: brightness(1.1);
        }

        .btn-stop {
            flex: 1;
            padding: 15px;
            border-radius: 14px;
            background: linear-gradient(135deg, #ef4444 0%, #b91c1c 100%);
            border: none;
            color: #ffffff;
            font-size: 16px;
            font-weight: 700;
            display: none;
            align-items: center;
            justify-content: center;
            gap: 8px;
            cursor: pointer;
            box-shadow: 0 6px 24px var(--danger-glow);
            animation: pulse-danger 1.5s infinite;
        }

        @keyframes pulse-danger {
            0% { box-shadow: 0 0 10px rgba(239, 68, 68, 0.4); }
            50% { box-shadow: 0 0 24px rgba(239, 68, 68, 0.7); }
            100% { box-shadow: 0 0 10px rgba(239, 68, 68, 0.4); }
        }

        .btn-paste-instant {
            flex: 0 1 auto;
            min-width: 120px;
            padding: 15px 16px;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.12);
            color: #cbd5e1;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            transition: all 0.15s ease;
        }

        .btn-server-stop {
            width: 100%;
            padding: 11px 14px;
            border-radius: 12px;
            background: rgba(220, 38, 38, 0.16);
            border: 1px solid rgba(248, 113, 113, 0.36);
            color: #fecaca;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            transition: all 0.15s ease;
        }

        .btn-server-stop:active {
            background: rgba(220, 38, 38, 0.32);
            transform: scale(0.98);
        }

        @media (max-width: 400px) {
            .btn-primary, .btn-stop, .btn-paste-instant {
                flex: 1 1 100%;
            }
        }

        .btn-paste-instant:active {
            background: rgba(255, 255, 255, 0.18);
            color: #fff;
            transform: scale(0.97);
        }

        .btn-primary:disabled,
        .btn-paste-instant:disabled {
            opacity: 0.45;
            cursor: not-allowed;
        }

        /* Live Progress Card */
        .progress-card {
            display: none;
            flex-direction: column;
            gap: 10px;
            border-color: rgba(16, 185, 129, 0.4);
            background: rgba(16, 185, 129, 0.05);
        }

        .progress-header {
            display: flex;
            justify-content: space-between;
            font-size: 13px;
            font-weight: 600;
            color: #a7f3d0;
        }

        .progress-track {
            width: 100%;
            height: 8px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 6px;
            overflow: hidden;
        }

        .progress-fill {
            width: 0%;
            height: 100%;
            background: linear-gradient(90deg, #10b981, #06b6d4);
            border-radius: 6px;
            transition: width 0.15s linear;
        }

        .progress-stats {
            display: flex;
            justify-content: space-between;
            font-size: 11px;
            color: var(--text-muted);
        }

        /* Sound & Preferences Row */
        .footer-tools {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 12px;
            color: var(--text-muted);
            padding: 0 4px;
        }

        .tool-toggle {
            display: flex;
            align-items: center;
            gap: 6px;
            cursor: pointer;
        }
    </style>
</head>
<body>

<div class="wrapper">
    <!-- Header -->
    <header>
        <div class="brand">
            <div class="brand-icon">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                    <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
                </svg>
            </div>
            <div class="brand-title">Faah Autonomous</div>
        </div>
        <div class="ping-pill" id="pingBadge">
            <span class="pulse-dot"></span>
            <span id="pingStatus">Connected</span>
        </div>
    </header>

    <!-- Main Input Card -->
    <div class="glass-card textarea-container">
        <textarea id="textInput" placeholder="Paste or type text here to stream into your computer..."></textarea>
        <div class="textarea-footer">
            <div class="char-counter" id="charCounter">0 words • 0 chars</div>
            <div class="quick-actions">
                <button class="btn-mini" onclick="pasteFromClipboard()">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"></path><rect x="8" y="2" width="8" height="4" rx="1" ry="1"></rect></svg>
                    Paste
                </button>
                <button class="btn-mini" onclick="clearInput()">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
                    Clear
                </button>
            </div>
        </div>
    </div>

    <!-- Live Typing Progress Card -->
    <div class="glass-card progress-card" id="progressCard">
        <div class="progress-header">
            <span id="progressTitle">⚡ Streaming to Computer...</span>
            <span id="progressPercent">0%</span>
        </div>
        <div class="progress-track">
            <div class="progress-fill" id="progressFill"></div>
        </div>
        <div class="progress-stats">
            <span id="progressCount">0 / 0 characters</span>
            <span id="progressElapsed">0.0s elapsed</span>
        </div>
    </div>

    <!-- Speed & Target Controls Card -->
    <div class="glass-card controls-grid">
        <!-- Target Application -->
        <div class="control-row">
            <span class="control-label">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#06b6d4" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><line x1="3" y1="9" x2="21" y2="9"></line><line x1="9" y1="21" x2="9" y2="9"></line></svg>
                Focus Window
            </span>
            <select class="app-select" id="appSelect">
                <option value="active" selected>🎯 Current Focus (System-Wide)</option>
                <option value="Google Chrome">🌐 Google Chrome / Docs</option>
                <option value="Antigravity">🚀 Antigravity IDE</option>
                <option value="Cursor">💻 Cursor / VS Code</option>
                <option value="Notes">📝 Notes / TextEdit / Word</option>
                <option value="Terminal">🖥️ Terminal</option>
            </select>
        </div>

        <!-- Target / Content Mode -->
        <div class="control-row">
            <span class="control-label">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#a855f7" stroke-width="2"><polyline points="16 18 22 12 16 6"></polyline><polyline points="8 6 2 12 8 18"></polyline></svg>
                Content Mode
            </span>
            <select class="app-select" id="contentModeSelect">
                <option value="auto" selected>✨ Auto-Detect (IDE / Chat / Text)</option>
                <option value="normal_text">📝 Normal Text</option>
                <option value="code_editor">💻 Code Editor</option>
                <option value="agent_chat">🤖 Antigravity Agent Chat</option>
            </select>
        </div>

        <!-- WPM Slider -->
        <div>
            <div class="wpm-header">
                <span class="control-label">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"></path></svg>
                    Typing Cadence
                </span>
                <span class="wpm-value" id="wpmDisplay">65 WPM</span>
            </div>
            <input type="range" id="wpmSlider" min="25" max="160" value="65" oninput="setWpm(this.value)">
            <div class="presets-bar">
                <div class="preset-chip" onclick="setPreset(40, this)">40 Slow</div>
                <div class="preset-chip active" onclick="setPreset(65, this)">65 Normal</div>
                <div class="preset-chip" onclick="setPreset(95, this)">95 Fast</div>
                <div class="preset-chip" onclick="setPreset(135, this)">135 Turbo</div>
                <div class="preset-chip" onclick="setInstantPreset(this)">⚡ Instant</div>
            </div>
        </div>
    </div>

    <!-- Action Buttons -->
    <div class="action-row">
        <button class="btn-primary" id="btnStart" onclick="startSelectedTyping()">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>
            <span id="btnStartLabel">Type with WPM</span>
        </button>
        <button class="btn-stop" id="btnStop" onclick="stopTyping()">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><rect x="5" y="5" width="14" height="14" rx="2"></rect></svg>
            Stop Typing
        </button>
        <button class="btn-paste-instant" id="btnQuickPaste" title="Instantly paste text into target application" onclick="startTyping('paste')">
            ⚡ Quick Paste
        </button>
    </div>

    <!-- Stop Server Control -->
    <button class="btn-server-stop" id="btnServerStop" onclick="stopMacServer()">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M18.36 6.64a9 9 0 1 1-12.73 0"></path><line x1="12" y1="2" x2="12" y2="12"></line></svg>
        Stop Server
    </button>

    <!-- Extra Tools -->
    <div class="footer-tools">
        <label class="tool-toggle">
            <input type="checkbox" id="soundToggle" onchange="toggleAudio(this.checked)">
            <span>🔊 Click Sound Effects</span>
        </label>
        <label class="tool-toggle">
            <input type="checkbox" id="hapticToggle" checked>
            <span>📳 Haptics</span>
        </label>
    </div>
</div>

<script>
    let currentWpm = 65;
    let instantSpeedSelected = false;
    let audioCtx = null;
    let soundEnabled = false;

    // --- Audio Feedback (Web Audio API Synthesizer) ---
    function playClick() {
        if (!soundEnabled) return;
        try {
            if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();
            osc.type = 'triangle';
            osc.frequency.setValueAtTime(600 + Math.random() * 200, audioCtx.currentTime);
            gain.gain.setValueAtTime(0.04, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + 0.04);
            osc.connect(gain);
            gain.connect(audioCtx.destination);
            osc.start();
            osc.stop(audioCtx.currentTime + 0.04);
        } catch(e) {}
    }

    function triggerHaptic(ms = 12) {
        if (document.getElementById('hapticToggle').checked && navigator.vibrate) {
            navigator.vibrate(ms);
        }
    }

    function toggleAudio(val) {
        soundEnabled = val;
        if (val && !audioCtx) {
            audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
    }

    // --- Text Metrics ---
    const textInput = document.getElementById('textInput');
    const charCounter = document.getElementById('charCounter');

    textInput.addEventListener('input', () => {
        const text = textInput.value;
        const chars = text.length;
        const words = text.trim() ? text.trim().split(/\\s+/).length : 0;
        charCounter.innerText = `${words} words • ${chars} chars`;
    });

    // --- WPM Controls ---
    function setWpm(val) {
        instantSpeedSelected = false;
        currentWpm = parseInt(val);
        document.getElementById('wpmDisplay').innerText = `${currentWpm} WPM`;
        document.getElementById('btnStartLabel').innerText = 'Type with WPM';
        document.querySelectorAll('.preset-chip').forEach(c => c.classList.remove('active'));
    }

    function setPreset(val, el) {
        triggerHaptic(10);
        document.getElementById('wpmSlider').value = val;
        setWpm(val);
        if (el) el.classList.add('active');
    }

    function setInstantPreset(el) {
        triggerHaptic(12);
        instantSpeedSelected = true;
        document.getElementById('wpmDisplay').innerText = '⚡ Instant';
        document.getElementById('btnStartLabel').innerText = 'Type Instantly';
        document.querySelectorAll('.preset-chip').forEach(c => c.classList.remove('active'));
        if (el) el.classList.add('active');
    }

    function startSelectedTyping() {
        startTyping(instantSpeedSelected ? 'instant' : 'cadence');
    }

    async function stopMacServer() {
        triggerHaptic([40, 60, 40]);
        const btn = document.getElementById('btnServerStop');
        if (btn) {
            btn.disabled = true;
            btn.innerText = 'Stopping Server...';
        }
        try {
            await fetch('/server/shutdown', { method: 'POST' });
        } catch(e) {}
        document.getElementById('pingStatus').innerText = 'Server Stopped';
        document.getElementById('pingBadge').style.borderColor = 'rgba(239, 68, 68, 0.4)';
        document.getElementById('pingBadge').style.color = '#ef4444';
        if (btn) btn.innerText = 'Server Stopped';
    }

    async function pasteFromClipboard() {
        triggerHaptic(12);
        try {
            const text = await navigator.clipboard.readText();
            if (text) {
                textInput.value = text;
                textInput.dispatchEvent(new Event('input'));
            }
        } catch(e) {
            alert("Clipboard permission required. Please paste manually into the box.");
        }
    }

    function clearInput() {
        triggerHaptic(15);
        textInput.value = '';
        textInput.dispatchEvent(new Event('input'));
    }

    let isSubmitting = false;

    function setActionButtonsDisabled(disabled) {
        ['btnStart', 'btnQuickPaste'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.disabled = disabled;
        });
    }

    // --- Typing Trigger & Stop ---
    async function startTyping(mode = 'cadence') {
        if (isSubmitting) return;
        const text = textInput.value;
        if (!text) {
            triggerHaptic([30, 50, 30]);
            alert("Please paste or type text first!");
            return;
        }

        isSubmitting = true;
        setActionButtonsDisabled(true);
        triggerHaptic(20);
        playClick();

        const targetApp = document.getElementById('appSelect').value;
        const contentMode = document.getElementById('contentModeSelect').value;

        try {
            const res = await fetch('/type', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    text: text,
                    wpm: currentWpm,
                    mode: mode,
                    target: targetApp,
                    content_mode: contentMode
                })
            });
            const data = await res.json();
            if (!res.ok) {
                alert(data.error || "Server busy or error.");
                setActionButtonsDisabled(false);
            }
        } catch(err) {
            alert("Error communicating with computer: " + err);
            setActionButtonsDisabled(false);
        } finally {
            isSubmitting = false;
        }
    }

    async function stopTyping() {
        triggerHaptic([40, 60, 40]);
        try {
            await fetch('/stop', { method: 'POST' });
        } catch(e) {}
    }

    // --- Real-time Polling & Heartbeat ---
    async function checkStatus() {
        try {
            const t0 = performance.now();
            const res = await fetch('/status');
            const pingMs = Math.round(performance.now() - t0);
            
            if (res.ok) {
                const data = await res.json();
                document.getElementById('pingStatus').innerText = `${pingMs}ms`;
                
                const progressCard = document.getElementById('progressCard');
                const btnStart = document.getElementById('btnStart');
                const btnStop = document.getElementById('btnStop');

                if (data.is_typing) {
                    setActionButtonsDisabled(true);
                    progressCard.style.display = 'flex';
                    btnStart.style.display = 'none';
                    btnStop.style.display = 'flex';

                    document.getElementById('progressPercent').innerText = `${data.percent}%`;
                    document.getElementById('progressFill').style.width = `${data.percent}%`;
                    document.getElementById('progressCount').innerText = `${data.chars_typed} / ${data.total_chars} chars`;
                    document.getElementById('progressElapsed').innerText = `${data.elapsed_seconds}s • ${data.wpm} WPM`;
                } else {
                    setActionButtonsDisabled(false);
                    progressCard.style.display = 'none';
                    btnStart.style.display = 'flex';
                    btnStop.style.display = 'none';
                }
            }
        } catch(err) {
            document.getElementById('pingStatus').innerText = 'Offline';
            document.getElementById('pingBadge').style.borderColor = 'rgba(239, 68, 68, 0.4)';
            document.getElementById('pingBadge').style.color = '#ef4444';
        }
        setTimeout(checkStatus, 700);
    }

    // Start polling immediately
    checkStatus();
</script>
</body>
</html>
"""

QR_UI_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Faah Automata — Pair Phone</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            background: radial-gradient(circle at 20% 20%, #162033 0%, #090d14 65%);
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
            color: #e2e8f0;
            padding: 20px;
        }
        .qr-card {
            display: inline-flex;
            flex-direction: column;
            align-items: center;
            padding: 18px;
            border-radius: 22px;
            background: rgba(17, 24, 39, 0.86);
            border: 1px solid rgba(148, 163, 184, 0.16);
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(56, 189, 248, 0.08);
            backdrop-filter: blur(18px);
            width: fit-content;
            animation: fadeIn 0.35s ease-out;
        }
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(8px) scale(0.98); }
            to { opacity: 1; transform: translateY(0) scale(1); }
        }
        .header {
            width: 100%;
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 14px;
            gap: 12px;
        }
        .brand {
            font-size: 13px;
            font-weight: 600;
            letter-spacing: 0.04em;
            color: #f8fafc;
        }
        .wifi-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 11px;
            color: #94a3b8;
            background: rgba(30, 41, 59, 0.8);
            padding: 4px 9px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 184, 0.14);
        }
        .dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #22c55e;
            box-shadow: 0 0 8px rgba(34, 197, 94, 0.7);
        }
        .dot.error {
            background: #ef4444;
            box-shadow: 0 0 8px rgba(239, 68, 68, 0.7);
        }
        .qr-frame {
            width: 240px;
            height: 240px;
            aspect-ratio: 1 / 1;
            border-radius: 14px;
            overflow: hidden;
            background: #ffffff;
            padding: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .qr-frame img {
            width: 100%;
            height: 100%;
            display: block;
            image-rendering: pixelated;
        }
        .error-box {
            width: 240px;
            padding: 18px;
            border-radius: 14px;
            background: rgba(127, 29, 29, 0.35);
            border: 1px solid rgba(248, 113, 113, 0.35);
            color: #fecaca;
            font-size: 12px;
            line-height: 1.5;
            text-align: center;
        }
        .status-row {
            margin-top: 14px;
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 12.5px;
            font-weight: 500;
            color: #cbd5e1;
        }
        .pulse {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #38bdf8;
            animation: pulse 1.6s infinite;
        }
        .pulse.connected {
            background: #10b981;
            animation: none;
            box-shadow: 0 0 10px rgba(16, 185, 129, 0.8);
        }
        @keyframes pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.4; transform: scale(0.8); }
        }
    </style>
</head>
<body>
    <div class="qr-card">
        <div class="header">
            <span class="brand">FAAH AUTOMATA</span>
            <span class="wifi-pill">
                <span class="dot {{ '' if wifi_ok else 'error' }}"></span>
                <span>{{ ip_label }}</span>
            </span>
        </div>
        {% if wifi_ok %}
        <div class="qr-frame">
            <img src="/qr.png" alt="Pair Phone QR Code">
        </div>
        <div class="status-row">
            <span id="connDot" class="pulse"></span>
            <span id="connText">Waiting for phone...</span>
        </div>
        {% else %}
        <div class="error-box">
            No Wi-Fi / LAN IP detected.<br>Connect your Mac to Wi-Fi and reload.
        </div>
        {% endif %}
    </div>
    <script>
        async function pollPairing() {
            try {
                const res = await fetch('/pairing/status');
                const data = await res.json();
                const dot = document.getElementById('connDot');
                const txt = document.getElementById('connText');
                if (dot && txt) {
                    if (data.connected) {
                        dot.classList.add('connected');
                        txt.textContent = 'Connected';
                    } else {
                        dot.classList.remove('connected');
                        txt.textContent = 'Waiting for phone...';
                    }
                }
            } catch (e) {}
            setTimeout(pollPairing, 1200);
        }
        pollPairing();
    </script>
</body>
</html>
"""

def _is_authorized(req):
    token = req.args.get('token') or req.headers.get('X-Pairing-Token')
    if not token and req.is_json:
        token = (req.get_json(silent=True) or {}).get('token')
    return token == PAIRING_TOKEN

@app.route('/')
def index():
    token = request.args.get('token')
    if token == PAIRING_TOKEN:
        pairing_state["connected"] = True
        pairing_state["client_ip"] = request.remote_addr
        pairing_state["connected_at"] = time.time()
    return render_template_string(HTML_TEMPLATE)

@app.route('/qr')
def qr_page():
    local_ip = get_local_ip()
    wifi_ok = local_ip is not None
    ip_label = f"{local_ip}:5050" if wifi_ok else "No Wi-Fi"
    return render_template_string(QR_UI_TEMPLATE, wifi_ok=wifi_ok, ip_label=ip_label)

@app.route('/qr.png')
def qr_image():
    local_ip = get_local_ip()
    if not local_ip:
        return jsonify({"error": "No Wi-Fi / LAN IP detected"}), 503
    url = f"http://{local_ip}:5050/?token={PAIRING_TOKEN}"
    qr = qrcode.QRCode(box_size=10, border=1)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    qr_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "connect_qr.png")
    img.save(qr_path)
    return send_from_directory(os.path.dirname(qr_path), "connect_qr.png", mimetype="image/png")

@app.route('/pairing/status', methods=['GET'])
def get_pairing_status():
    local_ip = get_local_ip()
    return jsonify({
        "connected": pairing_state["connected"],
        "client_ip": pairing_state["client_ip"],
        "wifi_ok": local_ip is not None,
        "ip": local_ip,
        "port": 5050,
    })

@app.route('/assets/<path:filename>')
def serve_assets(filename):
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
    return send_from_directory(assets_dir, filename)

@app.route('/favicon.ico')
def favicon():
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
    return send_from_directory(assets_dir, 'favicon.png', mimetype='image/png')

@app.route('/apple-touch-icon.png')
def apple_touch_icon():
    assets_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
    return send_from_directory(assets_dir, 'apple-touch-icon.png', mimetype='image/png')

@app.route('/status', methods=['GET'])
def get_status():
    return jsonify(engine.get_status())

@app.route('/stop', methods=['POST'])
def stop_typing_endpoint():
    stopped = engine.request_stop()
    return jsonify({"status": "stop_requested", "was_typing": stopped})

@app.route('/server/shutdown', methods=['POST'])
def shutdown_server_endpoint():
    engine.request_stop()
    pairing_state["connected"] = False
    def _exit_soon():
        time.sleep(0.2)
        os._exit(0)
    threading.Thread(target=_exit_soon, daemon=True).start()
    return jsonify({"status": "server_stopping"})

@app.route('/permissions', methods=['GET'])
def get_permissions():
    return jsonify(permission_manager.get_permission_status())

@app.route('/permissions/open', methods=['POST'])
def open_permissions():
    data = request.get_json() or {}
    pane = data.get('pane', 'accessibility')
    if pane == 'input_monitoring':
        ok = permission_manager.open_input_monitoring_settings()
    else:
        ok = permission_manager.open_accessibility_settings()
    return jsonify({"opened": ok, "pane": pane})

@app.route('/type', methods=['POST'])
def handle_type():
    data = request.get_json() or {}
    text = data.get('text', '')
    wpm = data.get('wpm', 65)
    mode = data.get('mode', 'auto')
    target = data.get('target', 'current')
    auto_send = bool(data.get('auto_send', False))
    content_mode = data.get('content_mode', 'auto')

    if not text:
        return jsonify({'error': 'No text provided'}), 400

    if engine.is_typing:
        return jsonify({'error': 'Computer is currently typing another job. Please wait or tap Stop.'}), 429

    threading.Thread(
        target=execute_typing_job,
        args=(text, wpm, mode, target, auto_send, content_mode),
        daemon=True
    ).start()

    return jsonify({'status': 'Typing job initiated', 'total_chars': len(text)})


def show_qr_code(url):
    """Generates a clean QR code image with the app logo and opens it."""
    try:
        qr = qrcode.QRCode(box_size=10, border=3)
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        qr_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "connect_qr.png")
        img.save(qr_path)

        if sys.platform == 'darwin':
            subprocess.run(["open", qr_path], check=False)
        elif sys.platform.startswith('win'):
            os.startfile(qr_path)
    except Exception as e:
        print(f"Notice opening QR image: {e}")


if __name__ == '__main__':
    port = 5050
    local_ip = get_local_ip()

    print("=" * 60)
    print("🚀 Faah Autonomous (FAAH-AUTOMATA) Running!")
    if local_ip:
        url = f"http://{local_ip}:{port}/?token={PAIRING_TOKEN}"
        print(f"🔗 Connect your phone to: {url}")
    else:
        print("❌ No Wi-Fi / LAN IP detected. Connect to Wi-Fi so your phone can reach this Mac.")
    print("=" * 60)

    if sys.platform == 'darwin' and os.environ.get('FAAH_ELECTRON') != '1' and '--no-browser' not in sys.argv:
        subprocess.run(["open", f"http://127.0.0.1:{port}/qr"], check=False)

    # Start Flask server
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
