"""Runs a validated plan, one action at a time."""
import config
from core import safety
from actions import apps, keyboard_mouse, system, windows_ctl

HANDLERS = {
    "open_app": lambda a: apps.open_app(a["name"]),
    "open_url": lambda a: apps.open_url(a["url"]),
    "search": lambda a: apps.search(a["query"]),
    "type_text": lambda a: keyboard_mouse.type_text(a["text"]),
    "hotkey": lambda a: keyboard_mouse.hotkey(a["keys"]),
    "press": lambda a: keyboard_mouse.press(a["key"]),
    "scroll": lambda a: keyboard_mouse.scroll(a["amount"]),
    "volume": lambda a: system.volume(a["direction"]),
    "window": lambda a: windows_ctl.window(a["op"]),
    "screenshot": lambda a: system.screenshot(),
    "describe_screen": lambda a: system.describe_screen(),
    "wait": lambda a: system.wait(a["seconds"]),
    "click_target": lambda a: keyboard_mouse.click_target(a["target"]),
}


def run(plan: dict, confirm, speak):
    """confirm(reason) -> bool asks the user; speak(text) says something aloud."""
    for raw in plan.get("actions", [])[: config.MAX_ACTIONS_PER_COMMAND]:
        ok, result = safety.validate(raw)
        if not ok:
            print(f"  skipped invalid action ({result}): {raw}")
            continue
        reason = safety.risk_reason(result)
        if reason and not confirm(reason):
            speak("Okay, I won't do that.")
            continue
        try:
            output = HANDLERS[result["type"]](result)
        except Exception as e:
            print(f"  action failed: {result} -> {e}")
            speak("That action failed.")
            continue
        if output:
            speak(output)
