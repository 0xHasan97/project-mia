/**
 * Mia — real-time live call client (Streamlit CCv2 module).
 *
 * Exported as a default function taking the CCv2 `component` argument.
 * CCv2 injects the HTML directly into the app page, so all element lookups
 * are scoped to this component's root rather than a separate frame.
 *
 * The browser opens a WebSocket to Mia's own origin (`/_mia/live_ws`).
 * Mia proxies that socket to the Gemini Live API with the API key attached
 * server-side, so the key never reaches the page.
 */
export default function (component) {
  "use strict";

  const { parentElement } = component;
  // The payload arrives either as `component.data` or `component.args`,
  // depending on the Streamlit version.
  const payload = component.data || component.args || {};

  // Mia proxies to Gemini on the server; the browser never sees the key.
  const wsProto = location.protocol === "https:" ? "wss:" : "ws:";
  const WS_URL = wsProto + "//" + location.host + "/_mia/live_ws";

  const IN_RATE = 16000;
  const OUT_RATE = 24000;
  const CHUNK = 2048;
  const MODEL = (payload && payload.model) || "gemini-3.1-flash-live-preview";
  // The voice the user picked in the call panel (or in the Voices page).
  // Without it the API always answers with its default voice.
  const VOICE = (payload && payload.voice) || "";
  // The persona plus the description of the voice.  The live models of
  // the 3.x family ignore the configured speaker (a known bug), so the
  // voice has to be part of the instruction as well.
  const SYSTEM = (payload && payload.instruction) || "";

  const scope = parentElement || document;
  const el = (id) => scope.querySelector("#" + id);

  const btn = el("startBtn");
  const ring = el("ring");
  const meterBar = el("meterBar");
  const statusEl = el("status");
  const logEl = el("log");
  const emptyEl = el("empty");
  const sayInput = el("sayInput");
  const sayBtn = el("sayBtn");

  if (!btn) return;

  let ws = null;
  // The socket while it is still connecting.  It has to be reachable
  // right away, otherwise a call that hangs while connecting cannot be
  // cancelled - and the session on the server would stay alive.
  let pendingSock = null;
  let connecting = false;
  // Set when the user ends the call.  A socket that closes after that
  // is not a failure, it is the answer to the request - otherwise the
  // page would say "Call failed" after a normal hang up.
  let cancelRequested = false;
  let micStream = null;
  let micCtx = null;
  let procNode = null;
  let playCtx = null;
  let masterGain = null;
  let analyser = null;
  let levelData = null;
  let mouthTimer = null;
  let nextPlayTime = 0;
  let running = false;
  let setupDone = false;
  let speaking = false;
  let lastVoiceAt = 0;
  let endTurnTimer = null;

  function setStatus(text, kind) {
    if (!statusEl) return;
    statusEl.textContent = text;
    statusEl.className = "status " + (kind || "");
  }

  function hideEmpty() {
    if (emptyEl && emptyEl.parentNode) emptyEl.remove();
  }

  function addTurn(who, text) {
    if (!logEl || !text) return;
    hideEmpty();
    const last = logEl.lastElementChild;
    const cls = who === "Mia" ? "mia" : "you";
    if (last && last.dataset && last.dataset.who === who &&
        !last.dataset.closed) {
      last.textContent += text;
    } else {
      const d = document.createElement("div");
      d.className = "turn " + cls;
      d.dataset.who = who;
      d.textContent = text;
      logEl.appendChild(d);
    }
    logEl.scrollTop = logEl.scrollHeight;
  }

  function closeBubble() {
    const last = logEl && logEl.lastElementChild;
    if (last && last.dataset) last.dataset.closed = "1";
  }

  // ---- the 3D avatar --------------------------------------------------
  // The scene is built by the prelude that ships with this component,
  // so the avatar API lives in this iframe's window.
  function avatar() {
    return window.miaAvatar || null;
  }

  function avatarState(name) {
    const av = avatar();
    if (av) {
      av.setState(name, { sticky: true });
    }
  }

  // ---- audio playback -------------------------------------------------
  function ensurePlayCtx() {
    if (!playCtx) {
      playCtx = new (window.AudioContext || window.webkitAudioContext)();
      // The analyser is what makes the avatar's mouth move with the
      // voice instead of guessing from the text.
      analyser = playCtx.createAnalyser();
      analyser.fftSize = 512;
      levelData = new Uint8Array(analyser.fftSize);
      masterGain = playCtx.createGain();
      masterGain.connect(analyser);
      analyser.connect(playCtx.destination);
      // A small diagnostic hook: the audio graph is invisible from the
      // outside, and a silent avatar is hard to debug without it.
      try {
        const w = (scope && scope.defaultView) || window;
        w.__miaCall = {
          ctx: playCtx,
          analyser: analyser,
          voice: VOICE,
          model: MODEL,
          instruction: SYSTEM,
          get level() {
            if (!analyser || !levelData) { return -1; }
            analyser.getByteTimeDomainData(levelData);
            let sum = 0;
            for (let i = 0; i < levelData.length; i++) {
              const v = (levelData[i] - 128) / 128;
              sum += v * v;
            }
            return Math.sqrt(sum / levelData.length);
          },
        };
      } catch (e) { /* ignore */ }
    }
    if (playCtx.state === "suspended") playCtx.resume();
    return playCtx;
  }

  function mouthLoop() {
    if (playCtx && playCtx.state === "suspended") {
      // Chrome suspends a context that was created without a user
      // gesture; the avatar would stay silent until it runs again.
      try { playCtx.resume(); } catch (e) { /* ignore */ }
    }
    if (analyser && levelData) {
      analyser.getByteTimeDomainData(levelData);
      let sum = 0;
      for (let i = 0; i < levelData.length; i++) {
        const v = (levelData[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / levelData.length);
      const av = avatar();
      if (av) {
        av.mouth(Math.min(1, rms * 7));
      }
    }
    mouthTimer = setTimeout(mouthLoop, 55);
  }

  function playPcm(b64) {
    const ctx = ensurePlayCtx();
    const bin = atob(b64);
    // Int16Array requires an even byte count; drop a trailing odd byte
    // rather than throwing a RangeError mid-call.
    const bytes = bin.length - (bin.length % 2);
    if (!bytes) return;

    const buf = new ArrayBuffer(bytes);
    const view = new Uint8Array(buf);
    for (let i = 0; i < bytes; i++) view[i] = bin.charCodeAt(i);

    const src = new Int16Array(buf);
    if (!src.length) return;

    const audioBuf = ctx.createBuffer(1, src.length, OUT_RATE);
    const ch = audioBuf.getChannelData(0);
    for (let i = 0; i < src.length; i++) ch[i] = src[i] / 32768;

    const node = ctx.createBufferSource();
    node.buffer = audioBuf;
    node.connect(masterGain || ctx.destination);

    const now = ctx.currentTime;
    if (nextPlayTime < now + 0.03) nextPlayTime = now + 0.03;
    node.start(nextPlayTime);
    nextPlayTime += audioBuf.duration;
  }

  // ---- capture --------------------------------------------------------
  function floatToPcm16(f32) {
    const out = new Int16Array(f32.length);
    for (let i = 0; i < f32.length; i++) {
      const s = Math.max(-1, Math.min(1, f32[i]));
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return out;
  }

  function downsample(f32, inRate, outRate) {
    if (inRate === outRate) return f32;
    const ratio = inRate / outRate;
    const newLen = Math.max(1, Math.round(f32.length / ratio));
    const out = new Float32Array(newLen);
    let i = 0;
    for (let o = 0; o < newLen; o++) {
      const next = Math.round((o + 1) * ratio);
      let sum = 0;
      let n = 0;
      for (; i < next && i < f32.length; i++) {
        sum += f32[i];
        n++;
      }
      out[o] = n ? sum / n : 0;
    }
    return out;
  }

  function i16ToBase64(i16) {
    const bytes = new Uint8Array(i16.buffer, i16.byteOffset, i16.byteLength);
    let s = "";
    const STEP = 0x8000;
    for (let i = 0; i < bytes.length; i += STEP) {
      s += String.fromCharCode.apply(
        null, bytes.subarray(i, Math.min(i + STEP, bytes.length)));
    }
    return btoa(s);
  }

  // ---- socket ---------------------------------------------------------
  function openSocket() {
    return new Promise((resolve, reject) => {
      const sock = new WebSocket(WS_URL);
      sock.binaryType = "arraybuffer";
      // Hand the socket out immediately: a call that is cancelled while
      // it is connecting has to be able to close it.
      pendingSock = sock;

      const timer = setTimeout(
        () => reject(new Error("Timed out opening the call")), 20000);

      // Every path out of this promise has to close the socket.  A
      // socket that stays open keeps the session on the server alive -
      // the call would never end, although the page says it did.
      const fail = (err) => {
        try { sock.close(); } catch (e) { /* ignore */ }
        if (pendingSock === sock) { pendingSock = null; }
        reject(err);
      };

      sock.onopen = () => {
        // Handshake: declare the model, the voice, the output modality
        // and the transcriptions used to render captions in the UI.
        //
        // The voice has to be part of the setup: without a speechConfig
        // the API always answers with its default voice (Puck, a man),
        // no matter which one is picked in the UI.
        const setup = {
          model: "models/" + MODEL,
          generationConfig: { responseModalities: ["AUDIO"] },
          inputAudioTranscription: {},
          outputAudioTranscription: {},
        };
        if (SYSTEM) {
          setup.systemInstruction = { parts: [{ text: SYSTEM }] };
        }
        if (VOICE) {
          // The speaker belongs into generationConfig - a
          // "setup.speechConfig" is rejected with "Unknown name".
          setup.generationConfig.speechConfig = {
            voiceConfig: {
              prebuiltVoiceConfig: { voiceName: VOICE },
            },
          };
        }
        sock.send(JSON.stringify({ setup: setup }));
      };

      sock.onerror = () => {
        clearTimeout(timer);
        fail(new Error("Could not reach the call endpoint"));
      };

      sock.onclose = (ev) => {
        clearTimeout(timer);
        if (pendingSock === sock) { pendingSock = null; }
        if (!setupDone) {
          fail(new Error("Call closed during setup (" + ev.code + ")"));
          return;
        }
        if (running) stopCall("Connection lost");
      };

      sock.onmessage = (ev) => {
        if (typeof ev.data !== "string") return;
        let msg;
        try {
          msg = JSON.parse(ev.data);
        } catch (e) {
          return;
        }

        if (msg.error) {
          clearTimeout(timer);
          fail(new Error(msg.error));
          return;
        }

        if (msg.setupComplete) {
          setupDone = true;
          clearTimeout(timer);
          if (pendingSock === sock) { pendingSock = null; }
          setStatus("Listening — speak now", "live");
          avatarState("listening");
          resolve(sock);
          return;
        }

        const sc = msg.serverContent;
        if (!sc) return;

        if (sc.inputTranscription && sc.inputTranscription.text) {
          addTurn("You", sc.inputTranscription.text);
        }
        if (sc.outputTranscription && sc.outputTranscription.text) {
          addTurn("Mia", sc.outputTranscription.text);
        }
        if (sc.modelTurn && sc.modelTurn.parts) {
          for (const part of sc.modelTurn.parts) {
            if (part.inlineData && part.inlineData.data) {
              avatarState("speaking");
              playPcm(part.inlineData.data);
            }
          }
        }
        // A message that arrives after the call was ended must not
        // start anything again.
        if (!running) { return; }
        if (sc.turnComplete) {
          closeBubble();
          avatarState("listening");
        }
      };
    });
  }

  // ---- text turns ------------------------------------------------------
  // A typed message is sent as a client turn, so the model answers out
  // loud even when the microphone is silent.
  function sendText(text) {
    if (!ws || ws.readyState !== WebSocket.OPEN) { return false; }
    const body = (text || "").trim();
    if (!body) { return false; }
    try {
      // The Live API expects the text inside a turn:
      // clientContent.turns[].parts[] - a flat clientContent.parts is
      // rejected with "Unknown name parts at client_content".
      ws.send(JSON.stringify({
        clientContent: {
          turns: [{ role: "user", parts: [{ text: body }] }],
          turnComplete: true,
        },
      }));
      return true;
    } catch (e) {
      return false;
    }
  }

  function submitText() {
    if (!sayInput) { return; }
    const body = sayInput.value;
    if (sendText(body)) {
      sayInput.value = "";
      setStatus("Sent — Mia is answering", "live");
    } else {
      setStatus("Start the call first", "err");
    }
  }

  if (sayBtn) { sayBtn.addEventListener("click", submitText); }
  if (sayInput) {
    sayInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { submitText(); }
    });
  }

  // ---- lifecycle ------------------------------------------------------
  async function startCall() {
    if (running || connecting) return;
    connecting = true;
    cancelRequested = false;
    // The button stays clickable: a call that hangs while connecting
    // has to be cancellable.  Before, the button was greyed out, the
    // click did nothing and the call could not be ended.
    btn.disabled = false;
    btn.textContent = "Cancel";
    btn.classList.add("stop");
    setStatus("Requesting microphone…");

    // The audio context has to be created inside the click gesture,
    // otherwise Chrome keeps it suspended and the avatar never moves.
    ensurePlayCtx();

    try {
      micStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
    } catch (e) {
      setStatus("Microphone blocked: " + e.message, "err");
      btn.disabled = false;
      return;
    }

    setStatus("Starting call…");

    try {
      ws = await openSocket();
    } catch (e) {
      connecting = false;
      if (cancelRequested) {
        // The user ended the call while it was connecting.  The page
        // already says "Call ended" - do not talk about a failure.
        btn.disabled = false;
        btn.textContent = "Start call";
        btn.classList.remove("stop");
        if (ring) ring.classList.remove("live");
        return;
      }
      setStatus("Call failed: " + e.message, "err");
      cleanupAudio();
      btn.disabled = false;
      btn.textContent = "Start call";
      btn.classList.remove("stop");
      if (ring) ring.classList.remove("live");
      return;
    }

    // The call may have been cancelled while it was connecting.
    if (!connecting) {
      try { ws.close(); } catch (e) { /* ignore */ }
      ws = null;
      cleanupAudio();
      btn.textContent = "Start call";
      return;
    }

    connecting = false;
    running = true;
    btn.disabled = false;
    btn.textContent = "End call";
    btn.classList.add("stop");
    if (ring) ring.classList.add("live");
    avatarState("listening");
    if (!mouthTimer) { mouthLoop(); }
    startMic();
  }

  function startMic() {    micCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = micCtx.createMediaStreamSource(micStream);
    procNode = micCtx.createScriptProcessor(CHUNK, 1, 1);

    procNode.onaudioprocess = (ev) => {
      if (!running || !ws || ws.readyState !== WebSocket.OPEN) return;
      const input = ev.inputBuffer.getChannelData(0);

      let peak = 0;
      for (let i = 0; i < input.length; i += 8) {
        const v = Math.abs(input[i]);
        if (v > peak) peak = v;
      }
      if (meterBar) meterBar.style.width = Math.min(100, peak * 220) + "%";

      // Track speech activity so the end of a turn can be signalled.
      if (peak > 0.02) {
        lastVoiceAt = Date.now();
        speaking = true;
      }

      const ds = downsample(input, micCtx.sampleRate, IN_RATE);
      ws.send(JSON.stringify({
        realtimeInput: {
          audio: {
            mimeType: "audio/pcm;rate=" + IN_RATE,
            data: i16ToBase64(floatToPcm16(ds)),
          },
        },
      }));
    };

    src.connect(procNode);
    // ScriptProcessorNode only runs while it has a downstream sink, but
    // routing it to the speakers would echo the mic back out. Feed it a
    // silent gain node instead so capture runs without audible feedback.
    const mute = micCtx.createGain();
    mute.gain.value = 0;
    procNode.connect(mute);
    mute.connect(micCtx.destination);

    // Gemini relies on server-side VAD, but an explicit end-of-turn makes
    // replies noticeably snappier once the user stops talking.
    endTurnTimer = setInterval(() => {
      if (!running || !ws || ws.readyState !== WebSocket.OPEN) return;
      if (speaking && Date.now() - lastVoiceAt > 900) {
        speaking = false;
        try {
          ws.send(JSON.stringify({
            realtimeInput: { audioStreamEnd: true },
          }));
        } catch (e) {
          /* ignore */
        }
      }
    }, 250);
  }

  function cleanupAudio() {
    if (endTurnTimer) {
      clearInterval(endTurnTimer);
      endTurnTimer = null;
    }
    speaking = false;
    lastVoiceAt = 0;
    if (procNode) {
      try { procNode.disconnect(); } catch (e) { /* ignore */ }
      procNode = null;
    }
    if (micCtx) {
      try { micCtx.close(); } catch (e) { /* ignore */ }
      micCtx = null;
    }
    if (micStream) {
      micStream.getTracks().forEach((t) => t.stop());
      micStream = null;
    }
    nextPlayTime = 0;
  }

  function stopCall(reason) {
    // Nothing below may keep the call alive.  Every step is guarded,
    // and the socket is closed first of all: a call that ends in the
    // interface but keeps its socket open still runs on the server.
    running = false;
    connecting = false;
    setupDone = false;
    cancelRequested = true;

    if (ws) {
      try { ws.close(); } catch (e) { /* ignore */ }
      ws = null;
    }
    if (pendingSock) {
      try { pendingSock.close(); } catch (e) { /* ignore */ }
      pendingSock = null;
    }

    try { cleanupAudio(); } catch (e) { /* ignore */ }
    if (mouthTimer) {
      clearTimeout(mouthTimer);
      mouthTimer = null;
    }
    try {
      const av = avatar();
      if (av) {
        av.mouth(0);
        av.setState("idle", { sticky: true });
      }
    } catch (e) { /* ignore */ }
    if (playCtx) {
      try { playCtx.suspend(); } catch (e) { /* ignore */ }
    }
    if (btn) {
      btn.textContent = "Start call";
      btn.classList.remove("stop");
      btn.disabled = false;
    }
    if (ring) ring.classList.remove("live");
    if (meterBar) meterBar.style.width = "0%";
    setStatus(reason || "Call ended");
  }

  btn.addEventListener("click", () => {
    if (running || connecting) {
      stopCall();
      return;
    }
    // startCall is async; surface failures instead of leaving a rejected
    // promise unhandled.
    startCall().catch((e) => {
      setStatus("Call failed: " + e.message, "err");
      stopCall("Call failed: " + e.message);
    });
  });

  window.addEventListener("beforeunload", () => {
    if (running) stopCall();
  });

  setStatus(payload && payload.status ? payload.status : "Ready");
  if (payload && payload.reset && logEl) {
    logEl.innerHTML = "";
  }
}
