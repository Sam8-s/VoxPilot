"""Microphone capture + local speech-to-text (faster-whisper, free and offline).
The first run downloads the Whisper model once (about 150 MB for base.en)."""
import numpy as np
import sounddevice as sd
import time

import config

_model = None

def record_until_silence(
    silence_secs: float = 1.2,
    threshold: float = 0.012,
    max_secs: float = 15.0,
    on_level=None,
) -> np.ndarray:
    """Starts recording and automatically stops after `silence_secs` of quiet once speech begins."""
    frames = []
    heard_speech = False
    last_voice_time = time.time()
    start_time = time.time()
    done = False

    def callback(indata, frame_count, time_info, status):
        nonlocal heard_speech, last_voice_time, done
        frames.append(indata.copy())
        rms = float(np.sqrt(np.mean(indata ** 2)))
        if on_level:
            on_level(rms)
        now = time.time()
        if rms >= threshold:
            heard_speech = True
            last_voice_time = now
        elif heard_speech and (now - last_voice_time) >= silence_secs:
            done = True
        if (now - start_time) >= max_secs:
            done = True

    with sd.InputStream(samplerate=config.SAMPLE_RATE, channels=1, dtype="float32", callback=callback):
        while not done:
            time.sleep(0.05)

    return np.concatenate(frames).flatten() if frames else np.zeros(0, dtype="float32")

def _whisper():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        print(f"  Loading speech model '{config.WHISPER_MODEL}' (first time downloads it)...")
        _model = WhisperModel(config.WHISPER_MODEL, compute_type="int8")
    return _model


def record() -> np.ndarray:
    """Press Enter to start, Enter again to stop."""
    frames = []

    def callback(indata, frame_count, time_info, status):
        frames.append(indata.copy())

    with sd.InputStream(samplerate=config.SAMPLE_RATE, channels=1, dtype="float32", callback=callback):
        input("  Listening... press Enter when done. ")
    if not frames:
        return np.zeros(0, dtype="float32")
    return np.concatenate(frames).flatten()


def transcribe(audio: np.ndarray) -> str:
    # Skip clips that are too short or basically silent (avoids hallucinated text)
    if len(audio) < config.SAMPLE_RATE * 0.4 or float(np.sqrt(np.mean(audio ** 2))) < 0.003:
        return ""
    segments, _ = _whisper().transcribe(audio.astype("float32"), language="en", vad_filter=True,
                                      initial_prompt="Open Notepad, write, new tab, close window, Chrome, YouTube.")
    return " ".join(s.text.strip() for s in segments).strip()
