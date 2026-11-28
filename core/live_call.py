"""Real-time voice calling with the Gemini Live API.

Architecture
------------
Streamlit is request/response: every interaction is a script rerun. A live
voice call needs ~10 audio frames per second, so the **browser** must hold
the socket. It cannot hold the API key either, so the browser connects to
Mia's own WebSocket route (``/_mia/live_ws`` in :mod:`mia_app`) and Mia
proxies that socket to Gemini with the key attached server-side.

Ephemeral tokens are not an option here: ``auth_tokens.create`` succeeds
against a plain Gemini API key, but the Live endpoint rejects the resulting
token ("Method doesn't allow unregistered callers"), because ephemeral
tokens are a Vertex AI feature. Proxying is therefore the correct design
without a service account.

The model is ``gemini-3.1-flash-live-preview``, a ``bidiGenerateContent``
model that consumes native audio and produces audio. It cannot do one-shot
text-to-speech — that is :mod:`core.tts`.
"""

from __future__ import annotations

import os

#: Model used for live calls.
LIVE_MODEL = "gemini-3.1-flash-live-preview"

#: ``bidiGenerateContent`` is only exposed on v1beta.
API_VERSION = "v1beta"

#: Browser capture rate (mono PCM16).
INPUT_RATE = 16000
#: Model output rate (mono PCM16).
OUTPUT_RATE = 24000

DEFAULT_VOICE = "Kore"

#: How each prebuilt voice sounds.
#:
#: The live models of the 3.x family ignore the configured voice - it is
#: a known bug in ``gemini-3.1-flash-live-preview`` (the request is
#: accepted and the voice name is even validated, but the audio always
#: comes back in the same voice).  The only part that *is* applied is
#: the system instruction, so the voice is described there as well.
VOICE_PROFILES: dict[str, str] = {
    "Kore": "a young woman with a clear, warm and friendly voice",
    "Puck": "a young man with a bright, energetic voice",
    "Charon": "a calm, deep male voice",
    "Aoede": "a soft, gentle female voice",
    "Fenrir": "a confident, resonant male voice",
    "Leda": "a warm, mature female voice",
    "Orus": "a steady, low male voice",
    "Zephyr": "a light, cheerful female voice",
}

DEFAULT_INSTRUCTION = (
    "You are Mia on a live voice call. Speak naturally and conversationally, "
    "like a warm, competent person on the phone. Keep replies short — one or "
    "two sentences — unless the user asks for detail. Never read out "
    "markdown, bullet points, or emoji. If you do not catch something, ask "
    "the user to repeat it."
)


def system_instruction(voice: str = "") -> str:
    """The instruction for the live call, including the chosen voice.

    The voice is part of it because the 3.x live models ignore the
    configured speaker; the instruction is the only thing they obey.
    """
    text = DEFAULT_INSTRUCTION
    profile = VOICE_PROFILES.get(voice, "")
    if profile:
        text += f" Your voice is {profile}."
    return text


class LiveCallError(RuntimeError):
    """Raised when a call cannot be prepared."""


def api_key() -> str:
    """Resolve the Gemini API key, preferring a valid one.

    Checks ``GEMINI_API_KEY`` in the environment (loading ``.env`` first if
    needed) and falls back to the key saved in ``data/providers.json``.
    """
    from pathlib import Path

    if not os.getenv("GEMINI_API_KEY", "").strip():
        try:
            from dotenv import load_dotenv
            load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        except Exception:
            pass

    candidates = [os.getenv("GEMINI_API_KEY", "").strip()]
    try:
        from core import config
        candidates.append(
            config.load().get("providers", {})
            .get("gemini", {}).get("key", "").strip())
    except Exception:
        pass

    # Gemini API keys are longer than the truncated entries that can end up
    # in providers.json; prefer the longest non-empty candidate.
    usable = [c for c in candidates if c]
    return max(usable, key=len) if usable else ""


def is_available() -> bool:
    """True when a Gemini key is configured."""
    return bool(api_key())
