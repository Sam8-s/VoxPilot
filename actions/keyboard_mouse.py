"""Typing, hotkeys and scrolling."""
import pyautogui
import pyperclip
from screen import vision

def type_text(text: str) -> str:
    if text.isascii():
        pyautogui.write(text, interval=0.02)
    else:  # pyautogui can't type non-ASCII characters, so paste instead
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
    return ""


def hotkey(keys) -> str:
    pyautogui.hotkey(*keys)
    return ""


def press(key: str) -> str:
    pyautogui.press(key)
    return ""


def scroll(amount: int) -> str:
    pyautogui.scroll(amount)
    return ""

def click_target(target: str) -> str:
    coords = vision.find_element(target)
    if not coords:
        raise RuntimeError(f"couldn't find {target} on the screen")
    sw, sh = pyautogui.size()
    px = int((coords[0] / 1000.0) * sw)
    py = int((coords[1] / 1000.0) * sh)
    pyautogui.click(px, py)
    return ""
