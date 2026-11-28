# Tests

Run these with the project virtual environment:

```bat
.venv\Scripts\python.exe tests\verify_all.py
```

| File | What it covers |
|---|---|
| `verify_all.py` | One-shot end-to-end check across every layer: compile, imports, pill, app suite, all UI modes, live-call wiring, and the HTTP endpoints of the running server. Prints a single `TOTAL: n/n` verdict. |
| `test_pill.py` | The chat-box pill: all 8 controls exist, no unguarded DOM lookup, chat-input hiding is scoped, style id consistent, both mode-switch directions, and the script **executes** against a DOM stand-in and builds every control. |
| `dom_harness.js` | The DOM stand-in used by the execution checks. Usable standalone: `node tests/dom_harness.js path/to/script.js` |

`verify_all.py` accepts `--no-server` to skip the HTTP section when Mia is not
running.

## Why the pill tests execute rather than inspect

The pill is a large script injected through
`st.html(..., unsafe_allow_javascript=True)`. Streamlit writes the markup into
the page, then re-creates each `<script>` node. The script is one IIFE, so **any
exception aborts the rest of it silently** — the pill element still gets
created, but the handlers below the failure point never attach.

That failure mode is invisible to source-level checks (every line looked
correct) and only surfaced when the script actually ran. The tests therefore
run it under Node against a stand-in whose `querySelector` resolves children
by id, and assert:

- the script reaches completion,
- `#mia-pill` is created,
- all 8 controls are present in it.

If Node is not on `PATH`, `test_pill.py` reports the execution checks as
skipped rather than silently passing.

