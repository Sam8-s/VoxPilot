"""Fast local command matching (no network, no LLM).

Simple commands are handled here instantly; anything else goes to the cloud brain.
Pure Python on purpose so it can be unit-tested without a mic or a screen.
"""
import re
import urllib.parse  # add at the top of core/rules.py
from core import safety

SITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "maps": "https://maps.google.com",
    "drive": "https://drive.google.com",
    "calendar": "https://calendar.google.com",
    "whatsapp": "https://web.whatsapp.com",
}



_WAKE = re.compile(r"^(?:hey |ok |okay )?(?:vox ?pilot|vox)\b[,. ]*", re.I)

BROWSERS = {"google chrome": "chrome", "chrome": "chrome", "microsoft edge": "edge", "edge": "edge", "firefox": "firefox"}
_BROWSER_RE = re.compile(r"\s+(?:in|on|using|with|via)\s+(?:the\s+)?(google chrome|chrome|microsoft edge|edge|firefox)$")

def _plan(actions, say):
    return {"actions": actions, "say": say}

def _split_browser(t: str):
    """'open youtube in chrome' -> ('open youtube', 'chrome')"""
    m = _BROWSER_RE.search(t)
    if not m:
        return t, None
    return t[: m.start()].strip(), BROWSERS[m.group(1)]

_COMPOUND = re.compile(
    r",|\bthen\b|\band (?:open|click|type|search|play|go|press|close|scroll)\b|"
    r"search bar|\bin windows\b|\b(?:in|on) my (?:pc|computer|laptop)\b")
KNOWN_APPS = {
    "chrome", "google chrome", "edge", "microsoft edge", "firefox", "vs code", "vscode",
    "visual studio code", "notepad", "calculator", "calc", "paint", "word", "excel",
    "powerpoint", "file explorer", "explorer", "files", "settings", "terminal",
    "command prompt", "cmd", "task manager", "spotify", "whatsapp", "snipping tool",
}
_REFERENCES = {"it", "that", "this", "there", "them"}


def match_local(text: str):
    """Return a plan dict {"actions": [...], "say": "..."} or None if not a simple command."""
    t = _WAKE.sub("", text.strip()).lower().strip(" .,!?")
    t = re.sub(r"\bnode ?(?:pad|bar)\b", "notepad", t)  # common mishearings
    if not t:
        return _plan([], "Yes, I'm listening.")

    if t in {"stop", "cancel", "never mind", "nevermind"}:
        return _plan([], "Okay, cancelled.")

    # --- screen questions
    if re.search(r"\b(what'?s|what is|whats) (on|in) (my|the) screen\b|\b(describe|read) (my|the) screen\b", t):
        return _plan([{"type": "describe_screen"}], "Let me look.")
    if re.fullmatch(r"(take a |take )?screenshot", t):
        return _plan([{"type": "screenshot"}], "Screenshot saved.")

    # --- scroll
    m = re.fullmatch(r"scroll (up|down)(?: (a lot|a little|a bit|fast|slowly))?", t)
    if m:
        size = {"a lot": 1500, "fast": 1500, "a little": 200, "a bit": 200, "slowly": 200}.get(m.group(2), 500)
        return _plan([{"type": "scroll", "amount": size if m.group(1) == "up" else -size}], "")

    # --- volume
    if re.fullmatch(r"(volume up|louder|increase (the )?volume|turn (the )?volume up)", t):
        return _plan([{"type": "volume", "direction": "up"}], "")
    if re.fullmatch(r"(volume down|quieter|lower (the )?volume|decrease (the )?volume|turn (the )?volume down)", t):
        return _plan([{"type": "volume", "direction": "down"}], "")
    if re.fullmatch(r"(mute|unmute|mute (the )?volume|toggle mute)", t):
        return _plan([{"type": "volume", "direction": "mute"}], "")

    m = re.fullmatch(r"(?:(?:can|could) you |please )*(?:close|quit|exit) (?:the |this |that )?(.+?)"
                     r"(?: app| application| window)?(?: right now| now| please)*", t)
    if m and m.group(1) in safety.CLOSABLE:
        return _plan([{"type": "close_app", "name": m.group(1)}], "")

    # --- window management
    if re.fullmatch(r"snap (this |the )?(window )?(to the )?left", t):
        return _plan([{"type": "window", "op": "snap_left"}], "")
    if re.fullmatch(r"snap (this |the )?(window )?(to the )?right", t):
        return _plan([{"type": "window", "op": "snap_right"}], "")
    if re.fullmatch(r"maximi[sz]e( this| the)?( window)?", t):
        return _plan([{"type": "window", "op": "maximize"}], "")
    if re.fullmatch(r"minimi[sz]e( this| the)?( window)?", t):
        return _plan([{"type": "window", "op": "minimize"}], "")
    if re.fullmatch(r"(switch|next) window", t):
        return _plan([{"type": "window", "op": "switch"}], "")
    if re.fullmatch(r"close( this| the)?( window)?", t):
        return _plan([{"type": "window", "op": "close"}], "Closing the window.")

    m = re.fullmatch(r"(?:(?:can|could) you |please )*(?:open|launch|start) (?:the |my )?(.+?)"
                     r"(?: app| application)?(?: please| now)*", t)
    if m and m.group(1) in KNOWN_APPS:  # installed app: never search the web for it
        return _plan([{"type": "open_app", "name": m.group(1)}], f"Opening {m.group(1)}.")

    t_nb, browser = _split_browser(t)

    def web(action, say):
        if browser:
            action["browser"] = browser
        return _plan([action], say)

    # --- YouTube search (must come before the general search rule)
    m = (re.fullmatch(r"(?:search|find|play)(?: for)? (.+?) (?:on|in) youtube", t_nb)
         or re.fullmatch(r"(?:open )?youtube and (?:search|find|play)(?: for)? (.+)", t_nb))
    if m and not _COMPOUND.search(m.group(1)):
        q = m.group(1).strip()
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q)
        return web({"type": "open_url", "url": url}, f"Searching YouTube for {q}.")

    # --- search (multi-step phrases go to the LLM)
    m = re.fullmatch(r"(?:search|google)(?: for)? (.+)", t_nb)
    if m and not _COMPOUND.search(t_nb):
        q = m.group(1).strip()
        if q in _REFERENCES:
            return None
        return web({"type": "search", "query": q}, f"Searching for {q}.")

    # --- open app / site (multi-step phrases go to the LLM)
    m = re.fullmatch(r"(?:please )?(?:open|launch|start) (.+)", t_nb)
    if m and " and " not in t_nb and not _COMPOUND.search(t_nb):
        target = m.group(1).strip()
        if target in SITES:
            return web({"type": "open_url", "url": SITES[target]}, f"Opening {target}.")
        if browser or target not in KNOWN_APPS:
            return None  # a sentence, not an app name: let the model interpret it
        return _plan([{"type": "open_app", "name": target}], f"Opening {target}.")

    return None
