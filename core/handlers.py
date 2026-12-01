"""File, voice, vision, screen."""

import io, os, uuid
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

BASE = Path(__file__).parent.parent

STT_MODELS = [
    "whisper-large-v3-turbo",
    "whisper-large-v3",
]

#: Audio files are written here while they are being transcribed.
TMP_DIR = BASE / ".tmp"
TMP_DIR.mkdir(exist_ok=True)


def image_mime(name: str) -> str:
    """MIME type for an image file name (used by the vision APIs)."""
    ext = (name or "").lower().rsplit(".", 1)[-1]
    return {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif",
        "bmp": "image/bmp",
    }.get(ext, "image/png")


def extract_text(name, data):
    ext = name.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or ""
                         for p in PdfReader(io.BytesIO(data)).pages)
    if ext == "docx":
        from docx import Document
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    if ext in ("txt", "md", "py", "json", "csv"):
        return data.decode("utf-8", errors="ignore")
    if ext in ("png", "jpg", "jpeg", "webp"):
        return "[IMAGE]"
    if ext in ("mp3", "wav", "m4a", "ogg"):
        return transcribe_file(data)
    return f"[Unsupported: .{ext}]"


def _transcribe_one(gc, path, model):
    try:
        with open(path, "rb") as f:
            r = gc.audio.transcriptions.create(
                file=f, model=model, timeout=30)
        return getattr(r, "text", "") or ""
    except Exception:
        return None


def transcribe_file(data):
    # Check for GROQ key in both .env and providers.json
    groq = os.getenv("GROQ_API_KEY", "").strip()
    if not groq:
        try:
            from core import config
            providers = config.load().get("providers", {})
            groq = providers.get("groq", {}).get("key", "").strip()
        except Exception:
            pass
    if not groq:
        return "[AUDIO — set GROQ_API_KEY]"
    from groq import Groq
    from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FTimeout
    gc = Groq(api_key=groq)
    ext = _detect_audio_ext(data)
    tmp = str(TMP_DIR / f"_tmp_{uuid.uuid4().hex}{ext}")
    with open(tmp, "wb") as f:
        f.write(data)
    try:
        with ThreadPoolExecutor(max_workers=len(STT_MODELS)) as ex:
            futs = {ex.submit(_transcribe_one, gc, tmp, m): m
                    for m in STT_MODELS}
            try:
                for fut in as_completed(futs, timeout=60):
                    text = fut.result()
                    if text:
                        return f"[AUDIO TRANSCRIPT]\n{text}"
            except FTimeout:
                pass
        return "[AUDIO TRANSCRIPT] (all models failed)"
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def _detect_audio_ext(data):
    """The kind of audio the browser sent.

    The chat bar records with ``MediaRecorder`` - Chrome and Edge
    write WebM, Safari writes MP4.  A file that is called ".wav" but
    holds WebM is refused by the speech API, so the name has to be
    right.
    """
    if not data:
        return ".wav"
    if data[:4] == b'RIFF' and data[8:12] == b'WAVE':
        return ".wav"
    if data[:2] == b'ID':
        return ".mp3"
    if data[:4] == b'\x1a\x45\xdf\xa3':
        # WebM / Matroska (what MediaRecorder writes).
        return ".webm"
    if data[4:8] == b'ftyp':
        # MP4 / M4A - the box starts after the length.
        return ".m4a"
    if data[:3] == b'Ogg':
        return ".ogg"
    if data[:4] == b'\x1f\x8b\x08\x00':
        return ".mp3"
    return ".wav"


def transcribe_audio(audio_bytes):
    # Check for GROQ key in both .env and providers.json
    groq = os.getenv("GROQ_API_KEY", "").strip()
    if not groq:
        try:
            from core import config
            providers = config.load().get("providers", {})
            groq = providers.get("groq", {}).get("key", "").strip()
        except Exception:
            pass

    if not groq:
        # Fallback: use LLM provider for simple transcription
        try:
            from core import config
            active = config.active_providers()
            if active:
                # Use the LLM directly for transcription via vision/audio
                # For now, raise a clear error
                names = [n for n, _ in active]
                raise RuntimeError(
                    f"Voice transcription requires GROQ_API_KEY. "
                    f"Configured providers: {', '.join(names)}. "
                    f"Add GROQ_API_KEY in Settings or .env.")
        except RuntimeError:
            raise
        except Exception:
            pass
        raise RuntimeError("Voice needs GROQ_API_KEY - add it in Settings > Providers")
    from groq import Groq
    from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FTimeout
    gc = Groq(api_key=groq)
    ext = _detect_audio_ext(audio_bytes)
    tmp = str(TMP_DIR / f"_tmp_{uuid.uuid4().hex}{ext}")
    with open(tmp, "wb") as f:
        f.write(audio_bytes)
    try:
        with ThreadPoolExecutor(max_workers=len(STT_MODELS)) as ex:
            futs = {ex.submit(_transcribe_one, gc, tmp, m): m
                    for m in STT_MODELS}
            try:
                for fut in as_completed(futs, timeout=60):
                    text = fut.result()
                    if text:
                        return text
            except FTimeout:
                pass
        raise RuntimeError("All transcription models failed")
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def speak_text(text, voice=None):
    """Generate speech with the Gemini Live voice engine.

    Returns WAV bytes. See :mod:`core.tts` for the voice list and the
    model used. Raises ``core.tts.TTSError`` when speech cannot be
    produced (for example when no Gemini key is configured).
    """
    from core import tts
    return tts.synthesize(text, voice)


#: Vision model. ``gemini-2.0-flash`` has been retired by Google; this
#: one is live and takes image input.
VISION_MODEL = "gemini-2.5-flash"


def describe_image(image_bytes, prompt="Describe this image in detail.",
                  mime_type="image/png", name=""):
    # Cloud only - no local vision model is used or installed.
    gem = os.getenv("GEMINI_API_KEY", "").strip()
    if not gem:
        try:
            from pathlib import Path as _Path
            from dotenv import load_dotenv as _load
            _load(_Path(__file__).resolve().parent.parent / ".env")
            gem = os.getenv("GEMINI_API_KEY", "").strip()
        except Exception:
            pass
    if not gem:
        try:
            from core import config
            cfg = config.load()
            gem = cfg.get("providers", {}).get("gemini", {}).get("key", "").strip()
        except Exception:
            pass
    if not gem:
        raise RuntimeError("Vision needs a Gemini API key "
                           "(Settings -> Providers or .env).")
    from google import genai
    client = genai.Client(api_key=gem)
    r = client.models.generate_content(
        model=VISION_MODEL,
        contents=[prompt, genai.types.Part.from_bytes(
            data=image_bytes, mime_type=mime_type or image_mime(name))])
    return r.text


def capture_screen():
    import mss
    from PIL import Image
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.rgb)
        img.thumbnail((1280, 1280))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
    return buf.getvalue()
