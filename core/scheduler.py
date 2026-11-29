"""The scheduler - Mia does her automations on her own.

A thread looks every 20 seconds which automation is due, runs it with
the model of the moment and writes the answer into
``data/automation_runs.json``.  The page *Automations* shows it.

The thread is started once per process (``start()`` is safe to call
again) and it never raises: an automation that fails is written down
with its error and the next one still runs.
"""

import threading
import time
import traceback

#: How often the scheduler looks for work.
TICK_SECONDS = 20

_lock = threading.Lock()
_started = False
_thread = None


def start() -> bool:
    """Start the scheduler (only once)."""
    global _started, _thread
    with _lock:
        if _started:
            return False
        _started = True
        _thread = threading.Thread(target=_loop, name="mia-scheduler",
                                   daemon=True)
        _thread.start()
        return True


def is_running() -> bool:
    return bool(_started and _thread and _thread.is_alive())


def _loop():
    while True:
        try:
            run_due()
        except Exception:  # noqa: BLE001
            # The scheduler must never die.
            print("[scheduler]", traceback.format_exc(limit=2))
        time.sleep(TICK_SECONDS)


def run_due(now=None) -> list:
    """Run every automation that is due.  Returns what was run."""
    from core import automations
    done = []
    try:
        items = automations.due(now=now)
    except Exception:
        return done
    for item in items:
        try:
            result = run_item(item)
            done.append(result)
        except Exception as e:  # noqa: BLE001
            automations.add_run(item.get("name", "?"),
                                item.get("template", ""), "",
                                error=str(e)[:300],
                                icon=item.get("icon", "⚙️"))
        finally:
            automations.mark_run(item.get("id"))
    return done


def run_item(item) -> dict:
    """Run one automation and write down what it said."""
    from core import automations
    prompt = automations.render_template(item, item.get("values") or {})
    started = time.perf_counter()
    answer, error = "", ""
    try:
        from core import brain
        llm = brain.build_llm(0.7, None)
        response = llm.invoke(prompt)
        from core.agent import _extract_text
        answer = _extract_text(getattr(response, "content", response))
    except Exception as e:  # noqa: BLE001
        error = str(e)[:300]
    took = time.perf_counter() - started
    automations.add_run(item.get("name", "?"), prompt, answer, seconds=took,
                        icon=item.get("icon", "⚙️"), error=error)
    return {"name": item.get("name"), "answer": answer, "error": error,
            "seconds": took}
