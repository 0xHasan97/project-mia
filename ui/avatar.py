"""Mia's 3D avatar.

Two ways to draw Mia:

* a **procedural character** - spheres and boxes, built in code, used
  when no model is chosen (and as the fallback if a model fails to
  load),
* a **real MMD model** (``.pmx`` + textures) from the ``models/``
  folder.  These carry rigged bones and 51 face morphs, including the
  Japanese vowels ``あ`` ``い`` ``う`` ``え`` ``お`` - perfect visemes
  for lip sync - and ``まばたき`` for blinking.

Three rules shape the code:

* **Streamlit's sanitizer drops any ``<script>`` whose body contains a
  ``<`` followed by a letter.**  Every comparison in the JavaScript
  below therefore has a space around the ``<``, and no HTML string is
  ever built inside the script.  ``test_suite.py`` enforces this.
* **The avatar is driven from two sides.**  The page (the live call
  client) talks to it directly through ``window.miaAvatar``; the app
  talks to it through ``core.avatar_state`` and the
  ``/_mia/avatar_state`` route, which the browser polls.
* **The same scene code is used twice**: in the main page (the small
  avatar in the corner) and inside the live call component (the big
  one).  The component lives in a shadow root, so the scene looks into
  every shadow root of the page to find its canvas.
"""

from __future__ import annotations

from pathlib import Path

from core.model_files import kind_of
from urllib.parse import quote
import os
import re

import streamlit as st

#: Where the 3D models live (see ``tools/prepare_avatars.py``).
MODELS_DIR = Path(__file__).resolve().parent.parent / "models" / "avatars"

#: three.js as an ES module.  r171 is the last release that ships the
#: classic MMD addons (they were removed in r172) and they work with
#: the ordinary WebGL renderer.
THREE_VERSION = "0.171.0"
THREE_BASE = f"https://unpkg.com/three@{THREE_VERSION}"
THREE_CDN_URL = f"{THREE_BASE}/build/three.module.js"
THREE_CDN_ADDONS = f"{THREE_BASE}/examples/jsm/"

#: Mia ships three.js **with herself** (``assets/three``).  The 3D
#: avatar therefore also works without a network - on a train, in a
#: hotel, wherever.  If the local copy is missing the CDN is used.
THREE_LOCAL = "/_mia/assets/three"
THREE_URL = f"{THREE_LOCAL}/build/three.module.js"
THREE_ADDONS = f"{THREE_LOCAL}/examples/jsm/"
MMD_LOADER_URL = f"{THREE_ADDONS}loaders/MMDLoader.js"
GLTF_LOADER_URL = f"{THREE_ADDONS}loaders/GLTFLoader.js"
VRM_LOADER_URL = f"{THREE_LOCAL}/examples/jsm/three-vrm.module.js"
VRM_CDN_URL = ("https://unpkg.com/@pixiv/three-vrm@3.6.0/lib/"
               "three-vrm.module.js")

#: How long the browser waits for three.js before falling back to the
#: flat 2D face.
THREE_TIMEOUT_MS = 15000

#: The route the models are served from.
MODEL_ROUTE = "/_mia/models"

#: Readable names for the model folders.
FOLDER_LABELS = {
    "ailian": "艾莲 (Ailian)",
    "bainisi": "柏妮思 (Bainisi)",
    "canglu": "苍鹭·托特 (Canglu)",
    "jian": "简 (Jian)",
    "kaisa": "凯撒 (Kaisa)",
    "lixi": "里希 (Lixi)",
    "maid": "星临者 (Maid)",
    "weiweian": "薇薇安 (Weiweian)",
    "yaojianyin": "耀嘉音 (Yaojiayin)",
    "yaojianyin2": "耀嘉音 2 (Yaojiayin)",
}

#: The folders used to be called with short names.  A memory file from
#: an older version still points to them, so they are translated.
LEGACY_IDS = {
    "jian": "简",
    "ailian": "艾莲",
    "bainisi": "柏妮思",
    "kaisa": "凯撒",
    "lixi": "里希",
    "maid": "星临者",
    "weiweian": "薇薇安",
    "yaojianyin": "耀嘉音",
    "yaojianyin2": "耀嘉音 2",
    "canglu": "苍鹭·托特 (白)",
}


# --------------------------------------------------------------------------
# The model catalogue
# --------------------------------------------------------------------------

#: The file that holds the name of an uploaded model.
META_FILE = "mia_model.json"


def model_meta(folder: Path) -> dict:
    """The metadata of a model folder (name, uploaded, ...)."""
    path = Path(folder) / META_FILE
    try:
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


#: The suffixes that hold a model file.
MODEL_SUFFIXES = (".pmx", ".pmd", ".vrm", ".glb", ".gltf")


def _model_files(folder: Path) -> list[Path]:
    """Every model file in a folder.

    One walk over the folder instead of one ``rglob`` per suffix:
    ``rglob`` walks the whole tree again for every suffix, and the
    texture folders of the models made that the most expensive call in
    the whole app.
    """
    found: list[Path] = []
    stack = [folder]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(Path(entry.path))
                elif entry.name.lower().endswith(MODEL_SUFFIXES):
                    found.append(Path(entry.path))
            except OSError:
                continue
    return sorted(found)


def _catalogue_stamp() -> tuple:
    """A cheap fingerprint of the model library.

    The folders and their mtimes are enough: adding, removing or
    replacing a model changes the mtime of its folder.
    """
    try:
        entries = sorted(os.scandir(MODELS_DIR), key=lambda e: e.name)
    except OSError:
        return ()
    out = []
    for entry in entries:
        try:
            if entry.is_dir(follow_symlinks=False):
                out.append((entry.name, entry.stat().st_mtime_ns))
        except OSError:
            continue
    return tuple(out)


#: The cached catalogue.  It was rebuilt four times per rerun and
#: walked the whole texture tree every time - more than half of the
#: time of a page.
_CATALOGUE: dict = {"stamp": None, "value": []}


def list_models() -> list[dict]:
    """Every 3D model Mia can wear.

    Each entry has an ``id`` (the folder name), the ``file`` name of
    the model, the ``kind`` of loader it needs and a readable
    ``label``.
    """
    stamp = _catalogue_stamp()
    if _CATALOGUE["stamp"] == stamp and _CATALOGUE["value"]:
        return _CATALOGUE["value"]
    out: list[dict] = []
    if not MODELS_DIR.exists():
        _CATALOGUE["stamp"] = stamp
        _CATALOGUE["value"] = out
        return out
    for folder in sorted(MODELS_DIR.iterdir()):
        if not folder.is_dir():
            continue
        files = _model_files(folder)
        meta = model_meta(folder)
        for model in files:
            relative = model.relative_to(MODELS_DIR).as_posix()
            label = meta.get("label") or FOLDER_LABELS.get(folder.name,
                                                            folder.name)
            if len(files) > 1 and folder.name not in LEGACY_IDS:
                # two variants of the same character (e.g. two outfits)
                match = re.search(r"([一-鿿]{1,2}衣)", model.stem)
                suffix = match.group(1) if match else model.stem[-6:]
                label = f"{label} - {suffix}"
            out.append({
                "id": folder.name,
                "file": relative,
                "kind": kind_of(model),
                "label": label,
                "uploaded": bool(meta.get("uploaded")),
                "url": MODEL_ROUTE + "/" + quote(relative),
            })
    _CATALOGUE["stamp"] = stamp
    _CATALOGUE["value"] = out
    return out


def model_by_id(model_id: str) -> dict | None:
    """The catalogue entry of one model."""
    for entry in list_models():
        if entry["id"] == model_id:
            return entry
    return None


def current_model() -> dict | None:
    """The model Mia is wearing (from the memory file)."""
    from core import memory as memory_mod
    mem = memory_mod.load()
    model_id = mem.get("avatar_model", "")
    if not model_id:
        return None
    entry = model_by_id(model_id)
    if entry:
        return entry
    # an older memory file: the folders have been renamed
    legacy = LEGACY_IDS.get(model_id)
    if legacy:
        entry = model_by_id(legacy)
        if entry:
            mem["avatar_model"] = legacy
            try:
                memory_mod.save(mem)
            except Exception:  # noqa: BLE001
                pass
            return entry
    return None


def current_model_url() -> str:
    """The URL of the model Mia is wearing ("" for the procedural one)."""
    entry = current_model()
    return entry["url"] if entry else ""


def current_model_kind() -> str:
    """Which loader the model Mia is wearing needs ("" = procedural)."""
    entry = current_model()
    return entry.get("kind", "") if entry else ""


# --------------------------------------------------------------------------
# Styling
# --------------------------------------------------------------------------

AVATAR_CSS = """
#mia-avatar-dock {
  position: fixed; right: 16px; bottom: 84px; width: 182px; height: 198px;
  z-index: 25; pointer-events: none; user-select: none;
  transition: opacity .25s ease, transform .25s ease;
}
#mia-avatar-dock canvas {
  width: 100%; height: 168px; display: block;
  filter: drop-shadow(0 10px 22px rgba(0,0,0,.45));
}
#mia-avatar-dock[data-hidden="1"] { opacity: 0; transform: translateY(14px); }
#mia-avatar-dock-label {
  position: absolute; left: 50%; bottom: 0; transform: translateX(-50%);
  font: 600 10.5px/1 -apple-system, 'Segoe UI', sans-serif; letter-spacing: .4px;
  text-transform: uppercase; color: #cfd6ff; background: rgba(20,24,48,.72);
  border: 1px solid rgba(120,150,255,.28); border-radius: 999px;
  padding: 4px 9px; white-space: nowrap; backdrop-filter: blur(6px);
}
#mia-avatar-dock[data-state="speaking"] #mia-avatar-dock-label { color: #9dffd8;
  border-color: rgba(110,231,168,.4); }
#mia-avatar-dock[data-state="listening"] #mia-avatar-dock-label { color: #8fd8ff;
  border-color: rgba(110,190,255,.4); }
#mia-avatar-dock[data-state="thinking"] #mia-avatar-dock-label { color: #e2c8ff;
  border-color: rgba(180,140,255,.4); }
body.mia-modal-open #mia-avatar-dock { display: none !important; }
@media (max-width: 900px) { #mia-avatar-dock { display: none; } }
"""

# --------------------------------------------------------------------------
# Markup
# --------------------------------------------------------------------------

DOCK_MARKUP = """
<div id="mia-avatar-dock" data-state="idle">
  <canvas id="mia-avatar-dock-canvas" data-mia-avatar="1"></canvas>
  <div id="mia-avatar-dock-label">Mia</div>
</div>
"""

#: The markup of the big preview on the "Mia's look" page.
PREVIEW_CSS = """
#mia-look-stage {
  position: relative; width: 100%; height: 460px; border-radius: 16px;
  background: radial-gradient(120% 90% at 50% 12%, #1b2145 0%, #0a0a0f 72%);
  border: 1px solid rgba(120,150,255,.22); overflow: hidden;
}
#mia-look-stage canvas {
  width: 100%; height: 100%; display: block; cursor: grab; touch-action: none;
}
#mia-look-stage canvas:active { cursor: grabbing; }
#mia-look-stage-label {
  position: absolute; left: 14px; bottom: 12px; font: 600 12px/1 -apple-system,
  'Segoe UI', sans-serif; letter-spacing: .4px; color: #cfd6ff;
  background: rgba(20,24,48,.72); border: 1px solid rgba(120,150,255,.28);
  border-radius: 999px; padding: 5px 11px; backdrop-filter: blur(6px);
}
#mia-look-hint {
  position: absolute; right: 14px; bottom: 12px; font: 500 11px/1
  -apple-system, 'Segoe UI', sans-serif; color: #9aa4cf;
  background: rgba(14,16,30,.6); border: 1px solid rgba(120,150,255,.16);
  border-radius: 999px; padding: 5px 10px;
}
@media (max-width: 700px) { #mia-look-stage { height: 340px; } }
"""


def preview_markup(canvas_id: str = "mia-look-canvas",
                   label: str = "") -> str:
    """The markup of the big preview (a canvas the user can turn)."""
    return (
        "<div id=\"mia-look-stage\">"
        "<canvas id=\"" + canvas_id + "\" data-mia-avatar=\"1\"></canvas>"
        "<div id=\"mia-look-stage-label\">"
        + (label or "Mia") + "</div>"
        "<div id=\"mia-look-hint\">drag to turn &middot; scroll to zoom</div>"
        "</div>"
    )


# --------------------------------------------------------------------------
# The scene
#
# NOTE: no "<" immediately followed by a letter may appear in any string
# below - Streamlit would drop the whole script.
# --------------------------------------------------------------------------

SCENE_JS = r"""
(function () {
  "use strict";

  var CFG = {
    state: "idle",
    mood: "neutral",
    labelText: "",
    framing: "portrait",
    mouthTarget: 0,
    mouthPeak: 0,
    lastMouth: 0,
    nextBlink: 1500,
    blinkUntil: 0,
    poll: true,
    sticky: false,
    clientId: "",
    stateAt: 0,
    modelUrl: "",
    modelKind: "",
    dict: {}
  };

  var opts = window.MIA_AVATAR_OPTIONS || {};
  if (opts.canvasId) { CFG.canvasId = opts.canvasId; }
  if (opts.labelId) { CFG.labelId = opts.labelId; }
  if (opts.labelText) { CFG.labelText = String(opts.labelText); }
  if (opts.framing) { CFG.framing = String(opts.framing); }
  if (opts.poll === false) { CFG.poll = false; }
  if (opts.state) { CFG.state = opts.state; }
  if (opts.model) { CFG.modelUrl = opts.model; }
  if (opts.modelKind) { CFG.modelKind = opts.modelKind; }
  // Every browser gets its own id, so a new tab starts with a clean
  // avatar instead of the state of the previous session.
  CFG.clientId = "mia-" + Math.random().toString(36).slice(2) + "-" +
    String(Date.now());
  CFG.stateAt = tnow();

  function tnow() {
    return (window.performance && window.performance.now)
      ? window.performance.now() : Date.now();
  }

  // Streamlit renders its v2 components inside a shadow root, so the
  // avatar of the live call is not reachable with a plain
  // document.getElementById.  These helpers look into every shadow root
  // of the page.
  function eachRoot(fn) {
    var all = document.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) {
      if (all[i].shadowRoot) { fn(all[i].shadowRoot); }
    }
  }

  function deepById(id) {
    var direct = document.getElementById(id);
    if (direct) { return direct; }
    var found = null;
    eachRoot(function (root) {
      if (found) { return; }
      var el = root.getElementById ? root.getElementById(id)
        : root.querySelector("#" + id);
      if (el) { found = el; }
    });
    return found;
  }

  function deepQueryAll(selector) {
    var out = [];
    var direct = document.querySelectorAll(selector);
    for (var i = 0; i < direct.length; i++) { out.push(direct[i]); }
    eachRoot(function (root) {
      var inner = root.querySelectorAll(selector);
      for (var j = 0; j < inner.length; j++) { out.push(inner[j]); }
    });
    return out;
  }

  function findCanvas() {
    if (CFG.canvasId) {
      // A scene that was told which canvas to use must never take a
      // different one - two scenes on one canvas would fight over it.
      return deepById(CFG.canvasId);
    }
    var all = deepQueryAll("canvas[data-mia-avatar]");
    if (all.length) { return all[0]; }
    return null;
  }

  var LABELS = {
    idle: "Mia", listening: "Listening", thinking: "Thinking",
    speaking: "Speaking", happy: "Hi there", offline: "Offline"
  };

  function paintLabel() {
    var el = CFG.labelId ? deepById(CFG.labelId)
      : deepById("mia-avatar-label");
    // A preview shows the name of the model, the dock shows the state.
    if (el) {
      el.textContent = CFG.labelText
        || (LABELS[CFG.state] || CFG.state);
    }
    var dock = deepById("mia-avatar-dock");
    if (dock) { dock.setAttribute("data-state", CFG.state); }
  }

  // ------------------------------------------------------------------
  // Modules
  // ------------------------------------------------------------------
  function installImportMap() {
    if (document.getElementById("mia-three-importmap")) { return; }
    var map = document.createElement("script");
    map.id = "mia-three-importmap";
    map.type = "importmap";
    // One three.js for the page *and* for the MMD loader - two
    // instances break the toon material.
    map.textContent = JSON.stringify({
      imports: {
        three: window.MIA_THREE_URL,
        "three/addons/": window.MIA_THREE_ADDONS,
      },
    });
    document.head.appendChild(map);
  }

  function loadThree() {
    installImportMap();
    // The local copy first - then the CDN, in case the local one is
    // not there (a release without the assets, for example).
    return import(window.MIA_THREE_URL).catch(function () {
      return import(window.MIA_THREE_CDN_URL);
    });
  }

  function loadMmdLoader() {
    return import(window.MIA_MMD_URL).then(function (mod) {
      return mod.MMDLoader;
    });
  }

  function loadGltfLoader() {
    return import(window.MIA_GLTF_URL).then(function (mod) {
      return mod.GLTFLoader;
    });
  }

  function loadVrmLoader() {
    return import(window.MIA_VRM_URL).catch(function () {
      return import(window.MIA_VRM_CDN_URL);
    }).then(function (mod) {
      return mod.VRMLoaderPlugin;
    });
  }

  // MMD, VRM and plain glTF models all end up as a normal three.js
  // scene - the rest of the avatar does not care which one it is.
  function loadModel(url, kind) {
    if (kind === "vrm") {
      // In three-vrm 3.x the VRM loader is a plug-in for the glTF
      // loader - it registers itself and the VRM ends up in
      // "gltf.userData.vrm".
      return loadGltfLoader().then(function (GLTFLoader) {
        var loader = new GLTFLoader();
        return loadVrmLoader().then(function (VRMLoaderPlugin) {
          loader.register(function (parser) {
            return new VRMLoaderPlugin(parser);
          });
          return loader.loadAsync(url);
        });
      }).then(function (gltf) {
        var vrm = gltf.userData ? gltf.userData.vrm : null;
        if (vrm && vrm.scene) {
          vrm.scene.userData.vrm = vrm;
          return vrm.scene;
        }
        if (gltf.scene) { return gltf.scene; }
        throw new Error("the VRM has no scene");
      });
    }
    if (kind === "gltf") {
      return loadGltfLoader().then(function (GLTFLoader) {
        var loader = new GLTFLoader();
        return loader.loadAsync(url);
      }).then(function (gltf) {
        if (gltf && gltf.scene) { return gltf.scene; }
        throw new Error("the model has no scene");
      });
    }
    return loadMmdLoader().then(function (MMDLoader) {
      var loader = new MMDLoader();
      return loader.loadAsync(url);
    });
  }

  // ------------------------------------------------------------------
  // Flat fallback - used when three.js cannot be loaded (offline).
  // ------------------------------------------------------------------
  function buildFallback(canvas) {
    var ctx = canvas.getContext("2d");
    var blinkUntil = 0;
    var nextBlink = tnow() + 1500;

    function draw() {
      if (!canvas.isConnected) { return; }
      var w = canvas.clientWidth || 160;
      var h = canvas.clientHeight || 160;
      if (canvas.width !== w * 2) {
        canvas.width = w * 2;
        canvas.height = h * 2;
      }
      ctx.setTransform(2, 0, 0, 2, 0, 0);
      ctx.clearRect(0, 0, w, h);
      var cx = w / 2;
      var cy = h / 2 - 6;
      var r = Math.min(w, h) * 0.34;

      var glow = ctx.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 1.7);
      glow.addColorStop(0, "rgba(120,170,255,.34)");
      glow.addColorStop(1, "rgba(120,170,255,0)");
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, w, h);

      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      var skin = ctx.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
      skin.addColorStop(0, "#f8e2d2");
      skin.addColorStop(1, "#d9b6a6");
      ctx.fillStyle = skin;
      ctx.fill();

      var t = tnow();
      if (t > nextBlink && t > blinkUntil) {
        blinkUntil = t + 130;
        nextBlink = t + 2600 + Math.random() * 3800;
      }
      var open = (t < blinkUntil) ? 0.1 : 1;

      ctx.fillStyle = "#ffffff";
      ctx.beginPath();
      ctx.ellipse(cx - r * 0.36, cy - r * 0.12, r * 0.17, r * 0.19 * open, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.ellipse(cx + r * 0.36, cy - r * 0.12, r * 0.17, r * 0.19 * open, 0, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = "#2fd0ff";
      ctx.beginPath();
      ctx.arc(cx - r * 0.36, cy - r * 0.12, r * 0.075 * open + 0.001, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(cx + r * 0.36, cy - r * 0.12, r * 0.075 * open + 0.001, 0, Math.PI * 2);
      ctx.fill();

      var mouth = CFG.mouthTarget;
      if (tnow() - CFG.lastMouth > 500) {
        mouth = 0.12 + 0.3 * Math.abs(Math.sin(t / 140));
      }
      ctx.fillStyle = "#8d3550";
      ctx.beginPath();
      ctx.ellipse(cx, cy + r * 0.44, r * 0.16, r * (0.03 + mouth * 0.16), 0, 0, Math.PI * 2);
      ctx.fill();

      requestAnimationFrame(draw);
    }
    draw();
  }

  // ------------------------------------------------------------------
  // The scene
  // ------------------------------------------------------------------
  function buildScene(canvas, THREE) {
    var scene = new THREE.Scene();
    var camera = new THREE.PerspectiveCamera(30, 1, 0.05, 400);
    camera.position.set(0, 0.02, 5.7);
    camera.lookAt(0, -0.4, 0);

    var renderer = new THREE.WebGLRenderer({
      canvas: canvas, alpha: true, antialias: true,
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);

    var hemi = new THREE.HemisphereLight(0xf2f4ff, 0x4a3a52, 0.5);
    scene.add(hemi);
    var key = new THREE.DirectionalLight(0xffedd6, 1.05);
    key.position.set(2.4, 3.2, 3.8);
    scene.add(key);
    var rim = new THREE.PointLight(0x8b5cff, 1.2, 16);
    rim.position.set(-2.9, 1.5, -2.0);
    scene.add(rim);
    var fill = new THREE.PointLight(0x43e0ff, 0.3, 13);
    fill.position.set(2.3, -1.5, 2.5);
    scene.add(fill);

    function resize() {
      var w = canvas.clientWidth || 160;
      var h = canvas.clientHeight || 160;
      if (w < 2 || h < 2) { return; }
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
    resize();
    window.addEventListener("resize", resize);

    var clock = new THREE.Clock();
    var active = null;   // the character that is currently drawn
    var state = {
      mouth: 0, bob: 0, yaw: 0, roll: 0, brow: 0, eye: 1, bounce: 0,
    };

    // ----------------------------------------------------------------
    // The model can be turned by the user
    // ----------------------------------------------------------------
    // Everything the user does (drag, wheel) is added on top of the
    // idle movement.  The model itself is turned, not the camera, so
    // the framing that every model calculates stays correct.
    var turntable = new THREE.Group();
    scene.add(turntable);

    var user = { yaw: 0, pitch: 0, zoom: 1 };
    var drag = null;

    function onDown(ev) {
      if (ev.button !== undefined && ev.button !== 0) { return; }
      drag = {x: ev.clientX, y: ev.clientY};
      try { canvas.setPointerCapture(ev.pointerId); } catch (e) {}
      canvas.style.cursor = "grabbing";
    }
    function onMove(ev) {
      if (!drag) { return; }
      var dx = ev.clientX - drag.x;
      var dy = ev.clientY - drag.y;
      drag.x = ev.clientX;
      drag.y = ev.clientY;
      user.yaw += dx * 0.011;
      user.pitch = Math.max(-0.9, Math.min(0.9, user.pitch + dy * 0.006));
    }
    function onUp(ev) {
      drag = null;
      canvas.style.cursor = "grab";
      try {
        if (ev && ev.pointerId !== undefined) {
          canvas.releasePointerCapture(ev.pointerId);
        }
      } catch (e) {}
    }
    function onWheel(ev) {
      ev.preventDefault();
      user.zoom = Math.max(0.45, Math.min(2.4, user.zoom + ev.deltaY * 0.0012));
    }

    if (CFG.interactive !== false) {
      canvas.style.cursor = "grab";
      canvas.style.touchAction = "none";
      canvas.addEventListener("pointerdown", onDown);
      canvas.addEventListener("pointermove", onMove);
      canvas.addEventListener("pointerup", onUp);
      canvas.addEventListener("pointercancel", onUp);
      canvas.addEventListener("pointerleave", onUp);
      canvas.addEventListener("wheel", onWheel, {passive: false});
    }

    function applyUser() {
      turntable.rotation.y = user.yaw;
      turntable.rotation.x = user.pitch;
      var scale = 1 / user.zoom;
      turntable.scale.set(scale, scale, scale);
    }

    function frame() {
      if (!canvas.isConnected) {
        window.removeEventListener("resize", resize);
        renderer.dispose();
        return;
      }
      if (document.hidden) {
        requestAnimationFrame(frame);
        return;
      }
      var t = clock.getElapsedTime();
      var now = tnow();

      // A reply that ended long ago must not keep the avatar talking.
      if (CFG.state === "speaking" && now - CFG.stateAt > 12000) {
        CFG.state = "idle";
        paintLabel();
      }

      var tgt = {
        mouth: 0.03,
        bob: Math.sin(t * 1.6) * 0.02,
        yaw: Math.sin(t * 0.5) * 0.12,
        roll: 0,
        brow: 0,
        eye: 1,
        bounce: 0,
      };

      if (CFG.state === "listening") {
        tgt.roll = 0.08;
        tgt.yaw = Math.sin(t * 0.8) * 0.06;
        tgt.eye = 1.07;
      } else if (CFG.state === "thinking") {
        tgt.yaw = Math.sin(t * 0.9) * 0.32;
        tgt.roll = -0.06;
        tgt.brow = 0.11;
        tgt.mouth = 0.07;
        tgt.bob = Math.sin(t * 2.2) * 0.012;
      } else if (CFG.state === "speaking") {
        tgt.mouth = mouthLevel(t);
        tgt.yaw = Math.sin(t * 2.4) * 0.045;
        tgt.bob = Math.sin(t * 3.1) * 0.014;
      } else if (CFG.state === "happy") {
        tgt.bounce = Math.abs(Math.sin(t * 3.4)) * 0.07;
        tgt.mouth = 0.24;
        tgt.eye = 0.9;
        tgt.brow = 0.05;
      } else if (CFG.state === "offline") {
        tgt.eye = 0.5;
        tgt.mouth = 0;
      }

      if (now > CFG.nextBlink && now > CFG.blinkUntil) {
        CFG.blinkUntil = now + 130;
        CFG.nextBlink = now + 2600 + Math.random() * 3800;
      }
      if (now < CFG.blinkUntil) { tgt.eye = 0.08; }

      state.mouth += (tgt.mouth - state.mouth)
        * (tgt.mouth > state.mouth ? 0.32 : 0.11);
      state.bob += (tgt.bob - state.bob) * 0.12;
      state.yaw += (tgt.yaw - state.yaw) * 0.1;
      state.roll += (tgt.roll - state.roll) * 0.1;
      state.brow += (tgt.brow - state.brow) * 0.12;
      state.eye += (tgt.eye - state.eye) * 0.28;
      state.bounce += (tgt.bounce - state.bounce) * 0.2;
      // The reported level is a slowly decaying peak, so a short burst
      // of speech does not disappear between two samples.
      CFG.mouthPeak += (CFG.mouthTarget - CFG.mouthPeak) * 0.05;

      if (active) { active.update(t, state, CFG, THREE); }
      applyUser();
      renderer.render(scene, camera);
      requestAnimationFrame(frame);
    }

    function mouthLevel(t) {
      if (tnow() - CFG.lastMouth < 500) {
        return CFG.mouthTarget;
      }
      var wobble = Math.sin(t * 11.3) * Math.sin(t * 4.1);
      return 0.12 + 0.42 * Math.abs(wobble);
    }

    return {
      scene: scene,
      camera: camera,
      canvas: canvas,
      THREE: THREE,
      turntable: turntable,
      user: user,
      setActive: function (controller) {
        if (active && active.dispose) { active.dispose(); }
        active = controller;
      },
      start: function () { requestAnimationFrame(frame); },
    };
  }

  // ------------------------------------------------------------------
  // The procedural character
  // ------------------------------------------------------------------
  function buildProcedural(ctx) {
    var THREE = ctx.THREE;
    var scene = ctx.scene;
    var camera = ctx.camera;

    var skinMat = new THREE.MeshStandardMaterial({
      color: 0xf0c3a4, roughness: 0.55, metalness: 0.0
    });
    var hairMat = new THREE.MeshStandardMaterial({
      color: 0x3a2f5c, roughness: 0.42, metalness: 0.2
    });
    var suitMat = new THREE.MeshStandardMaterial({
      color: 0x232c52, roughness: 0.52, metalness: 0.28
    });
    var collarMat = new THREE.MeshStandardMaterial({
      color: 0xe9edff, roughness: 0.34, metalness: 0.06
    });
    var whiteMat = new THREE.MeshStandardMaterial({
      color: 0xfdfdff, roughness: 0.16
    });
    var irisMat = new THREE.MeshStandardMaterial({
      color: 0x2fd0ff, emissive: 0x1e8fd6, emissiveIntensity: 2.1,
      roughness: 0.15
    });
    var pupilMat = new THREE.MeshStandardMaterial({
      color: 0x0b0d16, roughness: 0.2
    });
    var mouthMat = new THREE.MeshStandardMaterial({
      color: 0x8d3550, roughness: 0.45
    });
    var browMat = new THREE.MeshStandardMaterial({
      color: 0x3a2f5c, roughness: 0.5
    });
    var ringMat = new THREE.MeshBasicMaterial({
      color: 0x6fe4ff, transparent: true, opacity: 0.4
    });
    var glowMat = new THREE.MeshBasicMaterial({ color: 0x8be9ff });

    var root = new THREE.Group();
    (ctx.turntable || scene).add(root);

    var head = new THREE.Group();
    head.position.y = 0.62;
    root.add(head);

    var skull = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 40), skinMat);
    skull.scale.set(0.86, 1.0, 0.84);
    head.add(skull);

    var hair = new THREE.Mesh(
      new THREE.SphereGeometry(1.04, 48, 32, 0, Math.PI * 2, 0, Math.PI * 0.46),
      hairMat);
    hair.scale.set(0.9, 1.03, 0.88);
    hair.position.y = 0.02;
    head.add(hair);

    var fringe = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), hairMat);
    fringe.scale.set(0.58, 0.17, 0.26);
    fringe.position.set(0, 0.5, 0.58);
    fringe.rotation.x = -0.3;
    head.add(fringe);

    for (var s = -1; s <= 1; s += 2) {
      var lock = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 20), hairMat);
      lock.scale.set(0.26, 0.78, 0.44);
      lock.position.set(0.8 * s, -0.28, -0.14);
      lock.rotation.z = 0.14 * s;
      head.add(lock);
    }

    var eyes = [];
    var brows = [];
    for (var e = -1; e <= 1; e += 2) {
      var eye = new THREE.Group();
      eye.position.set(0.32 * e, 0.08, 0.6);
      var ball = new THREE.Mesh(new THREE.SphereGeometry(0.3, 32, 24), whiteMat);
      ball.scale.set(1, 0.84, 0.6);
      eye.add(ball);
      var iris = new THREE.Mesh(new THREE.CircleGeometry(0.115, 32), irisMat);
      iris.position.set(0, 0, 0.175);
      eye.add(iris);
      var pupil = new THREE.Mesh(new THREE.CircleGeometry(0.05, 24), pupilMat);
      pupil.position.set(0, 0, 0.182);
      eye.add(pupil);
      var spark = new THREE.Mesh(new THREE.CircleGeometry(0.028, 16), glowMat);
      spark.position.set(-0.04, 0.05, 0.186);
      eye.add(spark);
      head.add(eye);
      eyes.push(eye);

      var brow = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.05, 0.08), browMat);
      brow.position.set(0.32 * e, 0.42, 0.62);
      brow.rotation.z = -0.14 * e;
      head.add(brow);
      brows.push(brow);
    }

    var nose = new THREE.Mesh(new THREE.SphereGeometry(0.09, 20, 16), skinMat);
    nose.scale.set(0.9, 0.8, 1.2);
    nose.position.set(0, -0.14, 0.78);
    head.add(nose);

    var mouth = new THREE.Mesh(new THREE.SphereGeometry(1, 28, 20), mouthMat);
    mouth.scale.set(0.26, 0.08, 0.11);
    mouth.position.set(0, -0.38, 0.71);
    head.add(mouth);

    var bust = new THREE.Group();
    bust.position.y = -1.62;
    root.add(bust);

    var shoulders = new THREE.Mesh(
      new THREE.CapsuleGeometry(0.8, 0.6, 8, 32), suitMat);
    shoulders.scale.set(1.3, 1, 0.8);
    bust.add(shoulders);

    var collar = new THREE.Mesh(
      new THREE.TorusGeometry(0.48, 0.08, 12, 48), collarMat);
    collar.rotation.x = Math.PI / 2;
    collar.position.y = 0.9;
    bust.add(collar);

    var gem = new THREE.Mesh(new THREE.SphereGeometry(0.095, 20, 16), glowMat);
    gem.position.set(0, 0.4, 0.62);
    bust.add(gem);

    var gemLight = new THREE.PointLight(0x6fe4ff, 1.4, 3.2);
    gemLight.position.set(0, 0.4, 0.78);
    bust.add(gemLight);

    var ring = new THREE.Mesh(
      new THREE.TorusGeometry(1.5, 0.018, 10, 96), ringMat);
    ring.rotation.x = Math.PI / 2 + 0.14;
    ring.position.y = -1.25;
    root.add(ring);

    return {
      update: function (t, st, cfg) {
        head.rotation.y = st.yaw;
        head.rotation.z = st.roll;
        head.position.y = 0.62 + st.bob + st.bounce;
        bust.position.y = -1.62 + st.bounce * 0.55;
        bust.scale.set(1 + st.bounce * 0.2, 1, 1 + st.bounce * 0.2);
        mouth.scale.set(0.26, 0.08 + st.mouth * 0.24, 0.11 + st.mouth * 0.04);
        for (var i = 0; i < eyes.length; i++) {
          eyes[i].scale.y = st.eye;
          eyes[i].rotation.y = st.yaw * -0.35;
        }
        for (var b = 0; b < brows.length; b++) {
          brows[b].position.y = 0.42 + st.brow;
        }
        ring.rotation.z = t * 0.25;
        ring.rotation.y = Math.sin(t * 0.6) * 0.15;
        ringMat.opacity = 0.28 + 0.14 * Math.sin(t * 1.25);
        gemLight.intensity = 1.1 + 0.5 * Math.sin(t * 2.2);
      },
      dispose: function () { scene.remove(root); },
    };
  }

  // ------------------------------------------------------------------
  // A real MMD model
  // ------------------------------------------------------------------
  var VISEMES = ["あ", "い", "う", "え", "お"];
  var EXPRESSIONS = {
    happy: ["笑い", "にやり"],
    thinking: ["じと目", "真面目"],
    listening: ["にやり"],
  };

  function buildModel(ctx, mesh, kind) {
    var THREE = ctx.THREE;
    var scene = ctx.scene;
    var camera = ctx.camera;
    (ctx.turntable || scene).add(mesh);

    // The face morphs of the model.
    var morphTargets = [];
    mesh.traverse(function (obj) {
      if (obj.morphTargetDictionary) {
        morphTargets.push(obj);
      }
    });

    function setMorph(name, weight) {
      for (var i = 0; i < morphTargets.length; i++) {
        var obj = morphTargets[i];
        var index = obj.morphTargetDictionary[name];
        if (index === undefined) { continue; }
        var infl = obj.morphTargetInfluences;
        if (infl && infl[index] !== undefined) {
          infl[index] = weight;
        }
      }
    }

    function morphWeight(name) {
      for (var i = 0; i < morphTargets.length; i++) {
        var obj = morphTargets[i];
        var index = obj.morphTargetDictionary[name];
        if (index === undefined) { continue; }
        var infl = obj.morphTargetInfluences;
        if (infl && infl[index] !== undefined) { return infl[index]; }
      }
      return 0;
    }

    // The bones that let Mia move her head.  The names differ between
    // the formats - MMD uses the Japanese ones, Mixamo rigs use
    // "mixamorig:Head" - so the names are matched loosely.
    function findBone(names) {
      var found = null;
      mesh.traverse(function (obj) {
        if (found || !obj.isBone) { return; }
        var name = (obj.name || "").toLowerCase();
        for (var i = 0; i < names.length; i++) {
          var want = names[i].toLowerCase();
          if (name === want || name.indexOf(want) !== -1) {
            found = obj;
            break;
          }
        }
      });
      return found;
    }
    var headBone = findBone(["頭", "head", "Head"]);
    var neckBone = findBone(["首", "neck", "Neck"]);
    var bodyBone = findBone(["上半身", "upper", "body"]);

    // A VRM keeps its bones in the humanoid and names them in English.
    var vrmData = null;
    try {
      vrmData = mesh.userData ? mesh.userData.vrm : null;
    } catch (e) {}
    if (vrmData && vrmData.humanoid) {
      var raw = function (name) {
        try {
          return vrmData.humanoid.getRawBoneNode(name) ||
                 vrmData.humanoid.getNormalizedBoneNode(name);
        } catch (e) { return null; }
      };
      if (!headBone) { headBone = raw("head"); }
      if (!neckBone) { neckBone = raw("neck"); }
      if (!bodyBone) { bodyBone = raw("spine"); }
    }

    var restHead = new THREE.Vector3();
    var restNeck = new THREE.Vector3();
    var restBody = new THREE.Vector3();
    if (headBone) { headBone.getWorldPosition(restHead); }
    if (neckBone) { neckBone.getWorldPosition(restNeck); }
    if (bodyBone) { bodyBone.getWorldPosition(restBody); }

    // Frame the camera on the head.  The head bone sits at the neck
    // joint, so the face is about one unit above it - and a portrait
    // needs some room for the shoulders, otherwise the hair fills the
    // whole picture.
    //
    // MMD models have their own scale (about 14 units tall) and are
    // framed by that rule.  Every other format is measured: the head
    // bone when there is one, otherwise the whole model.
    var box = new THREE.Box3().setFromObject(mesh);
    var size = box.getSize(new THREE.Vector3());
    var centre = box.getCenter(new THREE.Vector3());

    if (kind === "mmd") {
      var mFocus = restHead.lengthSq() ? restHead.clone()
                                      : new THREE.Vector3(0, 12, 0);
      if (CFG.framing === "full") {
        // the whole model, not only the face - the big preview
        var fullCentre = box.getCenter(new THREE.Vector3());
        var fullRadius = Math.max(1, size.length() * 0.5);
        var fullDist = (fullRadius /
          Math.tan(camera.fov * Math.PI / 360)) * 1.15;
        camera.position.set(fullCentre.x, fullCentre.y + size.y * 0.04,
                            fullCentre.z + fullDist);
        camera.lookAt(fullCentre.x, fullCentre.y, fullCentre.z);
      } else {
        camera.position.set(mFocus.x, mFocus.y + 0.45, mFocus.z + 7.6);
        camera.lookAt(mFocus.x, mFocus.y + 0.65, mFocus.z);
      }
    } else if (restHead.lengthSq() && CFG.framing !== "full") {
      // a rig with real proportions (VRM): the head bone sits at the
      // base of the skull, so the face is a little above it
      var vFocus = restHead.clone();
      vFocus.y += size.y * 0.05;
      var dist = Math.max(0.6, size.y * 0.55);
      camera.position.set(vFocus.x, vFocus.y + size.y * 0.02, vFocus.z + dist);
      camera.lookAt(vFocus.x, vFocus.y, vFocus.z);
    } else {
      // no bones at all: show the whole model
      var radius = Math.max(0.2, size.length() * 0.5);
      var gDist = (radius / Math.tan(camera.fov * Math.PI / 360)) * 1.2;
      camera.position.set(centre.x, centre.y + size.y * 0.08, centre.z + gDist);
      camera.lookAt(centre.x, centre.y, centre.z);
    }

    // Mouth morphs are driven by one vowel at a time.
    var visemeIndex = 0;
    var morphState = {};
    for (var v = 0; v < VISEMES.length; v++) { morphState[VISEMES[v]] = 0; }
    morphState["▲"] = 0;
    morphState["まばたき"] = 0;

    // A VRM carries expressions instead of morphs.
    var vrmExpressions = null;
    try {
      if (vrmData && vrmData.expressionManager) {
        vrmExpressions = vrmData.expressionManager;
      }
    } catch (e) {}

    var expressionTarget = {};

    return {
      update: function (t, st, cfg) {
        // --- the head ---------------------------------------------------
        var sway = Math.sin(t * 0.7) * 0.06 + st.yaw * 0.35;
        var tilt = st.roll * 0.8;
        if (bodyBone) {
          bodyBone.rotation.x = sway * 0.35;
          bodyBone.rotation.z = tilt * 0.5;
        }
        if (neckBone) {
          neckBone.rotation.x = sway * 0.5;
          neckBone.rotation.z = tilt * 0.5;
        }
        if (headBone) {
          headBone.rotation.x = sway * 0.6;
          headBone.rotation.y = st.yaw * 0.8;
          headBone.rotation.z = tilt;
        }

        // --- blinking ---------------------------------------------------
        var blink = morphWeight("まばたき");
        var wantBlink = (tnow() < cfg.blinkUntil) ? 1 : 0;
        setMorph("まばたき", blink + (wantBlink - blink) * 0.5);

        // --- expressions ------------------------------------------------
        var names = EXPRESSIONS[cfg.state] || [];
        for (var key in expressionTarget) {
          if (names.indexOf(key) === -1) {
            expressionTarget[key] = 0;
          }
        }
        for (var n = 0; n < names.length; n++) {
          expressionTarget[names[n]] = 0.55;
        }
        for (var name in expressionTarget) {
          var current = morphWeight(name);
          setMorph(name, current + (expressionTarget[name] - current) * 0.08);
        }

        // --- the mouth (visemes) ----------------------------------------
        var level = st.mouth;
        if (vrmExpressions) {
          // A VRM has expressions instead of morphs: "aa" opens the
          // mouth, "ih" spreads the lips.
          try {
            vrmExpressions.setValue("aa", level * 0.8);
            vrmExpressions.setValue("ih", level * 0.25);
          } catch (e) {
            vrmExpressions = null;
          }
        } else {
          if (level > 0.05) {
            visemeIndex = (visemeIndex + 1) % VISEMES.length;
          }
          var active = VISEMES[visemeIndex];
          for (var i = 0; i < VISEMES.length; i++) {
            var wanted = (VISEMES[i] === active) ? level : 0;
            var have = morphWeight(VISEMES[i]);
            setMorph(VISEMES[i], have + (wanted - have) * 0.45);
          }
          var openNow = morphWeight("▲");
          setMorph("▲", openNow + (level * 0.75 - openNow) * 0.4);
        }

        // A slow breath keeps the model from looking frozen.
        mesh.position.y = Math.sin(t * 1.4) * 0.012;
      },
      dispose: function () { (ctx.turntable || scene).remove(mesh); },
    };
  }

  // ------------------------------------------------------------------
  // Public API
  // ------------------------------------------------------------------
  // The scene of the canvas that is currently running.
  var sceneRef = null;
  // How many scenes this page has started (for the tests).
  window.__miaScenes = window.__miaScenes || [];

  var api = {
    ready: false,
    mode: "pending",
    canvasId: CFG.canvasId || "",
    get state() { return CFG.state; },
    get modelUrl() { return CFG.modelUrl; },
    get modelKind() { return CFG.modelKind; },
    // The view the user made: the model can be turned and zoomed.
    get user() { return sceneRef ? sceneRef.user : null; },
    get scene() { return sceneRef ? sceneRef.scene : null; },
    get camera() { return sceneRef ? sceneRef.camera : null; },
    get canvas() { return sceneRef ? sceneRef.canvas : null; },
    turn: function (yaw, pitch) {
      if (!sceneRef) { return; }
      if (typeof yaw === "number") { sceneRef.user.yaw = yaw; }
      if (typeof pitch === "number") { sceneRef.user.pitch = pitch; }
    },
    zoom: function (factor) {
      if (!sceneRef) { return; }
      sceneRef.user.zoom = Math.max(0.45,
        Math.min(2.4, sceneRef.user.zoom + (Number(factor) || 0)));
    },
    setState: function (name, options) {
      if (!name) { return; }
      CFG.state = name;
      CFG.stateAt = tnow();
      if (options && options.sticky) { CFG.sticky = true; }
      if (options && options.mood) { CFG.mood = options.mood; }
      paintLabel();
    },
    setMood: function (mood) { CFG.mood = mood; },
    mouth: function (level) {
      var v = Number(level) || 0;
      CFG.mouthTarget = v < 0 ? 0 : (v > 1 ? 1 : v);
      if (CFG.mouthTarget > CFG.mouthPeak) { CFG.mouthPeak = CFG.mouthTarget; }
      CFG.lastMouth = tnow();
      if (v > 0.03 && CFG.state === "idle") {
        CFG.state = "speaking";
        CFG.stateAt = tnow();
        paintLabel();
      }
    },
    pulse: function () { CFG.state = "happy"; paintLabel(); },
    level: function () { return CFG.mouthPeak; },
    show: function (visible) {
      var dock = deepById("mia-avatar-dock");
      if (!dock) { return; }
      dock.setAttribute("data-hidden", visible ? "0" : "1");
    },
    hide: function () { api.show(false); },
    label: paintLabel,
  };
  // There can be several scenes on one page: the small one in the
  // corner, the big one of the live call and the preview of the look
  // page.  They used to fight over one global - the last one that was
  // loaded took the name, and the others could not be reached any
  // more.  Every scene gets its own place now.
  window.miaAvatars = window.miaAvatars || {};
  if (CFG.canvasId) {
    window.miaAvatars[CFG.canvasId] = api;
  }
  // The scenes of the canvases that are gone are thrown out - the
  // look page gives every model its own canvas.
  try {
    for (var oldKey in window.miaAvatars) {
      var oldApi = window.miaAvatars[oldKey];
      if (oldApi && oldApi.canvas && !oldApi.canvas.isConnected) {
        delete window.miaAvatars[oldKey];
      }
    }
  } catch (e) {}
  // "window.miaAvatar" means the avatar of the page - the one in the
  // corner.  A preview does not take that name away from it.
  if (CFG.canvasId === "mia-avatar-dock-canvas" || !window.miaAvatar) {
    window.miaAvatar = api;
  }
  window.miaAvatarFor = function (id) {
    if (!id) { return window.miaAvatar; }
    if (window.miaAvatars && window.miaAvatars[id]) {
      return window.miaAvatars[id];
    }
    // The look page gives every model its own canvas (the name ends
    // with a digest), so a part of the name is enough.
    if (window.miaAvatars) {
      for (var key in window.miaAvatars) {
        if (key.indexOf(id) === 0) { return window.miaAvatars[key]; }
      }
    }
    return window.miaAvatar;
  };

  function poll() {
    if (!CFG.poll || CFG.sticky) { return; }
    fetch("/_mia/avatar_state?client=" + CFG.clientId, { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || !data.state) { return; }
        if (data.state !== CFG.state) {
          CFG.state = data.state;
          CFG.stateAt = tnow();
          paintLabel();
        }
      })
      .catch(function () { /* not running under mia_app - ignore */ });
  }

  function start() {
    var canvas = findCanvas();
    if (!canvas) { return false; }

    loadThree().then(function (THREE) {
      window.THREE = THREE;
      var ctx = buildScene(canvas, THREE);
      sceneRef = ctx;
      window.__miaScenes.push(canvas.id);
      if (CFG.modelUrl) {
        loadModel(CFG.modelUrl, CFG.modelKind)
          .then(function (mesh) {
            ctx.setActive(buildModel(ctx, mesh, CFG.modelKind));
            api.mode = "model";
            api.ready = true;
            ctx.start();
            console.log("[mia-avatar] model ready:", CFG.modelUrl);
          })
          .catch(function (err) {
            console.warn("[mia-avatar] the model failed to load", err);
            ctx.setActive(buildProcedural(ctx));
            api.mode = "procedural";
            api.ready = true;
            ctx.start();
          });
      } else {
        ctx.setActive(buildProcedural(ctx));
        api.mode = "procedural";
        api.ready = true;
        ctx.start();
      }
      return true;
    }).catch(function (err) {
      console.warn("[mia-avatar] three.js could not be loaded", err);
      buildFallback(canvas);
      api.ready = true;
      api.mode = "2d";
    });
    return true;
  }

  var waited = 0;
  var timer = setInterval(function () {
    waited = waited + 250;
    var canvas = findCanvas();
    if (canvas) {
      clearInterval(timer);
      start();
      return;
    }
    if (waited > %TIMEOUT%) {
      clearInterval(timer);
    }
  }, 250);

  paintLabel();
  setInterval(poll, 600);
  console.log("[mia-avatar] loaded");
})();
"""


def scene_js(timeout_ms: int = THREE_TIMEOUT_MS) -> str:
    """The scene code with the timeout filled in."""
    return SCENE_JS.replace("%TIMEOUT%", str(int(timeout_ms)))


# --------------------------------------------------------------------------
# Public helpers
# --------------------------------------------------------------------------

def _js_text(value: str) -> str:
    """Text that is safe to put between two quotes in JavaScript."""
    text = value or ""
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    text = text.replace("\n", " ").replace("\r", " ")
    return text


def _options(state: str, poll: bool, model_url: str,
             model_kind: str = "", canvas_id: str = "mia-avatar-dock-canvas",
             label_id: str = "mia-avatar-dock-label",
             interactive: bool = True, label_text: str = "",
             framing: str = "portrait") -> str:
    return (
        "window.MIA_AVATAR_OPTIONS = { canvasId: \"" + canvas_id + "\","
        " labelId: \"" + label_id + "\","
        " state: \"" + state + "\", poll: " + ("true" if poll else "false")
        + ", model: \"" + (model_url or "") + "\""
        + ", modelKind: \"" + (model_kind or "") + "\""
        + ", labelText: \"" + _js_text(label_text) + "\""
        + ", framing: \"" + (framing or "portrait") + "\""
        + ", interactive: " + ("true" if interactive else "false") + " };"
        + "window.MIA_THREE_URL = \"" + THREE_URL + "\";"
        + "window.MIA_THREE_ADDONS = \"" + THREE_ADDONS + "\";"
        + "window.MIA_THREE_CDN_URL = \"" + THREE_CDN_URL + "\";"
        + "window.MIA_MMD_URL = \"" + MMD_LOADER_URL + "\";"
        + "window.MIA_GLTF_URL = \"" + GLTF_LOADER_URL + "\";"
        + "window.MIA_VRM_URL = \"" + VRM_LOADER_URL + "\";"
        + "window.MIA_VRM_CDN_URL = \"" + VRM_CDN_URL + "\";"
    )


def payload(state: str = "idle", poll: bool = True, model_url: str = "",
            model_kind: str = "") -> str:
    """The exact HTML that is injected into the page."""
    return (
        "<style>" + AVATAR_CSS + "</style>"
        + DOCK_MARKUP
        + "<script>" + _options(state, poll, model_url, model_kind) + scene_js()
        + "</" + "script>"
    )


def render(state: str = "idle", model_url: str = "",
           model_kind: str = "") -> None:
    """Render the small avatar in the corner of the page."""
    st.html(payload(state, True, model_url, model_kind),
            unsafe_allow_javascript=True)


def preview_payload(model_url: str = "", model_kind: str = "",
                    canvas_id: str = "mia-look-canvas",
                    label: str = "Mia") -> str:
    """The HTML of the big, turnable preview on the "Mia's look" page."""
    options = (
        "window.MIA_AVATAR_OPTIONS = { canvasId: \"" + canvas_id + "\","
        " labelId: \"mia-look-stage-label\","
        " state: \"idle\", poll: false,"
        " model: \"" + (model_url or "") + "\""
        ", modelKind: \"" + (model_kind or "") + "\""
        ", labelText: \"" + _js_text(label) + "\""
        ", framing: \"full\""
        ", interactive: true };"
        + "window.MIA_THREE_URL = \"" + THREE_URL + "\";"
        + "window.MIA_THREE_ADDONS = \"" + THREE_ADDONS + "\";"
        + "window.MIA_THREE_CDN_URL = \"" + THREE_CDN_URL + "\";"
        + "window.MIA_MMD_URL = \"" + MMD_LOADER_URL + "\";"
        + "window.MIA_GLTF_URL = \"" + GLTF_LOADER_URL + "\";"
        + "window.MIA_VRM_URL = \"" + VRM_LOADER_URL + "\";"
        + "window.MIA_VRM_CDN_URL = \"" + VRM_CDN_URL + "\";"
    )
    return (
        "<style>" + AVATAR_CSS + PREVIEW_CSS + "</style>"
        + preview_markup(canvas_id, label)
        + "<script>" + options + scene_js() + "</" + "script>"
    )


def load_three() -> None:
    """Make sure three.js is available in the page.

    The live call runs in a component.  Its canvas lives in a shadow
    root, but the script itself runs in the page, so the libraries are
    loaded once here and shared.
    """
    st.html(
        "<script>"
        "if (!document.getElementById('mia-three-importmap')) {"
        "  var m = document.createElement('script');"
        "  m.id = 'mia-three-importmap';"
        "  m.type = 'importmap';"
        "  m.textContent = JSON.stringify({imports: {"
        "    three: '" + THREE_URL + "',"
        "    'three/addons/': '" + THREE_ADDONS + "'"
        "  }});"
        "  document.head.appendChild(m);"
        "}"
        "</" + "script>",
        unsafe_allow_javascript=True)
