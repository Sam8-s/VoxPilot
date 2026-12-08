"""Window management."""
import ctypes
import os
import time
from ctypes import wintypes

import pyautogui

from core import safety

_KEYS = {
    "snap_left": ("win", "left"),
    "snap_right": ("win", "right"),
    "maximize": ("win", "up"),
    "minimize": ("win", "down"),
    "switch": ("alt", "tab"),
    "close": ("alt", "f4"),
}


def _windows_of(exe: str):
    """Visible, titled top-level windows owned by the given process name."""
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = []

    def visit(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or not user32.GetWindowTextLengthW(hwnd):
            return True
        if exe.startswith("title:"):  # Store apps share one host process: match the title
            cloaked = ctypes.c_int(0)  # skip hidden background windows
            ctypes.windll.dwmapi.DwmGetWindowAttribute(
                wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            if title.value == exe[6:] and not cloaked.value:
                found.append(hwnd)
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel32.OpenProcess(0x1000, False, pid.value)
        if handle:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                if os.path.basename(buf.value).lower() == exe:
                    found.append(hwnd)
            kernel32.CloseHandle(handle)
        return True

    user32.EnumWindows(callback_type(visit), 0)
    return found


def close_app(name: str) -> str:
    exe = safety.CLOSABLE[name]
    targets = _windows_of(exe)
    if not targets:
        return f"{name} isn't open."
    for hwnd in targets:
        ctypes.windll.user32.PostMessageW(wintypes.HWND(hwnd), 0x0010, 0, 0)  # WM_CLOSE
    for _ in range(15):
        time.sleep(0.2)
        if not _windows_of(exe):
            return f"Closed {name}."
    raise RuntimeError(f"{name} is still open; it may be asking you to save")


def window(op: str) -> str:
    pyautogui.hotkey(*_KEYS[op])
    return ""