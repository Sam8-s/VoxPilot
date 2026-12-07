"""Launching apps and pages on Windows."""
import subprocess
import urllib.parse
import webbrowser
import time
import pygetwindow as gw

# Spoken name -> something Windows' `start` understands
ALIASES = {
    "chrome": "chrome", "google chrome": "chrome",
    "edge": "msedge", "microsoft edge": "msedge",
    "firefox": "firefox",
    "vs code": "code", "vscode": "code", "visual studio code": "code", "code": "code",
    "notepad": "notepad",
    "calculator": "calc", "calc": "calc",
    "paint": "mspaint",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt",
    "file explorer": "explorer", "explorer": "explorer", "files": "explorer",
    "settings": "ms-settings:",
    "terminal": "wt", "command prompt": "cmd", "cmd": "cmd",
    "task manager": "taskmgr",
    "spotify": "spotify", "whatsapp": "whatsapp:", "snipping tool": "snippingtool",
}

def _wait_for_new_window(before_titles: set, timeout: float = 5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        current = [w for w in gw.getAllWindows() if w.title and w.title not in before_titles]
        if current:
            try:
                current[0].activate()
            except Exception:
                pass
            return True
        time.sleep(0.2)
    return False

def open_app(name: str) -> str:
    target = ALIASES.get(name.lower().strip(), name.strip())
    before = set(gw.getAllTitles())
    subprocess.Popen(f'start "" "{target}"', shell=True)
    _wait_for_new_window(before, timeout=5.0)
    return ""


def open_url(url: str) -> str:
    webbrowser.open(url)
    return ""


def search(query: str) -> str:
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(query))
    return ""
