"""Volume, screenshots, waiting."""
import time

import pyautogui

from screen import capture, vision


def volume(direction: str) -> str:
    if direction == "mute":
        pyautogui.press("volumemute")
    else:
        pyautogui.press("volumeup" if direction == "up" else "volumedown", presses=5)  # ~2% per press
    return ""


def screenshot() -> str:
    path = capture.save_screenshot()
    print(f"  saved {path}")
    return ""


def describe_screen(question: str = None) -> str:
    return vision.describe_screen(question)


def wait(seconds: float) -> str:
    time.sleep(seconds)
    return ""
