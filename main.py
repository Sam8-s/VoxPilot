"""VoxPilot: voice -> local Whisper -> plan (Gemini free tier or local Ollama) -> safe actions -> spoken reply.

Run:  python main.py
Stop: say "exit", type "exit", or slam the mouse into any screen corner (emergency stop).
"""
import ctypes
import sys

import pyautogui

import config
from actions import dispatcher
from core import brain, listener, speaker

pyautogui.FAILSAFE = True   # mouse into a corner = emergency stop
pyautogui.PAUSE = 0.25

try:  # make screen coordinates correct on scaled laptop displays
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass


def confirm(reason: str) -> bool:
    speaker.speak(reason + " Say yes by typing y.")
    return input("  Confirm? (y/n): ").strip().lower() == "y"


def get_command() -> str:
    typed = input("\nPress Enter to speak, or type a command: ").strip()
    if typed:
        return typed
    audio = listener.record()
    print("  Transcribing...")
    return listener.transcribe(audio)


def main():
    problem = config.provider_problem()
    if problem:
        print(problem)
        sys.exit(1)
    speaker.speak("VoxPilot is ready.")
    while True:
        try:
            command = get_command()
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"  input error: {e}")
            continue
        if not command:
            print("  (didn't catch anything)")
            continue
        print(f"You: {command}")
        if command.lower().strip(" .!") in {"exit", "quit", "goodbye", "stop voxpilot"}:
            break

        plan = brain.plan(command)
        if plan.get("say"):
            speaker.speak(plan["say"])
        try:
            dispatcher.run(plan, confirm, speaker.speak)
        except pyautogui.FailSafeException:
            speaker.speak("Emergency stop.")
    speaker.speak("Goodbye.")


if __name__ == "__main__":
    main()
