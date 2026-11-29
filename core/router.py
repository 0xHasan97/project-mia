"""The task router - Mia picks the model that fits the question.

The user can pin a model in the settings; then this router keeps out
of the way.  Without a pinned model Mia looks at the message, works out
what kind of work it is, and picks a model that fits:

* a short chat wants a **fast** model - it should not wait for a beast,
* code, analysis and security want a **strong** model,
* a picture needs a model that can **see**,
* a model that was slow or that failed a lot here recently loses
  points - the router learns from Mia's own records
  (``data/insights.jsonl``), because that is the only place that knows
  how fast a model is *on this machine, with this key*.

Nothing here talks to the network.  All the knowledge about a model
comes from its name (``flash-lite`` is fast, ``pro`` is strong) and
from what Mia measured herself.

The task types are the ones of :mod:`core.capability_selector`, so the
router and the capability selector speak the same language.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from core.capability_selector import TaskType

# ----------------------------------------------------------------- the tasks

#: ``(task, pattern, weight)`` - the first kind that matches wins, so
#: the order matters: "write code for my image generator" is a code
#: task, not an image task.
_RULES = [
    (TaskType.IMAGE_GENERATION,
     r"\b(draw|paint|illustrat|make (?:me )?an? (?:image|picture|logo|poster)"
     r"|generate (?:an? )?(?:image|picture|art)|create (?:an? )?(?:image|picture))\b"),
    (TaskType.SPEECH_SYNTHESIS,
     r"\b(read (?:this|it) aloud|speak (?:it|this)|say (?:it|this) out loud"
     r"|voice ?over|narrat)\b"),
    (TaskType.SECURITY,
     r"\b(vulnerabilit|malware|virus|exploit|penetrat|backdoor|ransomware"
     r"|security (?:scan|audit|review)|hack(?:ed|ing)?|keylogger)\b"),
    (TaskType.ANALYSIS,
     r"\b(reverse engineer|decompil|disassembl|binary analysis|ghidra"
     r"|analy[sz]e (?:the|this) (?:exe|dll|binary|apk|wasm))\b"),
    (TaskType.CODE_GENERATION,
     r"\b(code|function|class|method|script|debug|refactor|bug|exception"
     r"|traceback|stack ?trace|python|javascript|typescript|golang|rust"
     r"|java\b|c\+\+|c#|sql|regex|unit test|snippet|algorithm|compile"
     r"|api call|endpoint|repository|repo\b|merge conflict|git\b)\b"),
    (TaskType.SEARCH,
     r"\b(search(?:ing)? (?:for|the web)|look (?:it |this )?up|google"
     r"|who (?:is|was|are)|what (?:year|when) |latest|news about|current"
     r"|price of|weather|dilemma|research)\b"),
    (TaskType.DOCUMENTATION,
     r"\b(explain|document|readme|documentation|how (?:does|do|to) "
     r"[a-z]+\s+work|tutorial|step by step|write (?:me )?an? (?:essay|"
     r"article|summary|story|blog|email|letter))\b"),
    (TaskType.OPTIMIZATION,
     r"\b(optimi[sz]|speed ?up|faster|slow(?:er)?|refactor for performance"
     r"|memory leak|reduce (?:the )?(?:size|usage))\b"),
    (TaskType.TEST,
     r"\b(write (?:a )?tests?|unit tests?|pytest|test suite|coverage)\b"),
    (TaskType.BUILD,
     r"\b(build|install|setup|set up|configure|docker|requirements\.txt"
     r"|package\.json)\b"),
]

_COMPILED = [(t, re.compile(p, re.I)) for t, p in _RULES]

#: A task that is only a question about code is still a chat.
_CODE_CHAT = re.compile(r"^(what|why|how|is|are|does|do|can|should)\b", re.I)


def classify(text: str, has_image: bool = False) -> TaskType:
    """What kind of work is this message?

    ``has_image`` makes it a question about a picture - that needs a
    model that can see, whatever the words say.
    """
    t = (text or "").strip()
    if not t:
        return TaskType.GENERAL
    for task, pattern in _COMPILED:
        if pattern.search(t):
            # "what does this code do?" is a chat about code, not a
            # request to write code.
            if task is TaskType.CODE_GENERATION and _CODE_CHAT.match(t) \
                    and len(t) < 220:
                return TaskType.DOCUMENTATION
            return task
    if has_image:
        return TaskType.ANALYSIS
    return TaskType.GENERAL


# -------------------------------------------------------------- the models

#: Words in the name of a model that say how fast or how strong it is.
#: They are matched against the *parts* of the name - otherwise
#: "gemini" would count as "mini" and every Gemini model would look
#: like the cheapest one.
_FAST_WORDS = ("lite", "mini", "nano", "haiku", "small")
_STRONG_WORDS = ("pro", "opus", "max", "ultra", "large", "sonnet",
                 "deepseek-reasoner", "reasoning")
#: Models that are not for a chat at all.
_SPECIAL_WORDS = ("tts", "speech", "live", "embedding", "imagen",
                  "whisper", "moderation", "rerank", "guard")


def _parts(model_id: str) -> list:
    """The words of a model name: ``gemini-3.5-flash-lite`` ->
    ``["gemini", "3", "5", "flash", "lite"]``."""
    raw = (model_id or "").lower().replace("/", "-").replace("_", "-")
    raw = raw.replace(":", "-").replace(".", "-")
    return [p for p in raw.split("-") if p]


def model_tier(model_id: str) -> str:
    """``special`` | ``fast`` | ``mid`` | ``strong`` for a model name."""
    parts = _parts(model_id)
    text = "-".join(parts)
    if any(w in text for w in _SPECIAL_WORDS):
        return "special"
    # Strong = one of the known strong tokens or a big parameter count.
    if any(p in _STRONG_WORDS for p in parts):
        return "strong"
    if any(p in _FAST_WORDS for p in parts):
        return "fast"
    # A big model is a strong model: 27b and more are the serious ones.
    for p in parts:
        if p.endswith("b") and p[:-1].isdigit():
            try:
                size = int(p[:-1])
            except ValueError:
                continue
            if size >= 27:
                return "strong"
            if size <= 14:
                return "fast"
    return "mid"


#: Providers that can look at a picture.
_VISION_PROVIDERS = {"gemini", "openai", "anthropic", "openrouter", "azure"}


def is_multimodal(provider: str, model_id: str) -> bool:
    """Can this model look at a picture?"""
    p = (provider or "").lower()
    m = (model_id or "").lower()
    if p in _VISION_PROVIDERS:
        return "tts" not in m and "embedding" not in m
    if p == "groq":
        return "vision" in m or "llama-3.2-11b" in m or "llama-3.2-90b" in m
    return False


#: How much each task likes a tier.  A code task does not want the
#: cheapest model, a chat does not want the strongest one.
_TIER_PREFERENCE = {
    TaskType.GENERAL: {"fast": 3.0, "mid": 2.0, "strong": 0.5},
    TaskType.SEARCH: {"fast": 3.0, "mid": 2.5, "strong": 1.0},
    TaskType.DOCUMENTATION: {"fast": -1.0, "mid": 2.5, "strong": 2.0},
    TaskType.CODE_GENERATION: {"fast": -3.0, "mid": 1.0, "strong": 3.5},
    TaskType.ANALYSIS: {"fast": -2.0, "mid": 1.5, "strong": 3.0},
    TaskType.SECURITY: {"fast": -3.0, "mid": 1.0, "strong": 3.5},
    TaskType.OPTIMIZATION: {"fast": -1.5, "mid": 1.5, "strong": 3.0},
    TaskType.TEST: {"fast": -1.0, "mid": 2.0, "strong": 2.5},
    TaskType.BUILD: {"fast": 0.0, "mid": 2.0, "strong": 2.5},
    TaskType.EXECUTION: {"fast": 1.0, "mid": 2.0, "strong": 1.5},
    TaskType.IMAGE_GENERATION: {"fast": 0.0, "mid": 0.0, "strong": 0.0},
    TaskType.SPEECH_SYNTHESIS: {"fast": 0.0, "mid": 0.0, "strong": 0.0},
}

#: Some providers are simply better at some things.
_PROVIDER_BONUS = {
    "gemini": 1.2,       # fast, strong and it can see
    "groq": 1.0,         # very fast
    "freellmapi": 0.8,   # the local router
    "openai": 0.8,
    "anthropic": 0.8,
    "ollama": 0.4,       # runs here, but it is slow here
    "lmstudio": 0.4,
}


@dataclass
class Candidate:
    """One model that could answer."""
    provider: str
    model: str
    url: str = ""
    key: str = ""
    score: float = 0.0
    reason: str = ""

    @property
    def name(self) -> str:
        return f"{self.provider}::{self.model}"

    @property
    def tier(self) -> str:
        return model_tier(self.model)


# --------------------------------------------------------- what Mia measured

def stats(limit: int = 400) -> dict:
    """What Mia measured about the models so far.

    ``{model_name: {"seconds": median, "errors": n, "calls": n}}``
    """
    out: dict = {}
    try:
        from core import insights
        records = insights.load(limit=limit)
    except Exception:
        return out
    buckets: dict = {}
    for r in records:
        kind = r.get("kind") or "reply"
        if kind not in ("reply", "model_fail"):
            continue
        name = (r.get("model") or "").strip()
        if not name or name == "auto":
            continue
        buckets.setdefault(name, []).append(r)
    for name, recs in buckets.items():
        times = [float(r.get("seconds") or 0.0) for r in recs
                 if r.get("kind") != "model_fail"
                 and not r.get("error") and float(r.get("seconds") or 0) > 0]
        errors = sum(1 for r in recs if r.get("error")
                     or r.get("kind") == "model_fail")
        times.sort()
        median = times[len(times) // 2] if times else 0.0
        out[name] = {"seconds": median, "errors": errors, "calls": len(recs)}
    return out


# ------------------------------------------------------------- the scoring

def score(candidate: Candidate, task: TaskType,
          measured: Optional[dict] = None,
          has_image: bool = False) -> float:
    """How well does this model fit this task?"""
    s = 0.0
    tier = candidate.tier
    if tier == "special":
        # A speech or image model cannot answer a chat.
        return -100.0
    s += _TIER_PREFERENCE.get(task, {}).get(tier, 0.0)
    s += _PROVIDER_BONUS.get((candidate.provider or "").lower(), 0.0)

    if has_image and not is_multimodal(candidate.provider, candidate.model):
        s -= 4.0

    if measured:
        m = measured.get(candidate.name) or {}
        secs = float(m.get("seconds") or 0.0)
        errors = int(m.get("errors") or 0)
        calls = int(m.get("calls") or 0)
        if calls:
            if secs > 12:
                s -= 3.0
            elif secs > 6:
                s -= 1.5
            elif secs and secs < 2.5:
                s += 1.5      # it was fast here
            if errors:
                # A model that failed does not get the question first -
                # but it is still there when nothing else is left.
                s -= 4.0 + min((errors - 1) * 4.0, 8.0)
            elif calls >= 2:
                s += 2.0      # it worked every time
            if calls >= 2 and errors >= calls:
                s -= 8.0      # it did not work at all
    return round(s, 3)


#: Set by :func:`classify` when the message carries a picture.
def candidates(cfg: Optional[dict] = None) -> list:
    """Every model of every provider the user switched on."""
    from core import config as config_mod
    if cfg is None:
        try:
            cfg = config_mod.load()
        except Exception:
            cfg = {}
    out = []
    for name, info in (cfg.get("providers") or {}).items():
        if not isinstance(info, dict):
            continue
        if not info.get("enabled", True):
            continue
        if not (info.get("key") or "").strip():
            continue
        models = info.get("models") or []
        if isinstance(models, str):
            models = [models]
        for m in models:
            out.append(Candidate(provider=name, model=str(m),
                                 url=info.get("url", ""),
                                 key=info.get("key", "")))
    return out


def pick(text: str, cfg: Optional[dict] = None, has_image: bool = False,
         measured: Optional[dict] = None) -> Optional[Candidate]:
    """The model that should answer this message."""
    task = classify(text, has_image=has_image)
    if measured is None:
        measured = stats()
    cands = candidates(cfg)
    if not cands:
        return None
    for c in cands:
        c.score = score(c, task, measured, has_image=has_image)
        c.reason = _reason(c, task, measured)
    cands.sort(key=lambda c: (-c.score, c.name))
    return cands[0]


def _reason(c: Candidate, task: TaskType, measured: dict) -> str:
    """Why this model - a short line for the interface."""
    bits = []
    tier = c.tier
    if tier == "fast":
        bits.append("the fastest model")
    elif tier == "strong":
        bits.append("the strongest model")
    else:
        bits.append("a balanced model")
    if task in (TaskType.CODE_GENERATION, TaskType.SECURITY,
                TaskType.ANALYSIS, TaskType.OPTIMIZATION):
        bits.append("the task needs thinking")
    elif task in (TaskType.GENERAL, TaskType.SEARCH):
        bits.append("it should answer quickly")
    else:
        bits.append("it fits the task")
    m = (measured or {}).get(c.name)
    if m and m.get("calls"):
        secs = m.get("seconds") or 0
        if secs:
            bits.append(f"{secs:.1f} s here before")
        if m.get("errors"):
            bits.append(f"{m['errors']} failures")
    return ", ".join(bits)


def explain(text: str, cfg: Optional[dict] = None,
            has_image: bool = False) -> str:
    """A short line about what the router would do."""
    c = pick(text, cfg=cfg, has_image=has_image)
    if not c:
        return "no model is configured"
    task = classify(text, has_image=has_image)
    return f"{task.value} -> {c.name} ({c.reason})"
