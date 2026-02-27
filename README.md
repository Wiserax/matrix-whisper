<div align="center">

```
  ███╗   ███╗ ████████╗ ████████╗██████╗ ██╗██╗  ██╗
  ████╗ ████╗╚══██╔══╝ ╚══██╔══╝██╔══██╗██║╚██╗██╔╝
  ██╔████╔██║   ██║       ██║   ██████╔╝██║ ╚███╔╝
  ██║╚██╔╝██║   ██║       ██║   ██╔══██╗██║ ██╔██╗
  ██║ ╚═╝ ██║   ██║       ██║   ██║  ██║██║██╔╝ ██╗
  ╚═╝     ╚═╝   ╚═╝       ╚═╝   ╚═╝  ╚═╝╚═╝╚═╝  ╚═╝
              W  H  I  S  P  E  R
```

**Voice-to-text for your terminal. Speak → Transcribe → Paste. Instantly.**

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-00FF41?style=flat-square&logo=python&logoColor=00FF41)](https://python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-00FF41?style=flat-square)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-91%20passed-00FF41?style=flat-square)](#testing)

</div>

---

## What It Does

Press **Ctrl+Shift+Space** → speak → release → your words appear instantly wherever your cursor is. That's it.

- 🎙️ **Real-time recording** with live audio level meter
- ⚡ **Instant paste** via clipboard (no slow character-by-character typing)
- 🧠 **Groq Whisper** — fast, accurate, free-tier transcription
- 🖥️ **Matrix TUI** — animated rain intro, color-coded states, session stats
- 🔊 **Audio feedback** — distinct tones for start/stop/result/error

## Quick Start

### 1. Clone

```bash
git clone https://github.com/Wiserax/matrix-whisper.git
cd matrix-whisper
```

### 2. Get a Groq API Key (free, 30 seconds)

1. Go to **[console.groq.com/keys](https://console.groq.com/keys)**
2. Sign up or log in
3. Click **Create API Key**
4. Copy the key (starts with `gsk_...`)

### 3. Install

**Option A — One-click** (recommended):
```
install.bat
```
It handles everything: dependencies, API key setup, and optional terminal theme.

**Option B — Manual:**
```bash
pip install -r requirements.txt
```
Create a `.env` file:
```
GROQ_API_KEY=gsk_your_key_here
```

### 4. Run

```
run.bat
```
Or:
```bash
python whisper_stt.py
```

---

## How It Works

```
┌─────────────────────────────────────────────────┐
│                                                   │
│   IDLE ──→ RECORDING ──→ PROCESSING ──→ RESULT   │
│    ↑                                      │       │
│    └──────────────────────────────────────┘       │
│                                                   │
└─────────────────────────────────────────────────┘
```

| State | What happens |
|-------|-------------|
| **IDLE** | Waiting for hotkey. Green logo, session stats visible. |
| **RECORDING** | Microphone active. Live timer + audio level meter. Red UI. |
| **PROCESSING** | Audio sent to Groq Whisper API. Spinner with elapsed time. |
| **RESULT** | Transcribed text shown, word count + latency. Auto-pasted. |

## Hotkeys

| Shortcut | Action |
|----------|--------|
| `Ctrl+Shift+Space` | Start / stop recording |
| `Ctrl+C` | Quit |

## Configuration

Edit the top of `whisper_stt.py`:

```python
GROQ_MODEL   = "whisper-large-v3-turbo"  # Groq model
SAMPLE_RATE  = 16000                      # Audio sample rate
HOTKEY       = "ctrl+shift+space"         # Toggle recording
AUTO_PASTE   = True                       # Paste via Ctrl+V after transcription
PASTE_DELAY  = 0.15                       # Delay before pasting (seconds)
```

## Terminal Theme (Optional)

Matrix Whisper comes with a matching **Windows Terminal** color scheme:

- Near-black background (`#0D0208`) with warm CRT undertone
- Iconic Matrix green (`#00FF41`) foreground
- 16 ANSI colors, all WCAG AA+ accessible
- Acrylic transparency

Install it during `install.bat`, or manually:
```powershell
powershell -ExecutionPolicy Bypass -File terminal\install-theme.ps1
```

The full theme JSON is in `terminal/matrix-theme.json`.

### Recommended Font

**[JetBrainsMono Nerd Font](https://www.nerdfonts.com/font-downloads)** — coding ligatures, Powerline glyphs, excellent readability.

Download → Install → Set in Windows Terminal settings.

## Testing

```bash
python -m pytest tests/ -v
```

```
tests/test_whisper.py   91 passed in 0.6s
```

Coverage: config loading, color palette, terminal helpers, box drawing, sound design,
audio callback, RMS calculation, session stats, state machine, animations,
word wrapping, instant paste, tab titles, error recovery, rain intro, status bar,
no-key screen, logo, config values, project file integrity, API key leak detection.

## Requirements

- **Windows 10/11** (uses `winsound`, `keyboard` with Windows hooks)
- **Python 3.9+**
- **Microphone**
- **Groq API key** (free tier: 7,200 requests/day)

### Python Dependencies

| Package | Purpose |
|---------|---------|
| `numpy` | Audio processing |
| `sounddevice` | Microphone capture |
| `scipy` | WAV file writing |
| `pyperclip` | Clipboard access |
| `keyboard` | Global hotkey + paste simulation |
| `httpx` | Groq API calls |

## Troubleshooting

| Problem | Fix |
|---------|-----|
| "No API key found" | Create `.env` with `GROQ_API_KEY=gsk_...` or run `install.bat` |
| Python not found | Install from [python.org](https://python.org), check "Add to PATH" |
| No audio input | Check Windows sound settings → Input device |
| `keyboard` permission error | Run as Administrator (needed for global hotkeys) |
| Paste not working | Make sure target app is focused before recording |
| Slow first transcription | Groq cold start — subsequent ones are faster |

## Project Structure

```
matrix-whisper/
├── whisper_stt.py          # Main application
├── install.bat             # One-click setup
├── run.bat                 # One-click run
├── requirements.txt        # Python dependencies
├── .env.example            # API key template
├── .gitignore
├── LICENSE
├── README.md
├── terminal/
│   ├── matrix-theme.json   # Windows Terminal color scheme
│   └── install-theme.ps1   # Auto-install theme
└── tests/
    ├── conftest.py         # Test fixtures
    └── test_whisper.py     # Full test suite (91 tests)
```

## License

[MIT](LICENSE) — do whatever you want with it.

---

<div align="center">

*Built with 🟢 by [@wiserax](https://github.com/Wiserax)*

</div>