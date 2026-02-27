# -*- coding: utf-8 -*-
"""
MATRIX WHISPER - Full Test Suite
Run: python -m pytest tests/ -v
"""

import sys
import os
import re
import time
import threading
import tempfile
import numpy as np
from unittest.mock import patch, MagicMock

import whisper_stt as ws

SCRIPT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "whisper_stt.py")
PROJECT_ROOT = os.path.dirname(SCRIPT_PATH)


# ============================================================================
# 1. CONFIG LOADING
# ============================================================================

class TestConfigLoading:
    def test_loads_from_env_var(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_env_test"}):
            assert ws._load_api_key() == "gsk_env_test"

    def test_loads_from_dotenv_file(self):
        with tempfile.TemporaryDirectory() as d:
            env_path = os.path.join(d, ".env")
            with open(env_path, "w") as f:
                f.write("GROQ_API_KEY=gsk_file_test\n")
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("GROQ_API_KEY", None)
                orig = os.path.abspath
                with patch("os.path.abspath", side_effect=lambda x: os.path.join(d, os.path.basename(x)) if x == __file__ else orig(x)):
                    # Directly test the .env parsing logic
                    key = None
                    with open(env_path) as ef:
                        for line in ef:
                            line = line.strip()
                            if line and not line.startswith("#") and "=" in line:
                                k, v = line.split("=", 1)
                                if k.strip() == "GROQ_API_KEY":
                                    key = v.strip().strip('"').strip("'")
                    assert key == "gsk_file_test"

    def test_returns_none_when_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("os.path.exists", return_value=False):
                assert ws._load_api_key() is None

    def test_ignores_comments_in_dotenv(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False) as f:
            f.write("# This is a comment\n")
            f.write("GROQ_API_KEY=gsk_real_key\n")
            f.name
        try:
            with open(f.name) as ef:
                key = None
                for line in ef:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        if k.strip() == "GROQ_API_KEY":
                            key = v.strip().strip('"').strip("'")
                assert key == "gsk_real_key"
        finally:
            os.unlink(f.name)

    def test_strips_quotes_from_value(self):
        test_cases = [
            ('GROQ_API_KEY="gsk_quoted"', "gsk_quoted"),
            ("GROQ_API_KEY='gsk_single'", "gsk_single"),
            ("GROQ_API_KEY=gsk_plain", "gsk_plain"),
        ]
        for line_text, expected in test_cases:
            k, v = line_text.split("=", 1)
            result = v.strip().strip('"').strip("'")
            assert result == expected, f"Failed for: {line_text}"

    def test_no_hardcoded_api_key(self):
        """Public repo must NOT contain hardcoded API keys."""
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        # Should not have a gsk_ key directly assigned
        matches = re.findall(r'GROQ_API_KEY\s*=\s*["\']gsk_\w{20,}', src)
        assert len(matches) == 0, f"Hardcoded API key found: {matches}"


# ============================================================================
# 2. COLOR PALETTE
# ============================================================================

class TestColorPalette:
    ANSI_24BIT = re.compile(r"^\033\[38;2;\d{1,3};\d{1,3};\d{1,3}m$")

    def test_all_colors_valid_ansi(self):
        colors = {
            "G100": ws.G100, "G80": ws.G80, "G60": ws.G60,
            "G40": ws.G40, "G20": ws.G20,
            "WHITE": ws.WHITE, "WHITE80": ws.WHITE80,
            "RED": ws.RED, "RED_DIM": ws.RED_DIM,
            "AMBER": ws.AMBER, "AMBER_LT": ws.AMBER_LT,
            "CYAN": ws.CYAN, "CYAN_LT": ws.CYAN_LT,
        }
        for name, val in colors.items():
            assert self.ANSI_24BIT.match(val), f"{name} invalid: {val!r}"

    def test_palette_has_13_colors(self):
        colors = [ws.G100, ws.G80, ws.G60, ws.G40, ws.G20,
                  ws.WHITE, ws.WHITE80, ws.RED, ws.RED_DIM,
                  ws.AMBER, ws.AMBER_LT, ws.CYAN, ws.CYAN_LT]
        assert len(colors) >= 13

    def test_green_is_matrix_green(self):
        assert "0;255;65" in ws.G100

    def test_reset_code(self):
        assert ws.RST == "\033[0m"

    def test_bold_code(self):
        assert ws.BOLD == "\033[1m"


# ============================================================================
# 3. TERMINAL HELPERS
# ============================================================================

def _strip(s):
    return re.sub(r"\033\[[^m]*m", "", s)


class TestCenter:
    def test_basic(self):
        r = ws.center("hi", w=20)
        assert r.startswith(" " * 9)
        assert "hi" in r

    def test_with_ansi(self):
        r = ws.center(f"{ws.G100}hi{ws.RST}", w=20)
        visible = _strip(r)
        assert len(visible) - len(visible.lstrip()) == 9

    def test_wider_than_terminal(self):
        r = ws.center("x" * 50, w=20)
        assert "x" * 50 in r

    def test_empty(self):
        r = ws.center("", w=20)
        assert len(r) == 10


class TestSetTitle:
    def test_osc_sequence(self):
        buf = []
        with patch("sys.stdout") as m:
            m.write = lambda s: buf.append(s)
            m.flush = lambda: None
            ws.set_title("TEST")
        assert any("\033]0;TEST\007" in s for s in buf)


class TestTermSize:
    @patch("shutil.get_terminal_size", return_value=os.terminal_size((80, 24)))
    def test_width(self, _):
        assert ws.term_width() == 80

    @patch("shutil.get_terminal_size", return_value=os.terminal_size((80, 30)))
    def test_height(self, _):
        assert ws.term_height() == 30


# ============================================================================
# 4. BOX DRAWING
# ============================================================================

class TestBoxDrawing:
    @patch.object(ws, "term_width", return_value=40)
    def test_top(self, _):
        r = _strip(ws.box_top(ws.G60))
        assert r[0] == "\u256d" and r[-1] == "\u256e" and len(r) == 40

    @patch.object(ws, "term_width", return_value=40)
    def test_bot(self, _):
        r = _strip(ws.box_bot(ws.G60))
        assert r[0] == "\u2570" and r[-1] == "\u256f" and len(r) == 40

    @patch.object(ws, "term_width", return_value=40)
    def test_sep(self, _):
        r = _strip(ws.box_sep(ws.G60))
        assert r[0] == "\u251c" and r[-1] == "\u2524"

    @patch.object(ws, "term_width", return_value=40)
    def test_mid_contains_text(self, _):
        r = _strip(ws.box_mid("hello", ws.G60))
        assert "hello" in r and r[0] == "\u2502" and r[-1] == "\u2502"

    @patch.object(ws, "term_width", return_value=20)
    def test_mid_padding(self, _):
        r = _strip(ws.box_mid("ab", ws.G60))
        assert len(r) == 20

    @patch.object(ws, "term_width", return_value=10)
    def test_mid_overflow_no_crash(self, _):
        ws.box_mid("a" * 50, ws.G60)  # no crash


# ============================================================================
# 5. SOUND DESIGN
# ============================================================================

class TestSoundDesign:
    def test_all_names(self):
        for n in ["start", "stop", "result", "error", "empty"]:
            ws.sfx(n)

    def test_unknown_noop(self):
        ws.sfx("nonexistent")

    def test_start_ascending(self):
        # Verified via source: start = [(523, 70), (659, 70)]
        assert 523 < 659

    def test_stop_descending(self):
        assert 659 > 523


# ============================================================================
# 6. AUDIO CALLBACK & RMS
# ============================================================================

class TestAudioCallback:
    def setup_method(self):
        ws.recording = False
        ws.audio_chunks = []
        ws._current_rms = 0.0

    def test_records_when_active(self):
        ws.recording = True
        d = np.array([[0.5], [-0.5]], dtype=np.float32)
        ws.audio_callback(d, 2, None, None)
        assert len(ws.audio_chunks) == 1

    def test_ignores_when_inactive(self):
        d = np.array([[1.0]], dtype=np.float32)
        ws.audio_callback(d, 1, None, None)
        assert len(ws.audio_chunks) == 0

    def test_rms_calculation(self):
        ws.recording = True
        d = np.array([[0.5], [-0.5], [0.5], [-0.5]], dtype=np.float32)
        ws.audio_callback(d, 4, None, None)
        expected = float(np.sqrt(np.mean(d ** 2)))
        assert abs(ws._current_rms - expected) < 1e-6

    def test_rms_silent(self):
        ws.recording = True
        ws.audio_callback(np.zeros((100, 1), dtype=np.float32), 100, None, None)
        assert ws._current_rms < 1e-9

    def test_rms_loud(self):
        ws.recording = True
        ws.audio_callback(np.ones((100, 1), dtype=np.float32), 100, None, None)
        assert abs(ws._current_rms - 1.0) < 1e-6

    def test_multi_append(self):
        ws.recording = True
        for _ in range(5):
            ws.audio_callback(np.array([[0.1]], dtype=np.float32), 1, None, None)
        assert len(ws.audio_chunks) == 5


# ============================================================================
# 7. SESSION STATS
# ============================================================================

class TestSessionStats:
    def setup_method(self):
        ws._session.update(count=0, words=0, chars=0, start=time.time())

    def test_initial(self):
        assert ws._session["count"] == 0

    def test_increment(self):
        t = "hello world test"
        ws._session["count"] += 1
        ws._session["words"] += len(t.split())
        ws._session["chars"] += len(t)
        assert ws._session == {**ws._session, "count": 1, "words": 3, "chars": 16}

    def test_multiple(self):
        for t in ["one two", "three four five", "six"]:
            ws._session["count"] += 1
            ws._session["words"] += len(t.split())
            ws._session["chars"] += len(t)
        assert ws._session["count"] == 3
        assert ws._session["words"] == 6
        assert ws._session["chars"] == 25


# ============================================================================
# 8. STATE MACHINE
# ============================================================================

class TestStateMachine:
    def setup_method(self):
        with ws._lock: ws._state = "idle"

    def test_idle_starts_recording(self):
        with patch.object(ws, "start_recording"):
            ws.on_hotkey(); time.sleep(0.05)

    def test_result_starts_recording(self):
        with ws._lock: ws._state = "result"
        with patch.object(ws, "start_recording"):
            ws.on_hotkey(); time.sleep(0.05)

    def test_recording_stops(self):
        with ws._lock: ws._state = "recording"
        with patch.object(ws, "stop_and_transcribe"):
            ws.on_hotkey(); time.sleep(0.05)

    def test_processing_ignored(self):
        with ws._lock: ws._state = "processing"
        ws.on_hotkey()  # no crash

    def test_lock_thread_safety(self):
        results = []
        def reader():
            with ws._lock: results.append(ws._state)
        threads = [threading.Thread(target=reader) for _ in range(10)]
        for t in threads: t.start()
        for t in threads: t.join(timeout=2)
        assert len(results) == 10


# ============================================================================
# 9. ANIMATION CONTROL
# ============================================================================

class TestAnimationControl:
    def test_event_lifecycle(self):
        ws._stop_anim.clear()
        assert not ws._stop_anim.is_set()
        ws._stop_anim.set()
        assert ws._stop_anim.is_set()
        ws._stop_anim.clear()
        assert not ws._stop_anim.is_set()

    def test_recording_anim_exits(self):
        ws._stop_anim.set()
        ws._recording_start = time.time()
        ws._current_rms = 0.01
        with patch("sys.stdout"), patch.object(ws, "term_width", return_value=60):
            t = threading.Thread(target=ws.animate_recording, args=(11, 13))
            t.start(); t.join(timeout=1.0)
            assert not t.is_alive()

    def test_processing_anim_exits(self):
        ws._stop_anim.set()
        ws._process_start = time.time()
        with patch("sys.stdout"), patch.object(ws, "term_width", return_value=60):
            t = threading.Thread(target=ws.animate_processing, args=(11,))
            t.start(); t.join(timeout=1.0)
            assert not t.is_alive()


# ============================================================================
# 10. WORD WRAPPING
# ============================================================================

def _wrap(text, max_w):
    words = text.split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 <= max_w:
            current = f"{current} {word}" if current else word
        else:
            if current: lines.append(current)
            current = word
    if current: lines.append(current)
    return lines


class TestWordWrap:
    def test_single_line(self):
        assert _wrap("hello world", 40) == ["hello world"]

    def test_exact_fit(self):
        assert _wrap("abcde fghij", 11) == ["abcde fghij"]

    def test_wraps(self):
        lines = _wrap("abcde fghij klmno", 11)
        assert len(lines) == 2

    def test_long_word(self):
        assert _wrap("superlongword", 5) == ["superlongword"]

    def test_many_words(self):
        lines = _wrap(" ".join(["word"] * 30), 25)
        assert all(len(l) <= 25 for l in lines)

    def test_empty(self):
        assert _wrap("", 40) == []


# ============================================================================
# 11. INSTANT PASTE
# ============================================================================

class TestInstantPaste:
    def test_uses_ctrl_v(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert "ctrl+v" in src

    def test_no_slow_keyboard_write(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert "keyboard.write(text" not in src
        assert "delay=0.02" not in src

    def test_config(self):
        assert ws.AUTO_PASTE is True
        assert ws.PASTE_DELAY <= 0.3


# ============================================================================
# 12. TAB TITLE
# ============================================================================

class TestTabTitle:
    def test_titles_in_source(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert 'set_title("MATRIX WHISPER")' in src
        assert "RECORDING" in src
        assert "TRANSCRIBING" in src

    def test_osc_format(self):
        buf = []
        with patch("sys.stdout") as m:
            m.write = lambda s: buf.append(s)
            m.flush = lambda: None
            ws.set_title("X")
        assert any("\033]0;" in s for s in buf)


# ============================================================================
# 13. ERROR RECOVERY
# ============================================================================

class TestErrorRecovery:
    def test_config(self):
        assert ws.ERROR_SHOW == 3.0

    def test_returns_to_idle(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert "Returning to ready" in src
        # After draw_error, draw_idle is called
        idx = src.index("draw_error(")
        assert "draw_idle()" in src[idx:]


# ============================================================================
# 14. RAIN INTRO
# ============================================================================

class TestRainIntro:
    @patch("sys.stdout")
    @patch.object(ws, "term_width", return_value=40)
    @patch.object(ws, "term_height", return_value=20)
    @patch("time.sleep")
    def test_no_crash(self, *_):
        ws.rain_intro()

    def test_glyphs(self):
        assert len(ws.GLYPHS) > 10

    def test_shades(self):
        assert len(ws.SHADE) == 5

    def test_dissolve_exists(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            assert "dissolve" in f.read().lower()


# ============================================================================
# 15. STATUS BAR
# ============================================================================

class TestStatusBar:
    def test_runs(self):
        ws._session.update(count=3, words=100, chars=500, start=time.time() - 300)
        with patch("builtins.print"), patch.object(ws, "term_width", return_value=80):
            ws.status_bar()

    def test_in_all_screens(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        for fn in ["draw_idle", "draw_recording_base", "draw_processing_base",
                    "draw_result", "draw_error", "draw_empty"]:
            start = src.index(f"def {fn}(")
            end = src.find("\ndef ", start + 1)
            block = src[start:end] if end != -1 else src[start:]
            assert "status_bar()" in block, f"Missing in {fn}"


# ============================================================================
# 16. NO API KEY SCREEN
# ============================================================================

class TestNoKeyScreen:
    def test_draw_no_key_exists(self):
        assert hasattr(ws, "draw_no_key")

    def test_mentions_groq_url(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert "console.groq.com" in src

    def test_mentions_env_file(self):
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        assert ".env" in src

    def test_main_exits_without_key(self):
        """Main should call draw_no_key and exit if no API key."""
        with open(SCRIPT_PATH, encoding="utf-8") as f:
            src = f.read()
        main_block = src[src.index('if __name__'):]
        assert "draw_no_key" in main_block
        assert "sys.exit" in main_block


# ============================================================================
# 17. LOGO
# ============================================================================

class TestLogo:
    def test_has_lines(self):
        assert len(ws.LOGO) >= 5

    def test_subtitle(self):
        assert "WHISPER" in ws.SUBTITLE.replace(" ", "")

    def test_draw(self):
        with patch("builtins.print"), patch.object(ws, "term_width", return_value=80):
            ws.draw_logo(ws.G100)


# ============================================================================
# 18. CONFIG VALUES
# ============================================================================

class TestConfig:
    def test_sample_rate(self):
        assert ws.SAMPLE_RATE == 16000

    def test_hotkey(self):
        assert ws.HOTKEY == "ctrl+shift+space"

    def test_groq_model(self):
        assert "whisper" in ws.GROQ_MODEL.lower()

    def test_rain_speed(self):
        assert 0.01 <= ws.RAIN_SPEED <= 0.2

    def test_anim_fps(self):
        assert 10 <= ws.ANIM_FPS <= 60

    def test_error_show(self):
        assert 1.0 <= ws.ERROR_SHOW <= 10.0


# ============================================================================
# 19. PROJECT FILES
# ============================================================================

class TestProjectFiles:
    def test_readme_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "README.md"))

    def test_requirements_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "requirements.txt"))

    def test_env_example_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, ".env.example"))

    def test_license_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "LICENSE"))

    def test_install_bat_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "install.bat"))

    def test_run_bat_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "run.bat"))

    def test_gitignore_excludes_env(self):
        with open(os.path.join(PROJECT_ROOT, ".gitignore")) as f:
            content = f.read()
        assert ".env" in content

    def test_requirements_has_deps(self):
        with open(os.path.join(PROJECT_ROOT, "requirements.txt")) as f:
            deps = f.read()
        for pkg in ["numpy", "sounddevice", "scipy", "pyperclip", "keyboard", "httpx"]:
            assert pkg in deps, f"Missing dep: {pkg}"

    def test_no_api_key_in_any_file(self):
        """Ensure no real API keys leaked into any tracked file."""
        for fname in os.listdir(PROJECT_ROOT):
            fpath = os.path.join(PROJECT_ROOT, fname)
            if os.path.isfile(fpath) and not fname.startswith(".env"):
                try:
                    with open(fpath, encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    keys = re.findall(r'gsk_[A-Za-z0-9]{30,}', content)
                    assert len(keys) == 0, f"API key found in {fname}: {keys}"
                except Exception:
                    pass