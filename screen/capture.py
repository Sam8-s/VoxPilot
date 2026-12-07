"""Screenshots."""
import io
import os
import time

import pyautogui

import config


def grab():
    return pyautogui.screenshot()


def save_screenshot() -> str:
    os.makedirs(config.SCREENSHOT_DIR, exist_ok=True)
    path = os.path.join(config.SCREENSHOT_DIR, f"screen_{int(time.time())}.png")
    grab().save(path)
    return path


def to_jpeg_bytes(img, max_side: int = 1280) -> bytes:
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    return buf.getvalue()
