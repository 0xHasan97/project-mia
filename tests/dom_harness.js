// DOM stand-in harness: executes the pill script the app sends to the browser.
// Kept in tests/ so the verification suite can reuse it.
const fs = require("fs");
const path = process.argv[2] || "pill_body.js";
const code = fs.readFileSync(path, "utf8");

function mkEl(tag) {
  const el = {
    tagName: tag, id: null, scrollHeight: 40, value: "",
    style: { setProperty() {}, removeProperty() {} },
    dataset: {}, children: [],
    classList: {
      add() {}, remove() {}, toggle() {}, contains() { return false; },
    },
    appendChild(c) { this.children.push(c); return c; },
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
    getBoundingClientRect() {
      return { left: 0, top: 0, width: 100, height: 40, right: 100 };
    },
    remove() {}, focus() {},
    get innerHTML() { return ""; },
    set innerHTML(v) {
      const ids = []; const re = /id="([^"]+)"/g; let m;
      while ((m = re.exec(v)) !== null) ids.push(m[1]);
      this.children = ids.map((id) => {
        const c = mkEl("x"); c.id = id; return c;
      });
    },
    get textContent() { return ""; },
    set textContent(v) {},
  };
  return el;
}

const body = mkEl("body");
const doc = {
  body, head: mkEl("head"), createElement: mkEl,
  getElementById() { return null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
};
const win = {
  document: doc, innerWidth: 1200, innerHeight: 800,
  getComputedStyle() {
    return { transform: "none", marginLeft: "0px",
             display: "block", visibility: "visible" };
  },
  addEventListener() {},
};
global.window = win;
global.document = doc;
global.setInterval = () => 0;
global.setTimeout = () => 0;

let ok = true;
try {
  (0, eval)(code);
  console.log("script ran to completion : yes");
} catch (e) {
  ok = false;
  console.log("script ran to completion : NO -", e.message);
}

const pill = body.children.find((c) => c.id === "mia-pill");
console.log("pill element created     :", !!pill);

const expected = ["mia-input", "mia-plus", "mia-think", "mia-search",
                  "mia-skills", "mia-speed", "mia-mic", "mia-submit"];
if (pill) {
  const have = pill.children.map((c) => c.id);
  const missing = expected.filter((e) => !have.includes(e));
  console.log("controls built           :",
              have.filter((h) => expected.includes(h)).length + "/" + expected.length);
  console.log("missing                  :",
              missing.length ? missing.join(", ") : "none");
  if (missing.length) ok = false;
} else {
  ok = false;
}

console.log();
console.log("RESULT:", ok ? "PASS" : "FAIL");
process.exit(ok ? 0 : 1);
