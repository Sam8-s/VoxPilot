"""Validates every action before it runs. The LLM's output is untrusted input:
only known action types with sane arguments get through, and risky ones need a yes."""
import re
from urllib.parse import urlparse

APP_NAME_RE = re.compile(r"^[\w .+\-:]{1,40}$")
KEY_RE = re.compile(r"^[a-z0-9]{1,12}$")

RISKY_HOTKEYS = {
    ("alt", "f4"),
    ("ctrl", "w"),
    ("ctrl", "shift", "w"),
    ("ctrl", "shift", "delete"),
    ("ctrl", "alt", "delete"),
    ("win", "l"),
}
VOLUME_DIRS = {"up", "down", "mute"}
WINDOW_OPS = {"snap_left", "snap_right", "maximize", "minimize", "switch", "close"}


def validate(action):
    """Return (True, cleaned_action) or (False, reason)."""
    if not isinstance(action, dict):
        return False, "action is not an object"
    t = action.get("type")

    if t == "open_app":
        name = action.get("name")
        if not isinstance(name, str) or not APP_NAME_RE.match(name.strip()):
            return False, "bad app name"
        return True, {"type": t, "name": name.strip()}

    if t == "open_url":
        url = action.get("url")
        p = urlparse(url) if isinstance(url, str) else None
        if not p or p.scheme not in ("http", "https") or not p.netloc:
            return False, "bad url"
        return True, {"type": t, "url": url}

    if t == "search":
        q = action.get("query")
        if not isinstance(q, str) or not (1 <= len(q.strip()) <= 200):
            return False, "bad query"
        return True, {"type": t, "query": q.strip()}

    if t == "type_text":
        s = action.get("text")
        if not isinstance(s, str) or not (1 <= len(s) <= 500):
            return False, "bad text"
        return True, {"type": t, "text": s}

    if t == "hotkey":
        keys = action.get("keys")
        if not isinstance(keys, list) or not (1 <= len(keys) <= 4):
            return False, "bad hotkey"
        keys = [str(k).lower().strip() for k in keys]
        if not all(KEY_RE.match(k) for k in keys):
            return False, "bad key name"
        return True, {"type": t, "keys": keys}

    if t == "press":
        k = str(action.get("key", "")).lower().strip()
        if not KEY_RE.match(k):
            return False, "bad key name"
        return True, {"type": t, "key": k}

    if t == "scroll":
        try:
            amt = int(action.get("amount"))
        except (TypeError, ValueError):
            return False, "bad scroll amount"
        return True, {"type": t, "amount": max(-3000, min(3000, amt))}

    if t == "volume":
        d = action.get("direction")
        if d not in VOLUME_DIRS:
            return False, "bad volume direction"
        return True, {"type": t, "direction": d}

    if t == "window":
        op = action.get("op")
        if op not in WINDOW_OPS:
            return False, "bad window op"
        return True, {"type": t, "op": op}

    if t in ("screenshot", "describe_screen"):
        return True, {"type": t}

    if t == "wait":
        try:
            sec = float(action.get("seconds", 1))
        except (TypeError, ValueError):
            return False, "bad wait"
        return True, {"type": t, "seconds": max(0.0, min(5.0, sec))}

    if t == "click_target":
        target = action.get("target")
        if not isinstance(target, str) or not (1 <= len(target.strip()) <= 120):
            return False, "bad click target"
        return True, {"type": t, "target": target.strip()}

    return False, f"unknown action type: {t}"


def risk_reason(action):
    """Return a short spoken warning if the action needs confirmation, else None."""
    if action["type"] == "hotkey" and tuple(action["keys"]) in RISKY_HOTKEYS:
        return f"This will press {' plus '.join(action['keys'])}."
    if action["type"] == "window" and action["op"] == "close":
        return "This will close the current window. Unsaved work may be lost."
    return None
