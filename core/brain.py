"""Turns a spoken command into a plan: {"actions": [...], "say": "..."}.

Order: instant local rules first, then the language model (core/llm.py).
If the provider is rate-limited, simple commands keep working locally during the cooldown.
"""
import json
import time

import config
from core import llm, rules
from collections import deque

_cooldown_until = 0.0

SYSTEM_PROMPT = """You are VoxPilot, a voice assistant that controls a Windows laptop.
Convert the user's spoken command into JSON only, with this exact shape:
{"actions": [ ... ], "say": "short spoken confirmation"}

Allowed actions (use nothing else):
{"type": "close_app", "name": "notepad"}   (ALWAYS use this to close a named app; "window" close is only for "this window")
{"type": "open_app", "name": "chrome"}
{"type": "open_url", "url": "https://..."}
{"type": "search", "query": "..."}
(open_url and search also accept "browser": "chrome" | "edge" | "firefox")
{"type": "type_text", "text": "..."}
{"type": "hotkey", "keys": ["ctrl", "t"]}
{"type": "press", "key": "enter"}
{"type": "scroll", "amount": -500}      (negative = down, positive = up)
{"type": "volume", "direction": "up" | "down" | "mute"}
{"type": "window", "op": "snap_left" | "snap_right" | "maximize" | "minimize" | "switch" | "close"}
{"type": "screenshot"}
{"type": "describe_screen"}             (when the user asks what is on the screen)
{"type": "wait", "seconds": 1}
{"type": "click_target", "target": "the Sign In button"}   (finds and clicks a visible UI element on screen)

Rules:
- Speech recognition makes mistakes: "nodepad" or "node bar" means notepad, "right this" often means "write this".
- open_app "name" is only the application name. For a new file or tab in Notepad: open_app notepad, wait, hotkey ctrl+n.
- Actions run in order. After opening an app or page, add a wait of 2 to 3 seconds before typing or pressing keys.
- Key names are lowercase pyautogui names: ctrl, shift, alt, win, enter, tab, esc, up, down, left, right, f5, etc.
- Keep "say" under 12 words.
- If the request is unclear, impossible with these actions, or unsafe, return an empty actions list and put a short question or explanation in "say".
Output the JSON object and nothing else.
- If the user asks to open YouTube and search for something in one command, do NOT open youtube.com and then search separately. Instead, use a single open_url: "https://www.youtube.com/results?search_query=<url-encoded query>".
- If YouTube was JUST opened in the recent conversation and the user says "search for X" (without naming another site), search inside the current YouTube tab by pressing "/", then type_text X, then press "enter" — do NOT use the Google "search" action.
- To open an installed app (calculator, notepad, settings...) use open_app. Never search the web for it."""

_history = deque(maxlen=6)  # stores (user_command, assistant_reply_or_actions)


def _format_history() -> str:
    if not _history:
        return ""
    lines = ["Recent conversation (for context on follow-ups like 'that' or 'it'):"]
    for user_cmd, bot_summary in _history:
        lines.append(f"- User: {user_cmd} -> Assistant: {bot_summary}")
    return "\n".join(lines) + "\n\n"

def _ask_model(command: str) -> dict:
    prompt = f"{_format_history()}Current command: {command}"
    raw = llm.chat_json(SYSTEM_PROMPT, prompt)
    # Robust JSON extraction (handles extra text around JSON from Ollama)
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end != -1:
        raw = raw[start : end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("actions", []), list):
        raise ValueError("unexpected response shape")
    data.setdefault("actions", [])
    data.setdefault("say", "")
    return data


def plan(command: str) -> dict:
    global _cooldown_until

    local = rules.match_local(command)
    if local is not None:
        return local

    if time.time() < _cooldown_until:
        wait = int(_cooldown_until - time.time()) + 1
        return {"actions": [], "say": f"The model is cooling down for {wait} seconds. Simple commands still work."}

    try:
        return _ask_model(command)
    except llm.RateLimited as e:
        _cooldown_until = time.time() + e.retry
        print(f"  [rate limited: cooling down {e.retry}s]")
        return {"actions": [], "say": "I hit the free usage limit. Simple commands still work."}
    except (json.JSONDecodeError, ValueError):
        return {"actions": [], "say": "Sorry, I couldn't work out a safe action for that."}
    except Exception as e:
        print(f"  [model error: {e}]")
        return {"actions": [], "say": "I couldn't reach the model."}

def record(command: str, plan_dict: dict, outcome: str):
    """Remember what was asked, planned and what actually happened."""
    summary = (f"said {plan_dict.get('say', '')!r}; planned "
               f"{json.dumps(plan_dict.get('actions', []))[:400]}; result: {outcome}")
    _history.append((command, summary))