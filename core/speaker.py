"""Non-blocking, interruptible Windows TTS using pyttsx3 in a child process."""
import multiprocessing

_proc = None


def _speak_worker(text: str):
    try:
        import pyttsx3

        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception:
        pass


def stop():
    """Immediately interrupt any ongoing speech."""
    global _proc
    if _proc is not None and _proc.is_alive():
        _proc.terminate()
        _proc.join(timeout=0.2)
    _proc = None

def wait(timeout: float = 10.0):
    """Block until the current sentence has been spoken."""
    if _proc is not None:
        _proc.join(timeout)

def speak(text: str):
    global _proc
    if not text:
        return
    print(f"VoxPilot: {text}")
    stop()  # cancel previous speech if still talking
    _proc = multiprocessing.Process(target=_speak_worker, args=(text,), daemon=True)
    _proc.start()