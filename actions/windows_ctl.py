"""Window management using Windows shortcuts."""
import pyautogui

_KEYS = {
    "snap_left": ("win", "left"),
    "snap_right": ("win", "right"),
    "maximize": ("win", "up"),
    "minimize": ("win", "down"),
    "switch": ("alt", "tab"),
    "close": ("alt", "f4"),
}


def window(op: str) -> str:
    pyautogui.hotkey(*_KEYS[op])
    return ""
