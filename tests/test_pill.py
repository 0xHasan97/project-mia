"""Permanent regression test for the chat-box pill.

Kept in the repo (not a scratch file) because the pill is easily broken by
small edits: it is a large injected script, and any unguarded DOM lookup
aborts it silently, taking the whole control bar with it.

Run:  python tests/test_pill.py
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

_HARNESS = r"""
const fs = require("fs");
const code = fs.readFileSync("pill_body.js", "utf8");
const markup = fs.readFileSync("pill_markup.html", "utf8");

function mkEl(tag) {
  const el = {
    tagName: tag, id: null, scrollHeight: 40, value: "",
    style: { setProperty() {}, removeProperty() {} },
    dataset: {}, children: [],
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children = this.children.filter(x => x !== c); return c; },
    querySelector(sel) {
      if (sel.startsWith("#")) {
        const id = sel.slice(1);
        return this.children.find((c) => c.id === id) || null;
      }
      return null;
    },
    querySelectorAll() { return []; },
    addEventListener() {}, removeEventListener() {},
    setAttribute() {}, getAttribute() { return null; },
    getBoundingClientRect() { return { left: 0, top: 0, width: 100, height: 40, right: 100 }; },
    remove() {}, focus() {},
    get innerHTML() { return ""; },
    set innerHTML(v) {
      const ids = []; const re = /id="([^"]+)"/g; let m;
      while ((m = re.exec(v)) !== null) ids.push(m[1]);
      this.children = ids.map((id) => { const c = mkEl("x"); c.id = id; return c; });
    },
    get textContent() { return ""; }, set textContent(v) {},
  };
  return el;
}

// --- minimal HTML parser: enough for the static pill markup --------------
const VOID_TAGS = new Set(["input", "br", "hr", "img", "meta", "link", "source", "area", "base"]);
function parseHtml(html) {
  const root = mkEl("root");
  const stack = [root];
  const re = /<(\/?)([a-zA-Z0-9]+)([^>]*?)(\/?)>|([^<]+)/g;
  let m;
  while ((m = re.exec(html)) !== null) {
    if (m[5] !== undefined) continue;          // text node
    const closing = m[1] === "/";
    const tag = m[2].toLowerCase();
    const attrs = m[3] || "";
    if (closing) {
      if (stack.length > 1) stack.pop();
      continue;
    }
    const el = mkEl(tag);
    const idm = attrs.match(/id="([^"]+)"/);
    if (idm) el.id = idm[1];
    stack[stack.length - 1].children.push(el);
    if (!m[4] && !VOID_TAGS.has(tag)) stack.push(el);
  }
  return root;
}

function descendants(el, out) {
  out.push(el);
  (el.children || []).forEach((c) => descendants(c, out));
  return out;
}

const body = mkEl("body");
const parsed = parseHtml(markup);
body.children = parsed.children;

const doc = {
  body,
  head: mkEl("head"),
  createElement: mkEl,
  getElementById(id) { return body.children.find((c) => c.id === id) || null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
};
const win = { document: doc, innerWidth: 1200, innerHeight: 800,
  getComputedStyle() { return { transform: "none", marginLeft: "0px",
    display: "block", visibility: "visible" }; }, addEventListener() {} };
global.window = win; global.document = doc;
global.setInterval = () => 0; global.setTimeout = () => 0;
try { (0, eval)(code); console.log("ran to completion : yes"); }
catch (e) { console.log("ran to completion : NO - " + e.message); }
const pill = body.children.find((c) => c.id === "mia-pill");
console.log("pill created      :", !!pill);
const expected = ["mia-input","mia-plus","mia-think","mia-search",
                  "mia-skills","mia-speed","mia-mic","mia-submit"];
if (pill) {
  const have = descendants(pill, []).map((c) => c.id);
  const missing = expected.filter((e) => !have.includes(e));
  console.log("missing controls  :", missing.length ? missing.join(", ") : "none");
} else { console.log("missing controls  : ALL"); }
"""

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def _decode_js_escapes(text: str) -> str:
    """Resolve the ``\\uXXXX`` escapes so checks can compare real characters.

    The pairs of a character outside the basic plane (like the headset
    emoji) are two escapes - they have to be joined, otherwise the
    character stays broken in two halves.
    """
    out = re.sub(r"\\u([0-9a-fA-F]{4})",
                 lambda m: chr(int(m.group(1), 16)), text)
    # join the surrogate pairs again
    out = re.sub(r"[\uD800-\uDBFF][\uDC00-\uDFFF]",
                 lambda m: chr(0x10000
                               + (ord(m.group(0)[0]) - 0xD800) * 0x400
                               + (ord(m.group(0)[1]) - 0xDC00)), out)
    return out


PILL_PY = ROOT / "ui" / "pill.py"
src = PILL_PY.read_text(encoding="utf-8")

# Use the real payload the app ships (ui.pill.injected_payload) instead
# of guessing how the pieces are assembled — the old regex looked for a
# <script> block inside PILL_JS and found none, so the test aborted.
sys.path.insert(0, str(ROOT))
from ui.pill import injected_payload  # noqa: E402

payload = injected_payload(True)
match = re.search(r"<script>(.*)</script>", payload, re.S)
if not match:
    print("FATAL: no <script> block in the injected payload")
    sys.exit(1)
script = match.group(1)
markup = payload[: payload.index("<script>")]
script_text = _decode_js_escapes(script)

CONTROLS = ["mia-input", "mia-plus", "mia-think", "mia-search",
            "mia-skills", "mia-speed", "mia-mic", "mia-submit"]

print("=" * 74)
print("PILL REGRESSION TEST")
print("=" * 74)

print("\n1. Every control is in the markup")
for c in CONTROLS:
    check(c, f'id="{c}"' in payload)

print("\n2. No unguarded DOM lookup")
lines = script.split("\n")
unguarded = []
for i, line in enumerate(lines):
    s = line.strip()
    if "querySelector(" in s and "addEventListener" in s and "if (" not in s:
        unguarded.append(i + 1)
    elif s.startswith("pill.querySelector(") and i + 1 < len(lines):
        if lines[i + 1].strip().startswith(".addEventListener"):
            unguarded.append(i + 1)
check("all lookups guarded", not unguarded, f"lines {unguarded}" if unguarded else "")

print("\n3. Chat input hiding is scoped to the pill being mounted")
check("body class gate in CSS", "body.mia-pill-on" in src)
check("class cleared on load", 'classList.remove("mia-pill-on")' in script)
check("class added when pill built", 'classList.add("mia-pill-on")' in script)

print("\n4. Style block is versioned")
version = re.search(r'mia-styles-v(\d+)', src)
check("version found", version is not None)
if version:
    check("guard and append use the same id",
          src.count(f"mia-styles-v{version.group(1)}") >= 2)

print("\n5. Mode switching both directions")
check("the palette knows the live call",
      'live: "\U0001F3A7  Live Call"' in script_text)
check("collapsed -> Chat", 'switchMode("\u270E  Chat")' in script_text)
check("skills -> Skills mode", 'switchMode("\U0001F9F0  Skills")' in script_text)
check("no python-style escapes in JS",
      not re.search(re.escape(chr(92)) + "U[0-9a-fA-F]{8}", script),
      "JS does not understand \\UXXXXXXXX - it yields 'U0001F399'")

print("\n6. Script parses and executes")
if shutil.which("node") is None:
    check("node available", False, "node not on PATH - skipping execution checks")
else:
    tmpdir = Path(tempfile.mkdtemp())
    try:
        js_path = tmpdir / "pill.js"
        js_path.write_text(script, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(js_path)],
                           capture_output=True, text=True)
        check("node --check", r.returncode == 0, r.stderr.strip()[:120])

        harness = tmpdir / "run.js"
        harness.write_text(_HARNESS, encoding="utf-8")
        shutil.copy(js_path, tmpdir / "pill_body.js")
        (tmpdir / "pill_markup.html").write_text(markup, encoding="utf-8")
        r = subprocess.run(["node", str(harness)], capture_output=True,
                           text=True, cwd=str(tmpdir))
        out = r.stdout
        check("runs to completion", "ran to completion : yes" in out,
              "" if "yes" in out else out[-160:])
        check("pill element created", "pill created      : true" in out)
        check("all controls built", "missing controls  : none" in out)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

print()
print("=" * 74)
if FAILS:
    print(f"RESULT: {len(FAILS)} FAILED")
    for f in FAILS:
        print("  -", f)
    sys.exit(1)
print("RESULT: PILL OK")
print("=" * 74)
