"""Wake word detector with live status. Needs: openwakeword sounddevice numpy"""

import threading
import time

try:
    import numpy as np
    import sounddevice as sd
    HAS_AUDIO = True
except ImportError:
    HAS_AUDIO = False

try:
    from openwakeword.model import Model
    HAS_OWW = True
except ImportError:
    HAS_OWW = False


DEFAULT_MODEL = "hey_jarvis"

_lock = threading.Lock()
_triggered = False
_status = {
    "state": "stopped",   # stopped | starting | running | error | unavailable
    "error": None,
    "model": DEFAULT_MODEL,
}


def start(model_name: str = DEFAULT_MODEL, threshold: float = 0.5) -> bool:
    if not HAS_AUDIO:
        _status["state"] = "unavailable"
        _status["error"] = "Missing: sounddevice, numpy"
        return False
    if not HAS_OWW:
        _status["state"] = "unavailable"
        _status["error"] = "Missing: openwakeword"
        return False

    with _lock:
        if _status["state"] in ("running", "starting"):
            return True

        _status["state"] = "starting"
        _status["error"] = None
        _status["model"] = model_name

        threading.Thread(
            target=_listen,
            args=(model_name, threshold),
            daemon=True,
            name="wake_word",
        ).start()
        return True


def stop():
    """Stop listening.

    Also works while the model is still loading: the old version only
    handled the "running" state, so the Cancel button did nothing and
    the listener thread kept running.
    """
    with _lock:
        if _status["state"] in ("running", "starting"):
            _status["state"] = "stopped"


def _listen(model_name: str, threshold: float):
    global _triggered

    try:
        oww = Model(wakeword_models=[model_name],
                    inference_framework="onnx")
    except Exception as e:
        with _lock:
            _status["state"] = "error"
            _status["error"] = f"Model load failed: {e}"
        return

    SAMPLE_RATE = 16000
    CHUNK = 1280

    def _cb(indata, frames, time_info, status):
        global _triggered
        try:
            audio = (indata[:, 0] * 32767).astype(np.int16)
            pred = oww.predict(audio)
            if pred.get(model_name, 0) > threshold:
                oww.reset()
                _triggered = True
        except Exception:
            pass

    try:
        stream = sd.InputStream(
            channels=1,
            samplerate=SAMPLE_RATE,
            blocksize=CHUNK,
            callback=_cb,
        )
        stream.start()
    except Exception as e:
        with _lock:
            _status["state"] = "error"
            _status["error"] = f"Microphone error: {e}"
        return

    with _lock:
        _status["state"] = "running"

    try:
        while True:
            time.sleep(0.3)
            with _lock:
                if _status["state"] != "running":
                    break
    finally:
        try:
            stream.stop()
            stream.close()
        except Exception:
            pass
        with _lock:
            if _status["state"] in ("running", "starting"):
                _status["state"] = "stopped"


def consume() -> bool:
    global _triggered
    if _triggered:
        _triggered = False
        return True
    return False


def status() -> dict:
    with _lock:
        return dict(_status)


def is_available() -> bool:
    return HAS_AUDIO and HAS_OWW


def is_running() -> bool:
    with _lock:
        return _status["state"] == "running"
