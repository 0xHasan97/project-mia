"""Text-to-speech via Google's cloud Gemini TTS model.

Mia never uses a local/offline speech model — everything goes through the
Gemini API.

Model choice
------------
The **Live Call** mode uses ``gemini-3.1-flash-live-preview`` (see
:mod:`core.live_call`). That model is a *native audio* model: it answers
a bidirectional audio stream and rejects every text-in turn, so it
cannot be used to speak a message that was typed.

One-shot speech therefore uses the dedicated cloud TTS model
``gemini-2.5-flash-preview-tts`` (a plain ``generateContent`` call with
``response_modalities=["AUDIO"]``). It returns raw PCM, which this
module wraps into a WAV container the browser can play directly.
"""

from __future__ import annotations

import asyncio
import io
import os
import wave

#: Cloud model used for one-shot speech synthesis.
TTS_MODEL = "gemini-2.5-flash-preview-tts"

#: Kept for callers that know the live model by this name.
LIVE_MODEL = TTS_MODEL

#: The Gemini API surface used for synthesis.
API_VERSION = "v1beta"

#: Gemini prebuilt voices exposed in the UI: (label, voice_name).
VOICES: dict[str, str] = {
    "Kore (US F)": "Kore",
    "Puck (US M)": "Puck",
    "Charon (US M)": "Charon",
    "Aoede (US F)": "Aoede",
    "Fenrir (US M)": "Fenrir",
    "Leda (US F)": "Leda",
    "Orus (US M)": "Orus",
    "Zephyr (US F)": "Zephyr",
}

DEFAULT_VOICE = "Kore"

#: Small cache of synthesised clips: the free tier allows only a handful
#: of speech requests per minute (and ten per day), so the same preview
#: must not be paid for twice.
_CACHE: dict = {}
_CACHE_MAX = 24

#: Instruction that keeps the model reading the text instead of replying.
#: Without it the model sometimes answers with text ("Hello there." is
#: treated as a question) and the API rejects the turn with
#: "Model tried to generate text, but it should only generate audio".
_SPEAK_INSTRUCTION = "Speak this message aloud: "


class TTSError(RuntimeError):
    """Raised when speech synthesis cannot be performed."""


def _api_key() -> str:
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

    usable = [c for c in candidates if c]
    return max(usable, key=len) if usable else ""


def _retry_delay(message: str, default: float = 8.0) -> float:
    """Seconds to wait after a 429, taken from the API's own hint.

    Returns 0 when the limit is far away (the daily quota) - waiting
    hours in a request thread is never the right answer.
    """
    import re

    for pattern in (r"retryDelay:\s*([0-9.]+)s", r"retry in ([0-9.]+) second"):
        match = re.search(pattern, message)
        if match:
            try:
                return max(0.0, float(match.group(1)))
            except ValueError:
                pass
    return default


def _quota_message(message: str) -> str:
    """A short, human explanation for a quota error."""
    if "RESOURCE_EXHAUSTED" not in message:
        return ""
    if "per day" in message:
        return ("The free tier allows only 10 speech requests per day and "
                "they are used up. Speech works again after the daily "
                "reset.")
    return ("The free tier allows only 3 speech requests per minute. "
            "Wait a few seconds and try again.")


def _resolve_voice(voice: str | None) -> str:
    """Accept a label ('Kore (US F)'), a raw name ('Kore'), or None."""
    if not voice:
        return DEFAULT_VOICE
    if voice in VOICES:
        return VOICES[voice]
    for raw in VOICES.values():
        if voice.lower() == raw.lower():
            return raw
    return DEFAULT_VOICE


def pcm_to_wav(pcm: bytes, rate: int = 24000) -> bytes:
    """Wrap 16-bit mono little-endian PCM in a WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


async def _synthesize_async(text: str, voice: str,
                            model: str, timeout: float) -> tuple[bytes, int]:
    key = _api_key()
    if not key:
        raise TTSError(
            "Speech needs a Gemini API key. Add GEMINI_API_KEY in "
            "Settings -> Providers or in .env.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=key,
                          http_options={"api_version": API_VERSION})
    config = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=voice))),
    )

    def _call(prompt: str):
        return client.models.generate_content(
            model=model, contents=prompt, config=config)

    async def _generate(prompt: str):
        """Call the model, waiting out the free-tier rate limit."""
        last = None
        for attempt in range(3):
            try:
                return await asyncio.to_thread(_call, prompt)
            except Exception as e:  # noqa: BLE001
                last = e
                text_err = str(e)
                if "RESOURCE_EXHAUSTED" in text_err and attempt < 2:
                    delay = _retry_delay(text_err)
                    if delay > 60:
                        raise TTSError(_quota_message(text_err) or
                                       "The speech quota is used up.") from e
                    await asyncio.sleep(delay)
                    continue
                raise
        raise last  # pragma: no cover

    try:
        response = await _generate(_SPEAK_INSTRUCTION + text)
    except Exception as e:
        # The model sometimes tries to *answer* instead of speaking.
        # Asking it explicitly to read the message fixes that.
        if "generate text" not in str(e).lower():
            raise
        response = await _generate(
            "Read the following message out loud, word for word: " + text)

    pcm = bytearray()
    rate = 24000
    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        for part in (getattr(content, "parts", None) or []):
            inline = getattr(part, "inline_data", None)
            if inline and inline.data:
                pcm.extend(inline.data)
                mime = inline.mime_type or ""
                if "rate=" in mime:
                    try:
                        rate = int(mime.split("rate=")[1].split(";")[0])
                    except (ValueError, IndexError):
                        pass

    if not pcm:
        raise TTSError("Gemini returned no audio for this text.")
    return bytes(pcm), rate


def _run_sync(coro, timeout: float):
    """Run a coroutine whether or not a loop is already running.

    Streamlit scripts may execute inside a thread that already owns an
    event loop, where ``asyncio.run`` would raise. In that case the
    coroutine is driven on a dedicated worker thread.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    import concurrent.futures

    def _worker():
        return asyncio.run(coro)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(_worker).result(timeout + 10)


def synthesize(text: str, voice: str | None = None, *,
               model: str = TTS_MODEL,
               timeout: float = 60.0) -> bytes:
    """Return WAV audio bytes speaking ``text`` with the given voice.

    Raises :class:`TTSError` when no key is configured, the API rejects
    the request, or the model returns no audio.
    """
    text = (text or "").strip()
    if not text:
        raise TTSError("Nothing to speak.")
    if len(text) > 3000:
        text = text[:3000]

    resolved = _resolve_voice(voice)
    key = (text, resolved, model)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    try:
        pcm, rate = _run_sync(
            _synthesize_async(text, resolved, model, timeout), timeout)
    except TTSError:
        raise
    except Exception as e:
        raise TTSError(f"Gemini speech failed: {type(e).__name__}: {e}") from e

    wav = pcm_to_wav(pcm, rate)
    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.clear()
    _CACHE[key] = wav
    return wav


def is_available() -> bool:
    """True when a Gemini key is configured."""
    return bool(_api_key())
