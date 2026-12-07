"""Central settings. Everything provider-specific lives in core/llm.py."""
import os

from dotenv import load_dotenv

load_dotenv()

PROVIDER = os.getenv("VOXPILOT_PROVIDER", "gemini").strip().lower()  # "gemini" or "ollama"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("VOXPILOT_GEMINI_MODEL", "gemini-2.5-flash")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_TEXT_MODEL = os.getenv("VOXPILOT_OLLAMA_TEXT_MODEL", "qwen2.5:7b")
OLLAMA_VISION_MODEL = os.getenv("VOXPILOT_OLLAMA_VISION_MODEL", "qwen2.5vl:3b")

WHISPER_MODEL = os.getenv("VOXPILOT_WHISPER", "base.en")

SAMPLE_RATE = 16000
MAX_ACTIONS_PER_COMMAND = 8
SCREENSHOT_DIR = "screenshots"


def provider_problem():
    """Return a human-readable problem with the provider setup, or None if fine."""
    if PROVIDER == "gemini" and not GEMINI_API_KEY:
        return "VOXPILOT_PROVIDER=gemini but GEMINI_API_KEY is empty. Add your free key to .env (or switch to ollama)."
    if PROVIDER not in ("gemini", "ollama"):
        return f"Unknown VOXPILOT_PROVIDER '{PROVIDER}'. Use 'gemini' or 'ollama'."
    return None
