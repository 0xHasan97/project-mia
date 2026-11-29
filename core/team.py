"""A team of Mias - the same question, several workers at once.

Some questions are too big for one answer: "compare these five
frameworks", "what does this codebase do", "research X and give me the
whole picture".  Mia then splits the question into parts, lets several
workers answer them **at the same time**, and merges the answers into
one text.

The workers are ordinary model calls in threads - no extra install, no
extra model.  What makes it fast is that they run in parallel.
"""

from __future__ import annotations

import concurrent.futures
import re
import time
from typing import List, Optional

#: How many workers ask at the same time.
MAX_WORKERS = 4


def _text_of(response) -> str:
    try:
        from core.agent import _extract_text
        return _extract_text(getattr(response, "content", response))
    except Exception:
        return str(getattr(response, "content", response))


def split(question: str, parts: int = 3, model: Optional[str] = None) -> List:
    """How shall we cut the question up?

    The model does the cutting - it understands the question better
    than a list of keywords.  When it does not answer, the question
    goes to every worker as it is.
    """
    question = (question or "").strip()
    if not question:
        return []
    parts = max(2, min(MAX_WORKERS, int(parts)))
    prompt = (
        f"Cut this question into {parts} parts that can be answered "
        f"one by one. Answer only with the {parts} lines, no numbering, "
        f"no explanation.\n\nQuestion: {question}")
    try:
        from core import brain
        llm = brain.build_llm(0.3, model)
        answer = _text_of(llm.invoke(prompt))
        lines = [ln.strip(" -*\t0123456789.") for ln in (answer or "").splitlines()]
        lines = [ln for ln in lines if len(ln) > 8]
        if len(lines) >= 2:
            return lines[:parts]
    except Exception:
        pass
    # No answer - the workers get the whole question.
    return [question] * parts


def _ask_one(question: str, model: Optional[str] = None) -> str:
    """One worker answers one part."""
    try:
        from core import brain
        llm = brain.build_llm(0.5, model)
        return _text_of(llm.invoke(question))
    except Exception as e:  # noqa: BLE001
        return f"[this part failed: {e}]"


def research(question: str, parts: int = 3, model: Optional[str] = None,
             progress=None) -> dict:
    """Ask several workers in parallel and collect the answers."""
    question = (question or "").strip()
    if not question:
        return {"parts": [], "answers": [], "seconds": 0.0}
    started = time.perf_counter()
    pieces = split(question, parts, model)
    answers = [""] * len(pieces)
    if not pieces:
        return {"parts": [], "answers": [], "seconds": 0.0}

    with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(MAX_WORKERS, len(pieces))) as pool:
        futures = {pool.submit(_ask_one, p, model): i
                   for i, p in enumerate(pieces)}
        for fut in concurrent.futures.as_completed(futures):
            i = futures[fut]
            try:
                answers[i] = fut.result()
            except Exception as e:  # noqa: BLE001
                answers[i] = f"[this part failed: {e}]"
            if progress:
                try:
                    progress()
                except Exception:
                    pass
    return {"parts": pieces, "answers": answers,
            "seconds": round(time.perf_counter() - started, 2)}


def merge(question: str, parts: list, answers: list, model: Optional[str] = None) -> str:
    """One answer out of the answers of the workers."""
    if not answers:
        return ""
    if len(answers) == 1:
        return answers[0]
    joined = "\n\n".join(
        f"## Part {i + 1}: {p}\n{a}"
        for i, (p, a) in enumerate(zip(parts, answers)))
    prompt = (
        "Several people answered parts of the question. Write **one** "
        "answer for the question: use the best of their answers, do not "
        "repeat the same thing twice, and keep the structure of the "
        "question.\n\n"
        f"Question: {question}\n\n{joined}")
    try:
        from core import brain
        llm = brain.build_llm(0.5, model)
        return _text_of(llm.invoke(prompt))
    except Exception:
        # No model for the merge - the parts are still good.
        return joined


def answer(question: str, parts: int = 3, model: Optional[str] = None,
           progress=None, merge_it: bool = True) -> str:
    """The whole thing: split, ask in parallel, merge."""
    res = research(question, parts, model, progress=progress)
    if not res["answers"]:
        return ""
    if merge_it:
        return merge(question, res["parts"], res["answers"], model)
    return "\n\n".join(res["answers"])
