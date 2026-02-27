"""Test configuration - mock platform dependencies before importing the app."""
import sys
import os
from unittest.mock import MagicMock, patch

# Mock heavy/platform deps before any test imports whisper_stt
sys.modules.setdefault("sounddevice", MagicMock())
sys.modules.setdefault("keyboard", MagicMock())
sys.modules.setdefault("pyperclip", MagicMock())
sys.modules.setdefault("winsound", MagicMock())

# Patch os.system to suppress ANSI enable call during import
with patch("os.system"):
    # Set a dummy API key so the module loads without error
    os.environ.setdefault("GROQ_API_KEY", "gsk_test_key_for_testing_only")
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import whisper_stt  # noqa: F401