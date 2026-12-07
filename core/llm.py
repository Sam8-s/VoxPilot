"""The only file that talks to a language model. Two free providers:

  gemini : Google's free tier (cloud, needs a free API key, no billing)
  ollama : local models on your laptop (no key, no limits, works offline)

Switch with VOXPILOT_PROVIDER in .env. The rest of VoxPilot doesn't care which one is used.
"""
import base64

import requests

import config
from core import ratelimit


class RateLimited(Exception):
    def __init__(self, retry: int = 60):
        super().__init__(f"rate limited, retry in {retry}s")
        self.retry = retry


# ----------------------------------------------------------------- Gemini
_gemini_client = None


def _gemini():
    global _gemini_client
    if _gemini_client is None:
        from google import genai

        _gemini_client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _gemini_client


def _gemini_call(contents, system=None, as_json=False, temperature=0.0) -> str:
    from google.genai import types

    cfg = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json" if as_json else None,
        temperature=temperature,
    )
    try:
        resp = _gemini().models.generate_content(model=config.GEMINI_MODEL, contents=contents, config=cfg)
    except Exception as e:
        if ratelimit.looks_rate_limited(e):
            raise RateLimited(ratelimit.retry_seconds(e)) from e
        raise
    return (resp.text or "").strip()


# ----------------------------------------------------------------- Ollama
def _ollama_chat(model, messages, as_json=False) -> str:
    payload = {"model": model, "messages": messages, "stream": False, "options": {"temperature": 0}}
    if as_json:
        payload["format"] = "json"
    try:
        r = requests.post(f"{config.OLLAMA_URL}/api/chat", json=payload, timeout=300)
        r.raise_for_status()
    except requests.ConnectionError as e:
        raise RuntimeError("Ollama isn't running. Start the Ollama app, then try again.") from e
    except requests.HTTPError as e:
        raise RuntimeError(f"Ollama error: {r.text[:200]} (did you run 'ollama pull {model}'?)") from e
    return r.json()["message"]["content"].strip()


# ----------------------------------------------------------------- public API
def chat_json(system: str, user: str) -> str:
    """Return the model's raw JSON text for a command."""
    if config.PROVIDER == "ollama":
        return _ollama_chat(
            config.OLLAMA_TEXT_MODEL,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            as_json=True,
        )
    return _gemini_call(user, system=system, as_json=True)


def describe_image(prompt: str, jpeg_bytes: bytes) -> str:
    """Ask a vision model about an image."""
    if config.PROVIDER == "ollama":
        b64 = base64.b64encode(jpeg_bytes).decode()
        return _ollama_chat(
            config.OLLAMA_VISION_MODEL,
            [{"role": "user", "content": prompt, "images": [b64]}],
        )
    from google.genai import types

    part = types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg")
    return _gemini_call([part, prompt], temperature=0.2)
