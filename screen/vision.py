"""'What's on my screen?' via the configured vision model."""
from core import llm
from screen import capture
import json

PROMPT = (
    "Describe what is on this laptop screen in two or three short sentences that sound natural "
    "when read aloud. Mention the main app and what the user seems to be doing."
)

LOCATE_PROMPT = (
    "Find the UI element described as: '{target}'. "
    "Return JSON ONLY with normalized coordinates from 0 to 1000: "
    '{{"found": true, "x": 500, "y": 300}} or {{"found": false}}.'
)

def describe_screen(question: str = None) -> str:
    prompt = f"Answer briefly, for reading aloud: {question}" if question else PROMPT
    return llm.describe_image(prompt, capture.to_jpeg_bytes(capture.grab()))

def find_element(target: str):
    raw = llm.describe_image(LOCATE_PROMPT.format(target=target), capture.to_jpeg_bytes(capture.grab()))
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    data = json.loads(raw[start : end + 1])
    if not data.get("found"):
        return None
    return float(data["x"]), float(data["y"])