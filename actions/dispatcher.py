"""Runs a validated plan, one action at a time."""
import config
from core import safety
from actions import apps, keyboard_mouse, system, windows_ctl

HANDLERS = {
    "open_app": lambda a: apps.open_app(a["name"]),
    "open_url": lambda a: apps.open_url(a["url"], a.get("browser")),
    "search": lambda a: apps.search(a["query"], a.get("browser")),
    "type_text": lambda a: keyboard_mouse.type_text(a["text"]),
    "hotkey": lambda a: keyboard_mouse.hotkey(a["keys"]),
    "press": lambda a: keyboard_mouse.press(a["key"]),
    "scroll": lambda a: keyboard_mouse.scroll(a["amount"]),
    "volume": lambda a: system.volume(a["direction"]),
    "window": lambda a: windows_ctl.window(a["op"]),
    "screenshot": lambda a: system.screenshot(),
    "describe_screen": lambda a: system.describe_screen(a.get("question")),
    "wait": lambda a: system.wait(a["seconds"]),
    "click_target": lambda a: keyboard_mouse.click_target(a["target"]),
    "close_app": lambda a: windows_ctl.close_app(a["name"]),
}


def run(plan: dict, confirm, speak):
    """Run steps in order, stopping at the first problem. Returns the outcome as text."""
    actions = plan.get("actions", [])
    checked = [safety.validate(a) for a in actions]
    if len(actions) > config.MAX_ACTIONS_PER_COMMAND or not all(ok for ok, _ in checked):
        print(f"  rejected plan: {actions} -> {[r for ok, r in checked if not ok]}")
        speak("I couldn't run that plan safely, so I did nothing.")
        return "rejected, nothing ran"
    for i, (_, result) in enumerate(checked):
        step = f"step {i + 1} ({result['type']})"
        reason = safety.risk_reason(result)
        if reason and not confirm(reason):
            speak("Okay, I stopped there.")
            return f"user declined {step}"
        try:
            output = HANDLERS[result["type"]](result)
        except Exception as e:
            if type(e).__name__ == "FailSafeException":
                raise  # emergency stop must not be treated as an ordinary failure
            print(f"  action failed: {result} -> {e}")
            speak("That step failed, so I stopped.")
            return f"failed at {step}: {e}"
        if output is False:  # open_app saw no new window
            needs_focus = {"type_text", "press", "hotkey", "click_target", "window"}
            if any(a["type"] in needs_focus for _, a in checked[i + 1:]):
                speak("I couldn't confirm the app opened, so I stopped.")
                return f"no new window at {step}"
        elif output:
            speak(output)
    return "all steps ran"
