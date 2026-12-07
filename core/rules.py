"""Fast local command matching (no network, no LLM).

Simple commands are handled here instantly; anything else goes to the cloud brain.
Pure Python on purpose so it can be unit-tested without a mic or a screen.
"""
import re
import urllib.parse  # add at the top of core/rules.py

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

def match_local(text: str):
    """Return a plan dict {"actions": [...], "say": "..."} or None if not a simple command."""
    t = _WAKE.sub("", text.strip()).lower().strip(" .,!?")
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

    # --- search (multi-step phrases go to the LLM)
    m = re.fullmatch(r"(?:search|google)(?: for)? (.+)", t)
    if m and " then " not in t:
        q = m.group(1).strip()
        return _plan([{"type": "search", "query": q}], f"Searching for {q}.")

    # --- open app / site (multi-step phrases go to the LLM)
    m = re.fullmatch(r"(?:please )?(?:open|launch|start) (.+)", t)
    if m and " and " not in t and " then " not in t:
        target = m.group(1).strip()
        if target in SITES:
            return _plan([{"type": "open_url", "url": SITES[target]}], f"Opening {target}.")
        return _plan([{"type": "open_app", "name": target}], f"Opening {target}.")

    # --- YouTube search (opens YouTube results directly in 1 tab)
    t_nb, browser = _split_browser(t)
    m = re.fullmatch(r"(?:search|find|play)(?: for)? (.+?) (?:on|in) youtube", t_nb)
    if not m:
        m = re.fullmatch(r"(?:open )?youtube and (?:search|find|play)(?: for)? (.+)", t_nb)
    if m:
        q = m.group(1).strip()
        url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q)
        act = {"type": "open_url", "url": url}
        if browser:
            act["browser"] = browser
        return _plan([act], f"Searching YouTube for {q}.")
    return None
