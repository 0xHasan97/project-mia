/**
 * Mia — the Puter operations.
 *
 * One place where everything Puter can do is written down.  The page
 * (ui/puter_app.js) and the bridge (ui/puter_bridge.py) both use it,
 * so the two never drift apart.
 *
 * Every name and every option comes from https://docs.puter.com/
 */

const SDK_URL = "https://js.puter.com/v2/";

let sdkPromise = null;
let sdkRef = null;

/**
 * Free the global "window.puter".
 *
 * An element with the id "puter" becomes the global "window.puter"
 * (DOM named access).  Streamlit gives a markdown heading the slug of
 * its text as id - so a heading that reads "Puter" would take the
 * global away from the SDK, which is called exactly that.  The SDK
 * would load and be useless.  The id is freed here.
 */
export function freeTheGlobal() {
  try {
    const el = document.getElementById("puter");
    if (el && el.tagName !== "SCRIPT") el.id = "mia-puter-heading";
  } catch (e) {
    /* nothing to free */
  }
}

/** True when the SDK is there and its modules are ready. */
export function isReady() {
  return !!(window.puter && window.puter.ai &&
            typeof window.puter.ai.chat === "function");
}

/**
 * The SDK, loaded once.
 *
 * The SDK builds itself in two steps: the object "window.puter"
 * appears first, the modules (ai, fs, kv, auth) a moment later.
 */
export function sdk() {
  freeTheGlobal();
  if (sdkRef && sdkRef.ai) return Promise.resolve(sdkRef);
  if (isReady()) {
    sdkRef = window.puter;
    return Promise.resolve(sdkRef);
  }
  if (sdkPromise) return sdkPromise;
  sdkPromise = new Promise((resolve, reject) => {
    const started = Date.now();

    const wait = () => {
      if (isReady()) {
        // Keep the instance: an element with the id "puter" could
        // take the global away later, and the SDK must keep working.
        sdkRef = window.puter;
        try {
          sdkRef.quiet = true;
        } catch (e) {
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
  if (typeof res.text === "string") return res.text;
  const msg = res.message || (res.choices && res.choices[0] &&
                             res.choices[0].message);
  if (msg) {
    if (typeof msg.content === "string") return msg.content;
    if (Array.isArray(msg.content)) {
      return msg.content
        .map((c) => (typeof c === "string" ? c : (c.text || "")))
        .join("");
    }
  }
  try {
    return JSON.stringify(res);
  } catch (_) {
    return String(res);
  }
}

/**
 * Run one Puter operation.
 *
 * The names are the ones of the documentation: chat, txt2img, img2txt,
 * txt2speech, speech2txt, txt2vid, speech2speech, listModels,
 * listModelProviders and the store (kv_*) and the files (fs_*).
 */
export async function call(op, args) {
  const puter = await sdk();
  args = args || {};
  switch (op) {
    case "chat": {
      const opts = Object.assign({}, args.options || {});
      if (args.model) opts.model = args.model;
      const res = await puter.ai.chat(args.messages, opts);
      return { text: chatText(res) };
    }
    case "txt2img": {
      const opts = Object.assign({}, args.options || {});
      if (args.model) opts.model = args.model;
      if (args.ratio) {
        const parts = String(args.ratio).split(":");
        opts.ratio = { w: Number(parts[0]) || 1, h: Number(parts[1]) || 1 };
      }
      if (args.test) opts.test_mode = true;
      const img = await puter.ai.txt2img(args.prompt, opts);
      return {
        dataUrl: await toDataUrl(img),
        width: img && img.width ? img.width : 0,
        height: img && img.height ? img.height : 0,
        src: img && img.src ? img.src : "",
      };
    }
    case "img2txt": {
      const res = await puter.ai.img2txt(args.source);
      return { text: typeof res === "string" ? res : chatText(res) };
    }
    case "txt2speech": {
      const opts = Object.assign({}, args.options || {});
      if (args.provider) opts.provider = args.provider;
      if (args.voice) opts.voice = args.voice;
      if (args.test) opts.test_mode = true;
      const audio = await puter.ai.txt2speech(args.text, opts);
      return { dataUrl: await toDataUrl(audio) };
    }
    case "speech2txt": {
      const res = await puter.ai.speech2txt(args.source);
      return { text: res && res.text ? res.text : chatText(res) };
    }
    case "txt2vid": {
      const opts = Object.assign({}, args.options || {});
      if (args.model) opts.model = args.model;
      if (args.test) opts.test_mode = true;
      const video = await puter.ai.txt2vid(args.prompt, opts);
      return { dataUrl: await toDataUrl(video) };
    }
    case "speech2speech": {
      const opts = Object.assign({}, args.options || {});
      if (args.voice) opts.voice = args.voice;
      const audio = await puter.ai.speech2speech(args.source, opts);
      return { dataUrl: await toDataUrl(audio) };
    }
    case "listModels": {
      const models = await puter.ai.listModels();
      return { models: models || [] };
    }
    case "listModelProviders": {
      const providers = await puter.ai.listModelProviders();
      return { providers: providers || [] };
    }
    case "ttsEngines": {
      const engines = await puter.ai.txt2speech.listEngines();
      return { engines: engines || [] };
    }
    case "ttsVoices": {
      const voices = await puter.ai.txt2speech.listVoices();
      return { voices: voices || [] };
    }
    case "kv_set": {
      await puter.kv.set(args.key, args.value);
      return { ok: true, key: args.key };
    }
    case "kv_get": {
      const value = await puter.kv.get(args.key);
      return { value: value === undefined ? null : value };
    }
    case "kv_list": {
      const items = await puter.kv.list();
      return { items: items || [] };
    }
    case "kv_del": {
      await puter.kv.del(args.key);
      return { ok: true, key: args.key };
    }
    case "fs_write": {
      const item = await puter.fs.write(args.path, args.data);
      return { path: item && item.path ? item.path : args.path };
    }
    case "fs_read": {
      const blob = await puter.fs.read(args.path);
      return { text: await blob.text() };
    }
    case "fs_list": {
      const items = await puter.fs.readdir(args.path || "/");
      return { items: items || [] };
    }
    case "fs_delete": {
      await puter.fs.delete(args.path);
      return { ok: true, path: args.path };
    }
    case "signIn": {
      const result = await puter.auth.signIn();
      return { ok: true, result: result || {} };
    }
    case "signOut": {
      await puter.auth.signOut();
      return { ok: true };
    }
    case "isSignedIn": {
      return { signedIn: !!puter.auth.isSignedIn() };
    }
    case "getUser": {
      const user = await puter.auth.getUser();
      return { user: user || {} };
    }
    case "getMonthlyUsage": {
      const usage = await puter.auth.getMonthlyUsage();
      return { usage: usage || {} };
    }
    case "space": {
      const space = await puter.fs.space();
      return { space: space || {} };
    }
    default:
      throw new Error("unknown operation: " + op);
  }
}

export { errText, toDataUrl, chatText };
