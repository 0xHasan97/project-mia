/**
 * Mia — the Puter tools (Streamlit CCv2 module).
 *
 * Puter.js only exists in the browser, so everything here runs there:
 * the chat, the picture, the OCR, the voice, the transcription, the
 * video, the key-value store, the files and the account.
 *
 * The page and Python talk through a tiny bridge: this module polls
 * `/_puter/poll` for work and posts the answer to `/_puter/result`.
 * That way Python can ask the browser to draw a picture or to read a
 * text aloud, and the answer comes back into Mia.
 *
 * Every name and every URL comes from https://docs.puter.com/
 */

export default function (component) {
  "use strict";

  const { parentElement } = component;
  const payload = component.data || component.args || {};
  const scope = parentElement || document;
  const $ = (id) => scope.querySelector("#" + id);
  const $$ = (sel) => Array.from(scope.querySelectorAll(sel));

  const SDK_URL = payload.sdk || "https://js.puter.com/v2/";
  const POLL_URL = payload.poll || "/_puter/poll";
  const RESULT_URL = payload.result || "/_puter/result";

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ------------------------------------------------------------------
  // the SDK
  // ------------------------------------------------------------------
  let sdkPromise = null;
  let sdkRef = null;

  // The operations live in one file (assets/puter_ops.js), which the
  // bridge of every page uses as well.  A page without the bridge
  // (the file was not served) gets its own copy of the work.
  //
  // The address has to be absolute: the module of a component is
  // loaded from a blob, and a path like "/_mia/assets/..." would be
  // resolved against the blob - where it does not exist.
  const OPS_URL = (() => {
    try {
      return new URL("/_mia/assets/puter_ops.js", location.href).href;
    } catch (e) {
      return "/_mia/assets/puter_ops.js";
    }
  })();

  let ops = null;

  function opsModule() {
    if (!ops) {
      ops = import(OPS_URL).catch((e) => {
        ops = null;
        throw e;
      });
    }
    return ops;
  }

  // An element with the id "puter" becomes the global "window.puter"
  // (DOM named access).  Streamlit gives a markdown heading the slug
  // of its text as id - so a heading that reads "Puter" would take
  // the global away from the Puter SDK, which is called exactly that.
  // The SDK would load and be unusable.  The id is freed here, every
  // time the page is built.
  function freeTheGlobal() {
    try {
      const el = document.getElementById("puter");
      if (el && !(el.tagName === "SCRIPT")) {
        el.id = "mia-puter-heading";
      }
    } catch (_) {
      /* nothing to free */
    }
  }

  // The SDK builds itself in two steps: the object ``window.puter``
  // appears first, the modules (ai, fs, kv, auth) a moment later.
  // Waiting for the ready state is the difference between "the SDK is
  // there" and "the SDK can do something".
  function sdkReady() {
    return !!(window.puter && window.puter.ai &&
              typeof window.puter.ai.chat === "function");
  }

  function sdk() {
    freeTheGlobal();
    if (sdkRef && sdkRef.ai) return Promise.resolve(sdkRef);
    if (sdkReady()) {
      sdkRef = window.puter;
      return Promise.resolve(sdkRef);
    }
    if (sdkPromise) return sdkPromise;
    sdkPromise = new Promise((resolve, reject) => {
      const started = Date.now();

      const wait = () => {
        if (sdkReady()) {
          // Keep the instance: a later element with the id "puter"
          // could take the global away, and the SDK must keep
          // working.
          sdkRef = window.puter;
          try {
            sdkRef.quiet = true;
          } catch (_) {
            /* the banner is only a nicety */
          }
          resolve(sdkRef);
          return;
        }
        if (Date.now() - started > 30000) {
          reject(new Error("the Puter SDK did not come ready"));
          return;
        }
        setTimeout(wait, 150);
      };

      if (window.puter && window.puter.ai) {
        // It is on the page already - it only has to finish.
        wait();
        return;
      }
      const s = document.createElement("script");
      s.src = SDK_URL;
      s.async = true;
      s.dataset.miaPuter = "1";
      s.onload = wait;
      s.onerror = () => reject(new Error("no connection to js.puter.com"));
      document.head.appendChild(s);
    });
    return sdkPromise;
  }

  // ------------------------------------------------------------------
  // small helpers
  // ------------------------------------------------------------------
  function setPill(node, text, kind) {
    if (!node) return;
    node.textContent = text;
    node.className = "pill" + (kind ? " " + kind : "");
  }

  function show(outId, html, isError) {
    const out = $(outId);
    if (!out) return;
    out.innerHTML = "";
    if (!html) {
      const e = document.createElement("div");
      e.className = "empty";
      e.textContent = "Nothing yet.";
      out.appendChild(e);
      return;
    }
    if (typeof html === "string") {
      const d = document.createElement("div");
      if (isError) d.className = "err";
      d.textContent = html;
      out.appendChild(d);
    } else {
      out.appendChild(html);
    }
  }

  function errText(e) {
    if (!e) return "something went wrong";
    if (typeof e === "string") return e;
    if (e.message) return e.message;
    if (e.error && e.error.message) return e.error.message;
    try {
      return JSON.stringify(e).slice(0, 400);
    } catch (_) {
      return String(e);
    }
  }

  async function toDataUrl(el) {
    if (!el) return "";
    let src = el;
    if (typeof el === "object") src = el.src || el.href || "";
    if (typeof src !== "string" || !src) return "";
    if (src.startsWith("data:")) return src;
    try {
      const r = await fetch(src);
      const b = await r.blob();
      return await new Promise((resolve, reject) => {
        const fr = new FileReader();
        fr.onload = () => resolve(fr.result);
        fr.onerror = reject;
        fr.readAsDataURL(b);
      });
    } catch (e) {
      return src;
    }
  }

  function chatText(res) {
    if (!res) return "";
    if (typeof res === "string") return res;
    if (res.text !== undefined && typeof res.text === "string") {
      return res.text;
    }
    const msg = res.message || res.choices?.[0]?.message;
    if (msg) {
      if (typeof msg.content === "string") return msg.content;
      if (Array.isArray(msg.content)) {
        return msg.content
          .map((c) => (typeof c === "string" ? c : c.text || ""))
          .join("");
      }
    }
    try {
      return JSON.stringify(res);
    } catch (_) {
      return String(res);
    }
  }

  async function fileToDataUrl(input) {
    const f = input && input.files && input.files[0];
    if (!f) return "";
    return await toDataUrl(f);
  }

  // ------------------------------------------------------------------
  // the operations - the panels and the bridge use the same ones
  // ------------------------------------------------------------------
  async function runOp(op, args) {
    // The work is in assets/puter_ops.js - the bridge of every page
    // uses the same file.
    const m = await opsModule();
    return m.call(op, args);
  }

  // ------------------------------------------------------------------
  // the bridge to Python
  // ------------------------------------------------------------------
  let polling = false;

  async function pollOnce() {
    try {
      const r = await fetch(POLL_URL, { cache: "no-store" });
      const job = await r.json();
      if (job && job.id) {
        let data = null;
        let ok = true;
        try {
          data = await runOp(job.op, job.args || {});
        } catch (e) {
          ok = false;
          data = errText(e);
        }
        try {
          await fetch(RESULT_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: job.id, ok: ok, data: data }),
          });
        } catch (_) {
          /* the answer is lost - Python will time out */
        }
        return true;
      }
    } catch (_) {
      /* no server - try again later */
    }
    return false;
  }

  async function pollLoop() {
    polling = true;
    while (polling) {
      const got = await pollOnce();
      if (!got) await sleep(700);
    }
  }

  // ------------------------------------------------------------------
  // the panels
  // ------------------------------------------------------------------
  function tabs() {
    const bar = $("tabs");
    if (!bar) return;
    bar.addEventListener("click", (ev) => {
      const btn = ev.target.closest ? ev.target.closest(".tab") : null;
      if (!btn) return;
      $$(".tab").forEach((t) => t.classList.remove("active"));
      $$(".panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = scope.querySelector(
        '.panel[data-panel="' + btn.dataset.tab + '"]');
      if (panel) panel.classList.add("active");
    });
  }

  function busy(btn, on) {
    if (!btn) return;
    btn.disabled = !!on;
    btn.dataset.label = btn.dataset.label || btn.textContent;
    btn.textContent = on ? "…" : btn.dataset.label;
  }

  function fillModels(list, select) {
    if (!select) return;
    const current = select.value;
    select.innerHTML = "";
    (list || []).forEach((m) => {
      const id = typeof m === "string" ? m : m.id || m.name || "";
      if (!id) return;
      const o = document.createElement("option");
      o.value = id;
      o.textContent = id;
      select.appendChild(o);
    });
    if (current) select.value = current;
  }

  async function models() {
    try {
      const res = await runOp("listModels", {});
      const list = (res.models || []).map((m) => {
        if (typeof m === "string") return { id: m };
        return m;
      });
      fillModels(list, $("chatModel"));
      fillModels(list, $("imgModel"));
      fillModels(list, $("vidModel"));
      return list;
    } catch (e) {
      return [];
    }
  }

  async function user() {
    try {
      const res = await runOp("isSignedIn", {});
      if (res.signedIn) {
        const u = await runOp("getUser", {});
        const name =
          (u.user && (u.user.username || u.user.email || u.user.name)) ||
          "signed in";
        setPill($("userState"), name, "ok");
      } else {
        setPill($("userState"), "guest — sign in to use the tools", "");
      }
    } catch (e) {
      setPill($("userState"), "guest", "");
    }
  }

  function signInButton() {
    const btn = $("signInBtn");
    if (!btn) return;
    btn.addEventListener("click", async () => {
      busy(btn, true);
      show("accOut", "A window is opening — sign in there. "
        + "The account of the user pays for the use.", false);
      try {
        // Puter opens its own window; the promise resolves when the
        // user is signed in.
        await runOp("signIn", {});
        await user();
        show("accOut", "signed in — the tools are ready", false);
      } catch (e) {
        show("accOut", errText(e), true);
      }
      busy(btn, false);
    });
  }

  function chatPanel() {
    const send = $("chatSend");
    const input = $("chatInput");
    const out = $("chatOut");
    if (!send) return;

    const ask = async () => {
      const text = (input.value || "").trim();
      if (!text) return;
      input.value = "";
      const bubble = document.createElement("div");
      bubble.className = "you";
      bubble.style.marginBottom = "0.5rem";
      bubble.textContent = "› " + text;
      out.appendChild(bubble);
      const answer = document.createElement("div");
      answer.textContent = "";
      out.appendChild(answer);
      busy(send, true);
      try {
        const model = $("chatModel") ? $("chatModel").value : "";
        const res = await runOp("chat", {
          messages: [{ role: "user", content: text }],
          model: model,
        });
        answer.textContent = res.text || "";
      } catch (e) {
        answer.className = "err";
        answer.textContent = errText(e);
      }
      busy(send, false);
      out.scrollTop = out.scrollHeight;
    };

    send.addEventListener("click", ask);
    if (input) {
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") ask();
      });
    }
  }

  function imagePanel() {
    const go = $("imgGo");
    if (!go) return;
    go.addEventListener("click", async () => {
      const prompt = ($("imgPrompt") && $("imgPrompt").value) || "";
      if (!prompt.trim()) return;
      busy(go, true);
      show("imgOut", "drawing…", false);
      try {
        const res = await runOp("txt2img", {
          prompt: prompt,
          model: $("imgModel") ? $("imgModel").value : "",
          ratio: $("imgRatio") ? $("imgRatio").value : "",
          test: $("imgTest") ? $("imgTest").checked : false,
        });
        const box = document.createElement("div");
        if (res.dataUrl) {
          const img = document.createElement("img");
          img.src = res.dataUrl;
          box.appendChild(img);
        } else {
          box.textContent = "no image came back";
        }
        show("imgOut", box, false);
      } catch (e) {
        show("imgOut", errText(e), true);
      }
      busy(go, false);
    });
  }

  function visionPanel() {
    const go = $("visionGo");
    if (!go) return;
    go.addEventListener("click", async () => {
      busy(go, true);
      show("visionOut", "reading…", false);
      try {
        const url = ($("visionUrl") && $("visionUrl").value) || "";
        const source = url || (await fileToDataUrl($("visionFile")));
        if (!source) {
          show("visionOut", "pick a picture first", true);
          busy(go, false);
          return;
        }
        const res = await runOp("img2txt", { source: source });
        show("visionOut", res.text || "(nothing was found)", false);
      } catch (e) {
        show("visionOut", errText(e), true);
      }
      busy(go, false);
    });
  }

  function voicePanel() {
    const go = $("ttsGo");
    if (!go) return;
    go.addEventListener("click", async () => {
      const text = ($("ttsText") && $("ttsText").value) || "";
      if (!text.trim()) return;
      busy(go, true);
      show("ttsOut", "speaking…", false);
      try {
        const res = await runOp("txt2speech", {
          text: text,
          provider: $("ttsProvider") ? $("ttsProvider").value : "",
          voice: $("ttsVoice") ? $("ttsVoice").value : "",
          test: $("ttsTest") ? $("ttsTest").checked : false,
        });
        const box = document.createElement("div");
        if (res.dataUrl) {
          const a = document.createElement("audio");
          a.controls = true;
          a.src = res.dataUrl;
          box.appendChild(a);
          try {
            a.play();
          } catch (_) {
            /* the browser waits for a click */
          }
        } else {
          box.textContent = "no audio came back";
        }
        show("ttsOut", box, false);
      } catch (e) {
        show("ttsOut", errText(e), true);
      }
      busy(go, false);
    });
  }

  function sttPanel() {
    const go = $("sttGo");
    if (!go) return;
    go.addEventListener("click", async () => {
      busy(go, true);
      show("sttOut", "listening…", false);
      try {
        const source = await fileToDataUrl($("sttFile"));
        if (!source) {
          show("sttOut", "pick a recording first", true);
          busy(go, false);
          return;
        }
        const res = await runOp("speech2txt", { source: source });
        show("sttOut", res.text || "(nothing was heard)", false);
      } catch (e) {
        show("sttOut", errText(e), true);
      }
      busy(go, false);
    });
  }

  function videoPanel() {
    const go = $("vidGo");
    if (!go) return;
    go.addEventListener("click", async () => {
      const prompt = ($("vidPrompt") && $("vidPrompt").value) || "";
      if (!prompt.trim()) return;
      busy(go, true);
      show("vidOut", "shooting…", false);
      try {
        const res = await runOp("txt2vid", {
          prompt: prompt,
          model: $("vidModel") ? $("vidModel").value : "",
          test: $("vidTest") ? $("vidTest").checked : false,
        });
        const box = document.createElement("div");
        if (res.dataUrl) {
          const v = document.createElement("video");
          v.controls = true;
          v.src = res.dataUrl;
          box.appendChild(v);
        } else {
          box.textContent = "no clip came back";
        }
        show("vidOut", box, false);
      } catch (e) {
        show("vidOut", errText(e), true);
      }
      busy(go, false);
    });
  }

  function dataPanel() {
    const key = () => (($("kvKey") && $("kvKey").value) || "").trim();
    const value = () => (($("kvValue") && $("kvValue").value) || "");

    const run = async (op, outId, btn) => {
      busy(btn, true);
      try {
        const res = await runOp(op, { key: key(), value: value() });
        if (op === "kv_list") {
          const box = document.createElement("div");
          const items = res.items || [];
          if (!items.length) {
            box.textContent = "(the store is empty)";
          } else {
            items.forEach((it) => {
              const line = document.createElement("div");
              line.textContent =
                (it.key || "") + " = " + String(it.value ?? "");
              box.appendChild(line);
            });
          }
          show(outId, box, false);
        } else if (op === "kv_get") {
          show(outId, res.value === null ? "(no value)" : String(res.value),
               false);
        } else {
          show(outId, "done: " + key(), false);
        }
      } catch (e) {
        show(outId, errText(e), true);
      }
      busy(btn, false);
    };

    const set = $("kvSet");
    const get = $("kvGet");
    const list = $("kvList");
    const del = $("kvDel");
    if (set) set.addEventListener("click", () => run("kv_set", "kvOut", set));
    if (get) get.addEventListener("click", () => run("kv_get", "kvOut", get));
    if (list) list.addEventListener("click", () => run("kv_list", "kvOut", list));
    if (del) del.addEventListener("click", () => run("kv_del", "kvOut", del));
  }

  function filesPanel() {
    const path = () => (($("fsPath") && $("fsPath").value) || "").trim();
    const text = () => (($("fsText") && $("fsText").value) || "");

    const run = async (op, outId, btn) => {
      busy(btn, true);
      try {
        const res = await runOp(op, { path: path(), data: text() });
        if (op === "fs_list") {
          const box = document.createElement("div");
          const items = res.items || [];
          if (!items.length) {
            box.textContent = "(the folder is empty)";
          } else {
            items.forEach((it) => {
              const line = document.createElement("div");
              line.textContent = (it.is_dir ? "📁 " : "📄 ") +
                (it.name || it.path || "");
              box.appendChild(line);
            });
          }
          show(outId, box, false);
        } else if (op === "fs_read") {
          show(outId, res.text || "(the file is empty)", false);
        } else {
          show(outId, "done: " + (res.path || path()), false);
        }
      } catch (e) {
        show(outId, errText(e), true);
      }
      busy(btn, false);
    };

    const write = $("fsWrite");
    const read = $("fsRead");
    const list = $("fsList");
    const del = $("fsDelete");
    if (write) write.addEventListener("click", () => run("fs_write", "fsOut", write));
    if (read) read.addEventListener("click", () => run("fs_read", "fsOut", read));
    if (list) list.addEventListener("click", () => run("fs_list", "fsOut", list));
    if (del) del.addEventListener("click", () => run("fs_delete", "fsOut", del));
  }

  function accountPanel() {
    const run = async (op, outId, btn, text) => {
      busy(btn, true);
      try {
        const res = await runOp(op, {});
        let body = "";
        if (op === "getUser") {
          const u = res.user || {};
          body =
            "name: " + (u.username || u.name || "?") + "\n" +
            "email: " + (u.email || "?") + "\n" +
            "uuid: " + (u.uuid || u.id || "?");
        } else if (op === "getMonthlyUsage") {
          body = JSON.stringify(res.usage, null, 2);
        } else if (op === "space") {
          const s = res.space || {};
          body =
            "used: " + (s.used ?? "?") + " bytes\n" +
            "capacity: " + (s.capacity ?? "?") + " bytes";
        } else if (op === "signIn") {
          body = "signed in";
        } else if (op === "signOut") {
          body = "signed out";
        }
        show(outId, text || body, false);
        user();
      } catch (e) {
        show(outId, errText(e), true);
      }
      busy(btn, false);
    };

    const si = $("accSignIn");
    const u = $("accUser");
    const us = $("accUsage");
    const sp = $("accSpace");
    const so = $("accSignOut");
    if (si) si.addEventListener("click", () => run("signIn", "accOut", si));
    if (u) u.addEventListener("click", () => run("getUser", "accOut", u));
    if (us) us.addEventListener("click", () => run("getMonthlyUsage", "accOut", us));
    if (sp) sp.addEventListener("click", () => run("space", "accOut", sp));
    if (so) so.addEventListener("click", () => run("signOut", "accOut", so));
  }

  function refresh() {
    const btn = $("refreshBtn");
    if (!btn) return;
    btn.addEventListener("click", async () => {
      setPill($("sdkState"), "checking…", "");
      const list = await models();
      await user();
      setPill($("sdkState"),
        list.length ? list.length + " models" : "SDK ready", "ok");
    });
  }

  // ------------------------------------------------------------------
  // start
  // ------------------------------------------------------------------
  tabs();
  signInButton();
  chatPanel();
  imagePanel();
  visionPanel();
  voicePanel();
  sttPanel();
  videoPanel();
  dataPanel();
  filesPanel();
  accountPanel();
  refresh();

  sdk()
    .then(async () => {
      setPill($("sdkState"), "SDK ready", "ok");
      const list = await models();
      if (list.length) {
        setPill($("sdkState"), list.length + " models", "ok");
      }
      await user();
      if (!window.__miaPuterBridgeOn) pollLoop();
    })
    .catch((e) => {
      setPill($("sdkState"), errText(e), "bad");
    });
}
