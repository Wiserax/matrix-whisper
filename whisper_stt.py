# -*- coding: utf-8 -*-
"""
MATRIX WHISPER - Voice to Text
Press Ctrl+Shift+Space to toggle recording.
Transcribes speech via Groq Whisper API and pastes instantly.

https://github.com/Wiserax/matrix-whisper
"""

import os, sys, time, tempfile, threading, random, shutil, re
import winsound
import numpy as np
import sounddevice as sd
import scipy.io.wavfile as wav
import pyperclip
import keyboard
import httpx

# -- Config ------------------------------------------------------------------
GROQ_MODEL   = "whisper-large-v3-turbo"
SAMPLE_RATE  = 16000
HOTKEY       = "ctrl+shift+space"
AUTO_PASTE   = True           # instant Ctrl+V paste
PASTE_DELAY  = 0.15           # brief delay before paste for window focus
RAIN_FRAMES  = 18
RAIN_SPEED   = 0.045
ANIM_FPS     = 20
ERROR_SHOW   = 3.0
# ----------------------------------------------------------------------------

# -- API Key Loading ---------------------------------------------------------
def _load_api_key():
    """Load Groq API key from .env file or environment variable."""
    key = os.environ.get("GROQ_API_KEY")
    if key:
        return key
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "GROQ_API_KEY":
                        return v.strip().strip('"').strip("'")
    return None

GROQ_API_KEY = _load_api_key()
# ----------------------------------------------------------------------------

os.system("")  # enable Windows ANSI

def _c(r, g, b):
    return f"\033[38;2;{r};{g};{b}m"

RST   = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"
CLR   = "\033[2J\033[H"
HIDE  = "\033[?25l"
SHOW  = "\033[?25h"

# Palette - Matrix Design System
G100      = _c(0, 255, 65)
G80       = _c(0, 204, 102)
G60       = _c(0, 143, 71)
G40       = _c(74, 138, 98)
G20       = _c(26, 77, 46)
WHITE     = _c(240, 255, 244)
WHITE80   = _c(184, 230, 200)
RED       = _c(255, 0, 60)
RED_DIM   = _c(255, 77, 109)
AMBER     = _c(255, 176, 0)
AMBER_LT  = _c(255, 209, 102)
CYAN      = _c(0, 229, 255)
CYAN_LT   = _c(102, 240, 255)

# -- State -------------------------------------------------------------------
_state           = "idle"
_lock            = threading.Lock()
_stop_anim       = threading.Event()
_recording_start = 0.0
_process_start   = 0.0
_current_rms     = 0.0
_session         = {"count": 0, "words": 0, "chars": 0, "start": time.time()}

recording    = False
audio_chunks = []
stream       = None

# -- Terminal Helpers --------------------------------------------------------
def term_width():
    return shutil.get_terminal_size((60, 24)).columns

def term_height():
    return shutil.get_terminal_size((60, 24)).lines

def center(text, w=None):
    w = w or term_width()
    vis = len(re.sub(r'\033\[[^m]*m', '', text))
    left = max(0, (w - vis) // 2)
    return " " * left + text

def set_title(title):
    sys.stdout.write(f"\033]0;{title}\007")
    sys.stdout.flush()

def goto(row, col=1):
    sys.stdout.write(f"\033[{row};{col}H")

def clear_line():
    sys.stdout.write("\033[2K")

def p(text=""):
    print(text, flush=True)

# -- Box Drawing -------------------------------------------------------------
def box_top(color=G60):
    w = term_width()
    return f"{color}\u256d{'\u2500' * (w - 2)}\u256e{RST}"

def box_bot(color=G60):
    w = term_width()
    return f"{color}\u2570{'\u2500' * (w - 2)}\u256f{RST}"

def box_sep(color=G60):
    w = term_width()
    return f"{color}\u251c{'\u2500' * (w - 2)}\u2524{RST}"

def box_mid(text, color=G60):
    w = term_width()
    vis = len(re.sub(r'\033\[[^m]*m', '', text))
    pad = w - 4 - vis
    return f"{color}\u2502{RST} {text}{RST}{' ' * max(0, pad)} {color}\u2502{RST}"

# -- Sound Design ------------------------------------------------------------
def _beep_thread(tones):
    for freq, dur in tones:
        try: winsound.Beep(freq, dur)
        except: pass

def sfx(name):
    tones = {
        "start":  [(523, 70), (659, 70)],
        "stop":   [(659, 60), (523, 60)],
        "result": [(784, 50), (784, 50), (988, 70)],
        "error":  [(220, 200)],
        "empty":  [(330, 100)],
    }
    if name in tones:
        threading.Thread(target=_beep_thread, args=(tones[name],), daemon=True).start()

# -- Matrix Rain -------------------------------------------------------------
GLYPHS = "abcdefghijklmnopqrstuvwxyz0123456789@#$%&*=+<>{}[]|~"
SHADE  = [G100, G80, G60, G40, G20]

def rain_intro():
    w = term_width()
    h = min(14, term_height() - 2)
    cols = w
    drops  = [random.randint(-10, 0) for _ in range(cols)]
    trails = [random.randint(4, 10)  for _ in range(cols)]
    buf    = [[" "] * cols for _ in range(h)]

    sys.stdout.write(HIDE)
    for frame in range(RAIN_FRAMES):
        lines = []
        for row in range(h):
            line = []
            for col in range(cols):
                dist = drops[col] - row
                if dist == 0:
                    buf[row][col] = random.choice(GLYPHS)
                    line.append(f"{BOLD}{G100}{buf[row][col]}{RST}")
                elif 0 < dist <= trails[col]:
                    idx = min(dist, len(SHADE) - 1)
                    if random.random() < 0.08:
                        buf[row][col] = random.choice(GLYPHS)
                    line.append(f"{SHADE[idx]}{buf[row][col]}{RST}")
                else:
                    line.append(" ")
            lines.append("".join(line))
        sys.stdout.write("\033[H")
        sys.stdout.write("\n".join(lines))
        sys.stdout.flush()
        for col in range(cols):
            drops[col] += 1
            if drops[col] - trails[col] > h:
                drops[col] = random.randint(-6, -1)
                trails[col] = random.randint(4, 10)
        time.sleep(RAIN_SPEED)

    # Dissolve top-to-bottom
    for fade_row in range(h):
        goto(fade_row + 1, 1)
        clear_line()
        sys.stdout.flush()
        time.sleep(0.025)
    sys.stdout.write(SHOW)

# -- Logo --------------------------------------------------------------------
LOGO = [
    "  \u2588\u2588\u2588\u2557   \u2588\u2588\u2588\u2557 \u2588\u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2557\u2588\u2588\u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2557\u2588\u2588\u2557  \u2588\u2588\u2557",
    "  \u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2588\u2588\u2551\u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2557\u255a\u2550\u2550\u2588\u2588\u2554\u2550\u2550\u255d\u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2557\u2588\u2588\u2551\u255a\u2588\u2588\u2557\u2588\u2588\u2554\u255d",
    "  \u2588\u2588\u2554\u2588\u2588\u2588\u2588\u2554\u2588\u2588\u2551\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2551   \u2588\u2588\u2551   \u2588\u2588\u2588\u2588\u2588\u2588\u2554\u255d\u2588\u2588\u2551 \u255a\u2588\u2588\u2588\u2554\u255d ",
    "  \u2588\u2588\u2551\u255a\u2588\u2588\u2554\u255d\u2588\u2588\u2551\u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2551   \u2588\u2588\u2551   \u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2557\u2588\u2588\u2551 \u2588\u2588\u2554\u2588\u2588\u2557 ",
    "  \u2588\u2588\u2551 \u255a\u2550\u255d \u2588\u2588\u2551\u2588\u2588\u2551  \u2588\u2588\u2551   \u2588\u2588\u2551   \u2588\u2588\u2551  \u2588\u2588\u2551\u2588\u2588\u2551\u2588\u2588\u2554\u255d \u2588\u2588\u2557",
    "  \u255a\u2550\u255d     \u255a\u2550\u255d\u255a\u2550\u255d  \u255a\u2550\u255d   \u255a\u2550\u255d   \u255a\u2550\u255d  \u255a\u2550\u255d\u255a\u2550\u255d\u255a\u2550\u255d  \u255a\u2550\u255d",
]
SUBTITLE = "W  H  I  S  P  E  R"

def draw_logo(color=G100):
    w = term_width()
    for ln in LOGO:
        p(center(f"{color}{ln}{RST}", w))
    p(center(f"{G60}{SUBTITLE}{RST}", w))

# -- Status Bar --------------------------------------------------------------
def status_bar():
    w = term_width()
    uptime_s = int(time.time() - _session["start"])
    m, s = divmod(uptime_s, 60)
    h, m = divmod(m, 60)
    up = f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s"
    stats = (
        f"{G40}SESSION{RST}  "
        f"{G60}{_session['count']}{RST} {G40}transcriptions{RST}  "
        f"{G60}\u00b7{RST}  "
        f"{G60}{_session['words']}{RST} {G40}words{RST}  "
        f"{G60}\u00b7{RST}  "
        f"{G40}{up}{RST}"
    )
    p(f"{G20}{'\u2500' * w}{RST}")
    p(center(stats, w))

# -- No API Key Screen -------------------------------------------------------
def draw_no_key():
    sys.stdout.write(CLR)
    w = term_width()
    p()
    draw_logo(RED_DIM)
    p()
    p(box_top(RED_DIM))
    p(box_mid(f"{RED}{BOLD}NO API KEY FOUND{RST}", RED_DIM))
    p(box_sep(RED_DIM))
    p(box_mid(f"{WHITE80}Get a free Groq API key (30 seconds):{RST}", RED_DIM))
    p(box_mid("", RED_DIM))
    p(box_mid(f"{G60}1.{RST} Go to {CYAN}https://console.groq.com/keys{RST}", RED_DIM))
    p(box_mid(f"{G60}2.{RST} Sign up or log in", RED_DIM))
    p(box_mid(f"{G60}3.{RST} Click {WHITE}Create API Key{RST}", RED_DIM))
    p(box_mid(f"{G60}4.{RST} Copy the key (starts with {G80}gsk_{RST}...)", RED_DIM))
    p(box_mid("", RED_DIM))
    p(box_sep(RED_DIM))
    p(box_mid(f"{WHITE80}Then either:{RST}", RED_DIM))
    p(box_mid(f"  {CYAN}a){RST} Create {WHITE}.env{RST} file:  {G80}GROQ_API_KEY=gsk_your_key{RST}", RED_DIM))
    p(box_mid(f"  {CYAN}b){RST} Run {WHITE}install.bat{RST} (it will ask for your key)", RED_DIM))
    p(box_mid(f"  {CYAN}c){RST} Set env var:  {G80}set GROQ_API_KEY=gsk_your_key{RST}", RED_DIM))
    p(box_bot(RED_DIM))
    p()

# -- UI Screens --------------------------------------------------------------
def draw_idle():
    set_title("MATRIX WHISPER")
    sys.stdout.write(CLR + HIDE)
    w = term_width()
    p()
    draw_logo(G100)
    p()
    p(box_top(G40))
    p(box_mid(f"{G40}HOTKEY   {CYAN}{BOLD}{HOTKEY.upper()}{RST}", G40))
    p(box_mid(f"{G40}MODEL    {G80}{GROQ_MODEL}{RST}", G40))
    p(box_mid(f"{G40}MODE     {G80}{'Instant paste' if AUTO_PASTE else 'Clipboard only'}{RST}", G40))
    p(box_mid(f"{G40}STATUS   {G100}{BOLD}\u25cf READY{RST}", G40))
    p(box_bot(G40))
    p()
    p(center(f"{G40}Press hotkey to start  {G20}\u2502  Ctrl+C to quit{RST}", w))
    p()
    status_bar()
    sys.stdout.write(SHOW)

def draw_recording_base():
    set_title("\U0001f534 RECORDING...")
    sys.stdout.write(CLR + HIDE)
    w = term_width()
    row = 1
    p(); row += 1
    draw_logo(RED_DIM); row += 7
    p(); row += 1
    p(box_top(RED_DIM)); row += 1
    timer_row = row
    p(box_mid("", RED_DIM)); row += 1
    p(box_sep(RED_DIM)); row += 1
    meter_row = row
    p(box_mid("", RED_DIM)); row += 1
    p(box_bot(RED_DIM))
    p()
    p(center(f"{G40}Press hotkey to stop{RST}", w))
    p()
    status_bar()
    sys.stdout.flush()
    return timer_row, meter_row

def draw_processing_base():
    set_title("\u231b TRANSCRIBING...")
    sys.stdout.write(CLR + HIDE)
    p()
    draw_logo(G40)
    p()
    p(box_top(AMBER))
    spinner_row = 11
    p(box_mid("", AMBER))
    p(box_bot(AMBER))
    p()
    status_bar()
    sys.stdout.flush()
    return spinner_row

def draw_result(text, latency_s=0, pasted=True):
    set_title("\u2713 MATRIX WHISPER")
    sys.stdout.write(CLR + HIDE)
    w = term_width()
    p()
    draw_logo(G100)
    p()
    word_count = len(text.split())
    char_count = len(text)
    p(box_top(G80))
    max_text = w - 8
    words = text.split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 <= max_text:
            current = f"{current} {word}" if current else word
        else:
            if current: lines.append(current)
            current = word
    if current: lines.append(current)
    for i, line in enumerate(lines):
        prefix = f"{G60}\u276f{RST} " if i == 0 else "  "
        p(box_mid(f"{prefix}{WHITE}{BOLD}{line}{RST}", G80))
    p(box_sep(G80))
    meta = f"{G40}{word_count} words \u00b7 {char_count} chars{RST}  {G20}\u2502{RST}  {G40}{latency_s:.1f}s{RST}"
    p(box_mid(meta, G80))
    p(box_sep(G80))
    action = f"{G100}\u2713 Pasted at cursor{RST}" if pasted else f"{G80}\u2713 Copied to clipboard{RST}"
    p(box_mid(action, G80))
    p(box_bot(G80))
    p()
    p(center(f"{G40}Press hotkey for next  {G20}\u2502  Ctrl+C to quit{RST}", w))
    p()
    status_bar()
    sys.stdout.write(SHOW)

def draw_error(msg):
    set_title("\u2718 MATRIX WHISPER")
    sys.stdout.write(CLR + HIDE)
    p()
    draw_logo(RED_DIM)
    p()
    p(box_top(RED_DIM))
    p(box_mid(f"{RED}{BOLD}ERROR{RST}  {WHITE80}{msg}{RST}", RED_DIM))
    p(box_sep(RED_DIM))
    p(box_mid(f"{G40}Returning to ready in {int(ERROR_SHOW)}s...{RST}", RED_DIM))
    p(box_bot(RED_DIM))
    p()
    status_bar()
    sys.stdout.write(SHOW)

def draw_empty():
    set_title("MATRIX WHISPER")
    sys.stdout.write(CLR + HIDE)
    w = term_width()
    p()
    draw_logo(G40)
    p()
    p(box_top(AMBER))
    p(box_mid(f"{AMBER}No speech detected{RST}  {G40}\u2014 try again{RST}", AMBER))
    p(box_bot(AMBER))
    p()
    p(center(f"{G40}Press hotkey to start  {G20}\u2502  Ctrl+C to quit{RST}", w))
    p()
    status_bar()
    sys.stdout.write(SHOW)

# -- Animations --------------------------------------------------------------
def animate_recording(timer_row, meter_row):
    w = term_width()
    bar_chars = "\u2591\u258f\u258e\u258d\u258c\u258b\u258a\u2588"
    while not _stop_anim.is_set():
        elapsed = time.time() - _recording_start
        mins, secs = divmod(elapsed, 60)
        timer_text = box_mid(
            f"{RED}{BOLD}\u23fa RECORDING{RST}  {WHITE80}{int(mins):02d}:{secs:04.1f}{RST}",
            RED_DIM
        )
        goto(timer_row); clear_line()
        sys.stdout.write(timer_text)
        rms = _current_rms
        db = max(-60, 20 * np.log10(rms + 1e-10))
        level = np.clip((db + 50) / 45, 0, 1)
        bar_w = min(40, w - 14)
        filled_exact = level * bar_w
        filled_full = int(filled_exact)
        frac = filled_exact - filled_full
        frac_idx = int(frac * (len(bar_chars) - 1))
        bar = ""
        for i in range(bar_w):
            if i < filled_full: bar += "\u2588"
            elif i == filled_full: bar += bar_chars[frac_idx]
            else: bar += "\u2591"
        if level < 0.5: bar_color = G100
        elif level < 0.8: bar_color = AMBER
        else: bar_color = RED
        meter_text = box_mid(f"{bar_color}{bar}{RST}  {G40}{db:+.0f}dB{RST}", RED_DIM)
        goto(meter_row); clear_line()
        sys.stdout.write(meter_text)
        sys.stdout.flush()
        _stop_anim.wait(1.0 / ANIM_FPS)

def animate_processing(spinner_row):
    frames = "\u28fe\u28fd\u28fb\u28bf\u28ff\u28df\u28ef\u28f7"
    i = 0
    while not _stop_anim.is_set():
        elapsed = time.time() - _process_start
        ch = frames[i % len(frames)]
        text = box_mid(
            f"{AMBER}{BOLD}{ch} TRANSCRIBING{RST}  {G40}via Groq \u00b7 {elapsed:.1f}s{RST}",
            AMBER
        )
        goto(spinner_row); clear_line()
        sys.stdout.write(text)
        sys.stdout.flush()
        i += 1
        _stop_anim.wait(0.08)

# -- Core Logic --------------------------------------------------------------
def audio_callback(indata, frames, time_info, status):
    global _current_rms
    if recording:
        audio_chunks.append(indata.copy())
        _current_rms = float(np.sqrt(np.mean(indata ** 2)))

def start_recording():
    global recording, audio_chunks, stream, _state, _recording_start, _current_rms
    with _lock: _state = "recording"
    audio_chunks = []
    _current_rms = 0.0
    _recording_start = time.time()
    recording = True
    stream = sd.InputStream(
        samplerate=SAMPLE_RATE, channels=1,
        dtype="float32", callback=audio_callback
    )
    stream.start()
    sfx("start")
    timer_row, meter_row = draw_recording_base()
    _stop_anim.clear()
    threading.Thread(target=animate_recording, args=(timer_row, meter_row), daemon=True).start()

def stop_and_transcribe():
    global recording, stream, _state, _process_start
    _stop_anim.set()
    recording = False
    if stream:
        stream.stop(); stream.close(); stream = None
    sfx("stop")
    if not audio_chunks:
        with _lock: _state = "idle"
        sfx("empty")
        draw_empty()
        time.sleep(2.0)
        draw_idle()
        return
    audio_data  = np.concatenate(audio_chunks, axis=0).flatten()
    audio_int16 = (audio_data * 32767).astype(np.int16)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp_path = f.name
    wav.write(tmp_path, SAMPLE_RATE, audio_int16)
    with _lock: _state = "processing"
    _process_start = time.time()
    spinner_row = draw_processing_base()
    _stop_anim.clear()
    threading.Thread(target=animate_processing, args=(spinner_row,), daemon=True).start()
    try:
        t0 = time.time()
        with open(tmp_path, "rb") as af:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                files={"file": ("audio.wav", af, "audio/wav")},
                data={"model": GROQ_MODEL, "response_format": "json"},
                timeout=30.0,
            )
            resp.raise_for_status()
            text = resp.json().get("text", "").strip()
        latency = time.time() - t0
        _stop_anim.set()
        time.sleep(0.05)
        if text:
            pyperclip.copy(text)
            pasted = False
            if AUTO_PASTE:
                time.sleep(PASTE_DELAY)
                keyboard.press_and_release("ctrl+v")
                pasted = True
            _session["count"] += 1
            _session["words"] += len(text.split())
            _session["chars"] += len(text)
            sfx("result")
            draw_result(text, latency_s=latency, pasted=pasted)
        else:
            sfx("empty")
            draw_empty()
            time.sleep(2.0)
            draw_idle()
    except httpx.HTTPStatusError as e:
        _stop_anim.set(); time.sleep(0.05)
        sfx("error")
        draw_error(f"Groq API {e.response.status_code}")
        time.sleep(ERROR_SHOW)
        draw_idle()
    except Exception as e:
        _stop_anim.set(); time.sleep(0.05)
        sfx("error")
        draw_error(str(e)[:80])
        time.sleep(ERROR_SHOW)
        draw_idle()
    finally:
        with _lock: _state = "idle"
        try: os.unlink(tmp_path)
        except: pass

def on_hotkey():
    with _lock: current = _state
    if current in ("idle", "result"):
        threading.Thread(target=start_recording, daemon=True).start()
    elif current == "recording":
        threading.Thread(target=stop_and_transcribe, daemon=True).start()

# -- Main --------------------------------------------------------------------
if __name__ == "__main__":
    set_title("MATRIX WHISPER")
    sys.stdout.write(CLR)

    if not GROQ_API_KEY:
        draw_no_key()
        sys.exit(1)

    rain_intro()
    draw_idle()
    keyboard.add_hotkey(HOTKEY, on_hotkey, suppress=True)
    try:
        keyboard.wait()
    except KeyboardInterrupt:
        _stop_anim.set()
        sys.stdout.write(f"{CLR}{SHOW}")
        set_title("MATRIX WHISPER")
        p(f"{G40}Disconnected.{RST}")
        sys.exit(0)