"""Grok pill injected into Streamlit's page via st.html().

Architecture note (critical):
    Streamlit's sanitizer silently drops a <script> tag when its content
    contains HTML-like tag strings (e.g. "<div ...>" inside a JS template
    literal or string). Verified empirically with isolation tests:
      - script with plain JS + CSS template literal   -> runs
      - script with escaped \\x3c entities            -> runs
      - script with any "<tagname" sequence in JS     -> <script> removed
    Therefore:
      * ALL markup lives in static HTML OUTSIDE the <script> tag.
      * The JS only references elements by id (getElementById) and never
        contains a "<letter" sequence.
      * CSS goes into a <style> element created with textContent (safe).
"""

# Replaced by inject() with the real mode flag.
MODE_PLACEHOLDER = "MODE_IS_CHAT_PLACEHOLDER"
# Replaced by inject(): true while a modal (the skills dialog) is open.
MODAL_OPEN_PLACEHOLDER = "MODAL_OPEN_PLACEHOLDER"
# Display value placeholders, replaced by inject().
PILL_DISPLAY_PLACEHOLDER = "display:PLACEHOLDER_PILL"
COLLAPSED_DISPLAY_PLACEHOLDER = "display:PLACEHOLDER_COLLAPSED"

# ============================================================
#  CSS — injected via JS textContent (no HTML tags, safe)
# ============================================================
PILL_CSS = r"""
[data-testid="stBottom"] { background: transparent !important; }
[data-testid="stBottomBlockContainer"] { background: transparent !important; padding: 0 !important; }

.main .block-container { padding-bottom: 260px !important; }
[data-testid="stMain"] .block-container { padding-bottom: 260px !important; }
[data-testid="stMainBlockContainer"] { padding-bottom: 260px !important; }
section.main > div > div { padding-bottom: 260px !important; }
[data-testid="stAppViewBlockContainer"] { padding-bottom: 260px !important; }

.st-key-mia_attach_hidden,
[class*="st-key-mia_attach_hidden"],
[class*="stContainer-mia_attach_hidden"] {
    position: absolute !important;
    left: -99999px !important;
    top: -99999px !important;
    width: 1px !important;
    height: 1px !important;
    overflow: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}
.st-key-mia_chat_toggles_hidden,
[class*="st-key-mia_chat_toggles_hidden"],
[class*="stContainer-mia_chat_toggles_hidden"] {
    position: absolute !important;
    left: -99999px !important;
    top: -99999px !important;
    width: 1px !important;
    height: 1px !important;
    overflow: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

/* Hide Streamlit's native chat input only while the custom pill is
   actually on screen (gated on a body class the script sets). */
/* A modal (the skills dialog) covers the page. The pill's chat row is
   fixed to the bottom of the viewport, so it peeked out below the
   modal and looked like a second chat box. Hide the row while the
   modal is open - but keep body.mia-pill-on, otherwise Streamlit's
   own chat input would appear instead. */
body.mia-modal-open #mia-pill,
body.mia-modal-open #mia-pill-row,
body.mia-modal-open #mia-pill-menu,
body.mia-modal-open #mia-speed-menu,
body.mia-modal-open #mia-skills-menu {
    display: none !important;
}

body.mia-pill-on [data-testid="stChatInput"],
body.mia-pill-on [data-testid="stChatInputContainer"],
body.mia-pill-on .stChatInput {
    visibility: hidden !important;
    position: absolute !important;
    left: -9999px !important;
    height: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
}

#mia-pill {
    position: fixed; bottom: 22px;
    left: calc(50% + var(--mia-content-shift, 0px));
    transform: translateX(-50%);
    /* The chat bar is as wide as the column of the chat - it is not
       made smaller. */
    width: min(var(--mia-content-width, 1080px), calc(100vw - 40px));
    background: #1c1c1e; border: 1px solid #2a2a2e;
    border-radius: 28px; padding: 10px 14px 10px;
    box-shadow: 0 12px 40px rgba(0,0,0,.55);
    font-family: 'Inter', -apple-system, sans-serif;
    z-index: 99999; display: flex; flex-direction: column; gap: 6px;
}
#mia-pill:focus-within { border-color: #4D6BFE;
    box-shadow: 0 12px 40px rgba(77,107,254,.25); }

#mia-input {
    background: transparent; border: none; outline: none;
    resize: none; color: #ECECEC; font-size: 15px; line-height: 1.5;
    min-height: 26px; max-height: 200px; padding: 6px 8px;
    font-family: inherit; width: 100%; box-sizing: border-box;
}
#mia-input::placeholder { color: #6b6b70; }

#mia-pill-row { display: flex; align-items: center; gap: 6px;
    flex-wrap: wrap; row-gap: 6px; }
.mia-btn {
    background: transparent; border: none; color: #a8a8ae;
    width: 34px; height: 34px; border-radius: 50%;
    cursor: pointer; display: flex; align-items: center;
    justify-content: center; font-size: 17px;
    transition: background .12s, color .12s; flex-shrink: 0;
    padding: 0; font-family: inherit; line-height: 1;
}
.mia-btn:hover { background: #2a2a2e; color: #fff; }
.mia-btn.active { background: #4D6BFE; color: #fff; }

#mia-plus, #mia-skills, #mia-mic, #mia-submit {
    display: inline-flex !important;
    visibility: visible !important;
    opacity: 1 !important;
}
/* A file is dragged over the chat bar. */
#mia-pill.dropping {
    border-color: #4D6BFE !important;
    box-shadow: 0 0 0 2px rgba(77, 107, 254, 0.35),
                0 10px 30px -14px rgba(0, 0, 0, 0.5) !important;
}
/* The microphone while it records. */
#mia-mic.rec {
    color: #F87171 !important;
    background: rgba(248, 113, 113, 0.14) !important;
    animation: miaRec 1.2s ease-in-out infinite;
}
@keyframes miaRec {
    0%, 100% { box-shadow: 0 0 0 0 rgba(248, 113, 113, 0.45); }
    50% { box-shadow: 0 0 0 7px rgba(248, 113, 113, 0); }
}
.mia-spacer { flex: 1; min-width: 8px; }
.mia-text {
    color: #a8a8ae; font-size: 12.5px; padding: 4px 10px;
    border-radius: 8px; cursor: pointer;
    display: flex; align-items: center; gap: 4px;
    transition: all .12s; user-select: none; white-space: nowrap;
}
.mia-text:hover { background: #2a2a2e; color: #fff; }
.mia-text.on { color: #6E8FFF; background: #1a2040; }
.mia-submit {
    width: 36px; height: 36px; border-radius: 50%;
    background: #fff; border: none; color: #0a0a0a;
    font-size: 18px; font-weight: 700; cursor: pointer;
    display: flex; align-items: center; justify-content: center;
    transition: transform .12s; flex-shrink: 0;
    padding: 0; font-family: inherit; line-height: 1;
}
.mia-submit:hover { transform: scale(1.06); background: #f0f0f0; }
.mia-submit:disabled { opacity: .45; cursor: default;
    transform: none; background: #d8d8d8; }

@media (max-width: 640px) {
    #mia-pill { width: calc(100vw - 24px); bottom: 12px;
        padding: 8px 10px; border-radius: 22px; }
    .mia-text { font-size: 11px; padding: 4px 6px; }
    #mia-speed { display: none; }
}

#mia-menu, #mia-skills-menu, #mia-speed-menu {
    position: fixed; background: #1c1c1e;
    border: 1px solid #2a2a2e; border-radius: 14px;
    padding: 6px; box-shadow: 0 12px 40px rgba(0,0,0,.6);
    z-index: 100000; min-width: 240px; display: none;
}
#mia-speed-menu { min-width: 180px; }
#mia-menu.open, #mia-skills-menu.open, #mia-speed-menu.open { display: block; }
#mia-menu .item, #mia-skills-menu .item, #mia-speed-menu .item {
    display: flex; align-items: center; gap: 10px;
    padding: 9px 12px; border-radius: 8px;
    color: #d0d0d4; font-size: 13.5px; cursor: pointer;
}
#mia-menu .item:hover, #mia-skills-menu .item:hover, #mia-speed-menu .item:hover {
    background: #2a2a2e; color: #fff;
}
#mia-menu .ico, #mia-skills-menu .ico, #mia-speed-menu .ico {
    font-size: 15px; width: 18px; text-align: center;
}
#mia-menu .divider { height: 1px; background: #2a2a2e; margin: 4px 0; }

#mia-collapsed {
    position: fixed; bottom: 22px; left: 50%;
    transform: translateX(-50%);
    background: #1c1c1e; border: 1px solid #2a2a2e;
    border-radius: 999px; padding: 10px 20px;
    color: #ECECEC; font-family: 'Inter', sans-serif;
    font-size: 14px; font-weight: 500; cursor: pointer;
    box-shadow: 0 8px 32px rgba(0,0,0,.55);
    z-index: 99999;
    transition: transform .15s, border-color .15s, box-shadow .15s;
}
#mia-collapsed:hover {
    transform: translateX(-50%) translateY(-2px);
    border-color: #4D6BFE;
    box-shadow: 0 12px 40px rgba(77,107,254,.35);
}
#mia-collapsed .arrow { color: #6E8FFF; font-size: 16px; }

#mia-toast {
    position: fixed; bottom: 100px; left: 50%;
    transform: translateX(-50%); background: #1c1c1e;
    border: 1px solid #2a2a2e; color: #ECECEC;
    padding: 10px 18px; border-radius: 12px;
    font-family: 'Inter', sans-serif; font-size: 13px;
    z-index: 100001; display: none;
    box-shadow: 0 8px 32px rgba(0,0,0,.5);
}
#mia-toast.show { display: block; animation: miaIn .2s ease; }
@keyframes miaIn {
    from { opacity: 0; transform: translate(-50%, 10px); }
    to { opacity: 1; transform: translate(-50%, 0); }
}

/* ---- the slash-command palette ---- */
#mia-commands {
    position: fixed; bottom: 128px;
    left: calc(50% + var(--mia-content-shift, 0px));
    transform: translateX(-50%); width: min(520px, 92vw);
    background: #1c1c1e; border: 1px solid #2a2a2e;
    border-radius: 14px; overflow: hidden;
    font-family: 'Inter', sans-serif; font-size: 13px;
    z-index: 100002; display: none;
    box-shadow: 0 12px 40px rgba(0,0,0,.55);
}
#mia-commands.open { display: block; animation: miaIn .15s ease; }
#mia-commands .cmd {
    display: flex; gap: 10px; align-items: center;
    padding: 9px 14px; cursor: pointer; color: #ECECEC;
}
#mia-commands .cmd:hover, #mia-commands .cmd.sel {
    background: rgba(110,143,255,.16);
}
#mia-commands .cmd .cico { width: 20px; text-align: center; }
#mia-commands .cmd .cname { font-weight: 600; }
#mia-commands .cmd .cdesc { color: #9a9aa0; margin-left: auto;
    font-size: 12px; }
"""

# ============================================================
#  Static markup — lives OUTSIDE the <script> tag, so the
#  sanitizer cannot touch the script.
# ============================================================
PILL_MARKUP = """
<div id="mia-pill" style="display:PLACEHOLDER_PILL">
    <textarea id="mia-input" rows="1" placeholder="Ask Mia anything..."></textarea>
    <div id="mia-pill-row">
        <button class="mia-btn" id="mia-plus" title="Attach" aria-label="Attach a file">+</button>
        <div class="mia-text" id="mia-think" role="button" tabindex="0" title="Reason step-by-step">\U0001F9E0 Think</div>
        <div class="mia-text on" id="mia-search" role="button" tabindex="0" title="Search the web">\U0001F310 Search</div>
        <button class="mia-btn" id="mia-skills" title="Skills" aria-label="Open skills menu">🧰</button>
        <div class="mia-spacer"></div>
        <div class="mia-text" id="mia-speed" role="button" tabindex="0" title="Response speed">Fast \u25BE</div>
        <button class="mia-btn" id="mia-mic" title="Dictate" aria-label="Dictate to Mia">\U0001F3A4</button>
        <button class="mia-submit" id="mia-submit" title="Send" aria-label="Send message">\u2191</button>
    </div>
</div>
<div id="mia-collapsed" style="display:PLACEHOLDER_COLLAPSED">\U0001F4AC <span>Open chat</span> <span class="arrow">\u2191</span></div>
<div id="mia-menu">
    <div class="item" data-action="attach"><span class="ico">📎</span> Attach a file</div>
    <div class="item" data-action="attach-img"><span class="ico">\U0001FDBC\uFE0F</span> Attach an image</div>
    <div class="item" data-mode="\U0001F3A8  Imagine"><span class="ico">\U0001F3A8</span> Generate image</div>
    <div class="divider"></div>
    <div class="item" data-mode="\U0001F52C  DeepSearch"><span class="ico">\U0001F52C</span> Deep research</div>
    <div class="item" data-mode="\U0001F5A5\uFE0F  Screen"><span class="ico">\U0001F5A5\uFE0F</span> Screen analysis</div>
    <div class="item" data-mode="\U0001F3A7  Live Call"><span class="ico">\U0001F3A7</span> Live call</div>
    <div class="divider"></div>
    <div class="item" data-mode="\U0001F510  Canvas"><span class="ico">\U0001F510</span> Canvas</div>
    <div class="item" data-mode="\U0001F9E0  Memory"><span class="ico">\U0001F9E0</span> Memory</div>
    <div class="item" data-mode="\u2699\uFE0F  Settings"><span class="ico">\u2699\uFE0F</span> Settings</div>
    <div class="item" data-mode="\U0001F9A9  Plugins"><span class="ico">\U0001F9A9</span> Plugins</div>
</div>
<div id="mia-skills-menu">
    <div class="item" data-skills-action="toggle"><span class="ico">🧰</span> Toggle Skills</div>
    <div class="item" data-skills-action="manage"><span class="ico">\u2699\uFE0F</span> Manage Skills</div>
    <div class="item" data-skills-action="view"><span class="ico">\U0001F50F\uFE0F</span> View Active Skills</div>
</div>
<div id="mia-speed-menu">
    <div class="item" data-speed="fast"><span class="ico">\u26A1</span> Fast</div>
    <div class="item" data-speed="balanced"><span class="ico">\u2696\uFE0F</span> Balanced</div>
    <div class="item" data-speed="thorough"><span class="ico">\U0001F52C</span> Thorough</div>
</div>
<div id="mia-toast"></div>
<div id="mia-commands"></div>
"""

# ============================================================
#  JavaScript — must contain NO "<letter" sequences at all.
#  Only references static elements by id.
# ============================================================
PILL_JS = r"""
(function () {
    console.log("[mia] pill IIFE started");
    var doc = document;
    try {
        if (window.parent !== window && window.parent.document) {
            doc = window.parent.document;
        }
    } catch (e) {}
    if (!doc || !doc.body) return;
    const MODE_IS_CHAT = MODE_IS_CHAT_PLACEHOLDER;

    // If we ended up in a parent document (components-iframe mode),
    // move the static markup over there.
    if (doc !== document) {
        ["mia-pill", "mia-collapsed", "mia-menu", "mia-skills-menu",
         "mia-speed-menu", "mia-toast", "mia-commands"].forEach(function (id) {
            var el = document.getElementById(id);
            if (el && el.parentNode) {
                el.parentNode.removeChild(el);
                doc.body.appendChild(el);
            }
        });
    }

    // CSS — plain text, no HTML tags, safe in a template literal.
    if (!doc.getElementById("mia-styles-v14")) {
        ["mia-styles-v4", "mia-styles-v5", "mia-styles-v6",
         "mia-styles-v7", "mia-styles-v8", "mia-styles-v9",
         "mia-styles-v10", "mia-styles-v11", "mia-styles-v12",
         "mia-styles-v13"].forEach(function (id) {
            var el = doc.getElementById(id);
            if (el) el.remove();
        });
        var css = `PILL_CSS_PLACEHOLDER`;
        var s = doc.createElement("style");
        s.id = "mia-styles-v14";
        s.textContent = css;
        doc.head.appendChild(s);
    }

    var pill = doc.getElementById("mia-pill");
    var collapsedBtn = doc.getElementById("mia-collapsed");
    var menu = doc.getElementById("mia-menu");
    var skillsMenu = doc.getElementById("mia-skills-menu");
    var speedMenu = doc.getElementById("mia-speed-menu");
    var toast = doc.getElementById("mia-toast");
    // A live lookup: Streamlit replaces the markup on every rerun,
    // so a captured element would be stale after the first one.
    function cmdBox() { return doc.getElementById("mia-commands"); }

    function show(msg) {
        toast.textContent = msg;
        toast.classList.add("show");
        setTimeout(function () { toast.classList.remove("show"); }, 1800);
    }

    // ============================================================
    //  MODE SWITCHING — works with popover sidebar
    // ============================================================
    function findAllButtons() {
        return doc.querySelectorAll(
            '[data-testid="stSidebar"] button, ' +
            '[data-baseweb="popover"] button, ' +
            'button'
        );
    }

    function clickButtonWithText(needle, exclude) {
        var buttons = findAllButtons();
        for (var i = 0; i < buttons.length; i++) {
            var b = buttons[i];
            if (exclude && exclude(b)) continue;
            var txt = (b.textContent || "").trim();
            var clean = txt.replace(/^[●\u25CB\s]+/, "").replace(/\s+▼$/, "").trim();
            if (clean === needle || clean.indexOf(needle) !== -1) {
                b.click();
                return true;
            }
        }
        return false;
    }

    function switchMode(label) {
        var parts = label.split("  ");
        var needle = (parts[parts.length - 1] || label).trim();

        if (clickButtonWithText(needle)) {
            show("\u2192 " + needle);
            return true;
        }

        var catpopTriggers = doc.querySelectorAll(
            '[class*="st-key-catpop_"] button[aria-haspopup="dialog"], ' +
            '[class*="st-key-catpop_"] button[aria-haspopup="true"], ' +
            '[class*="st-key-catpop_"] [data-testid="stPopover"] button'
        );

        var fallbackTriggers = [];
        if (!catpopTriggers.length) {
            var all = doc.querySelectorAll('[data-testid="stSidebar"] button');
            for (var j = 0; j < all.length; j++) {
                var t = (all[j].textContent || "").trim();
                if (t.indexOf("▼") !== -1) fallbackTriggers.push(all[j]);
            }
        }

        var triggers = catpopTriggers.length
            ? Array.prototype.slice.call(catpopTriggers)
            : fallbackTriggers;

        var k = 0;
        function tryNextPopover() {
            if (k >= triggers.length) {
                show("Mode not found: " + needle);
                return;
            }
            var t = triggers[k++];
            try { t.click(); } catch (e) {}
            setTimeout(function () {
                var found = clickButtonWithText(needle);
                if (found) {
                    show("\u2192 " + needle);
                    setTimeout(function () { doc.body.click(); }, 200);
                } else {
                    try { t.click(); } catch (e) {}
                    setTimeout(tryNextPopover, 150);
                }
            }, 250);
        }

        if (triggers.length) {
            tryNextPopover();
            return true;
        }

        show("Mode not found: " + needle);
        return false;
    }

    // ============================================================
    //  ATTACH helpers
    // ============================================================
    function expandAttachments() {
        var summaries = doc.querySelectorAll(
            'details > summary, [data-testid="stExpander"] summary');
        for (var i = 0; i < summaries.length; i++) {
            var s = summaries[i];
            var t = (s.textContent || "").toLowerCase();
            if (t.indexOf("attachment") !== -1) {
                var d = s.parentElement;
                if (d && d.tagName === "DETAILS") d.open = true;
                else if (s.getAttribute("aria-expanded") !== "true") s.click();
                return true;
            }
        }
        return false;
    }

    function findFileInput() {
        var sels = [
            '[data-testid="stExpander"] input[type="file"]',
            '[data-testid="stFileUploader"] input[type="file"]',
            'input[type="file"]',
        ];
        for (var i = 0; i < sels.length; i++) {
            var els = doc.querySelectorAll(sels[i]);
            for (var j = 0; j < els.length; j++) return els[j];
        }
        return null;
    }

    function attachFile(accept) {
        var input = findFileInput();
        if (input) {
            if (accept) input.setAttribute("accept", accept);
            input.click();
            show("📎 Choose a file");
            return true;
        }
        var expanded = expandAttachments();
        if (!expanded) {
            show("\u26A0\uFE0F No Attachments panel — switch to \u270E Chat");
            return false;
        }
        show("\u23F3 Opening picker…");
        setTimeout(function () {
            var inp = findFileInput();
            if (inp) {
                if (accept) inp.setAttribute("accept", accept);
                inp.click();
            } else {
                show("\u26A0\uFE0F Try again in a moment");
            }
        }, 400);
        return true;
    }

    // ============================================================
    //  COLLAPSED MODE (non-chat)
    // ============================================================
    if (MODE_IS_CHAT === false) {
        if (collapsedBtn) {
            collapsedBtn.addEventListener("click", function () {
                show("\u2192 Chat");
                switchMode("\u270E  Chat");
            });
        }
        console.log("[mia] pill collapsed (non-chat mode)");
        return;
    }

    // ============================================================
    //  FULL pill
    // ============================================================
    doc.body.classList.remove("mia-pill-on");
    doc.body.classList.add("mia-pill-on");
    if (MODAL_OPEN_PLACEHOLDER === true) {
        doc.body.classList.add("mia-modal-open");
    } else {
        doc.body.classList.remove("mia-modal-open");
    }

    // ================================================================
    //  THE CHAT BOX SITS IN THE MIDDLE OF THE PAGE CONTENT
    //  The pill is fixed to the window, so "left: 50%" would put it
    //  in the middle of the window - with the sidebar on the left
    //  that is not the middle of the conversation.  The shift is
    //  half the width of the sidebar, and zero when the sidebar is
    //  collapsed.
    // ================================================================
    function syncContentShift() {
        var shift = 0;
        try {
            var sb = doc.querySelector('[data-testid="stSidebar"]');
            if (sb) {
                var r = sb.getBoundingClientRect();
                var collapsed = sb.getAttribute("aria-hidden") === "true"
                    || r.width < 40;
                /* On a narrow screen the sidebar is a drawer that slides
                   over the chat - then the chat bar stays in the middle. */
                var narrow = (doc.defaultView.innerWidth || 9999) < 900;
                if (!collapsed && !narrow && r.width > 0) {
                    shift = r.width / 2;
                }
            }
        } catch (e) {}
        // The width of the column of the chat - the chat bar is exactly
        // as wide as the chat, and not smaller.
        var width = 0;
        try {
            var col = doc.querySelector('.block-container')
                || doc.querySelector('[data-testid="stMainBlockContainer"]');
            if (col) {
                var cr = col.getBoundingClientRect();
                if (cr.width > 200) { width = cr.width; }
            }
        } catch (e) {}
        var root = doc.documentElement;
        if (root) {
            root.style.setProperty("--mia-content-shift",
                Math.round(shift) + "px");
            if (width) {
                root.style.setProperty("--mia-content-width",
                    Math.round(width) + "px");
            }
        }
    }
    syncContentShift();
    try {
        window.addEventListener("resize", syncContentShift);
    } catch (e) {}
    try {
        if (window.ResizeObserver) {
            var ro = new window.ResizeObserver(syncContentShift);
            ro.observe(doc.body);
        }
    } catch (e) {}
    var shiftTimer = setInterval(syncContentShift, 1200);
    try {
        // Streamlit runs this script again on every refresh - the old
        // timer has to go, or they pile up.
        if (window.__miaShiftTimer) clearInterval(window.__miaShiftTimer);
        window.__miaShiftTimer = shiftTimer;
    } catch (e) {}

    function findNativeInput() {
        var sels = [
            '[data-testid="stChatInput"] textarea',
            '[data-testid="stChatInputContainer"] textarea',
            '.stChatInput textarea',
        ];
        for (var i = 0; i < sels.length; i++) {
            var el = doc.querySelector(sels[i]);
            if (el) return el;
        }
        return null;
    }

    function findNativeSubmit() {
        var sels = [
            '[data-testid="stChatInputSubmitButton"]',
            '[data-testid="stChatInput"] button',
        ];
        for (var i = 0; i < sels.length; i++) {
            var el = doc.querySelector(sels[i]);
            if (el) return el;
        }
        return null;
    }

    // ============================================================
    //  EVENT WIRING
    // ============================================================
    // The pill markup is re-injected on every Streamlit rerun, so this
    // script runs again and has to re-wire the fresh elements. The
    // previous run's adopt timer is cleared first, otherwise each rerun
    // leaves another 250 ms poll loop behind.
    if (doc.defaultView && doc.defaultView.__miaPillAdoptTimer) {
        clearInterval(doc.defaultView.__miaPillAdoptTimer);
        doc.defaultView.__miaPillAdoptTimer = null;
    }

    var input = doc.getElementById("mia-input");
    var submitBtn = doc.getElementById("mia-submit");
    var thinkBtn = doc.getElementById("mia-think");
    var searchBtn = doc.getElementById("mia-search");
    var plusBtn = doc.getElementById("mia-plus");
    var micBtn = doc.getElementById("mia-mic");
    var skillsBtn = doc.getElementById("mia-skills");
    var speedBtn = doc.getElementById("mia-speed");

    // --- Think / Search toggles (resilient) ---
    // Native checkboxes are rendered by Streamlit a few seconds after the
    // pill IIFE runs, so we must re-query them on every interaction and
    // adopt them once they appear.
    function wireToggle(btn, key) {
        if (!btn) return;
        function findNative() {
            return doc.querySelector('input[aria-label="' + key + '"]');
        }
        var pending = false;
        function sync() {
            var el = findNative();
            var checked = el ? el.checked : btn.classList.contains("on");
            if (checked) btn.classList.add("on"); else btn.classList.remove("on");
        }
        function attachNativeHandlers(el) {
            var handler = function () { setTimeout(sync, 50); };
            el.addEventListener("change", handler);
            el.addEventListener("click", handler);
        }
        btn.addEventListener("click", function () {
            var native = findNative();
            if (native) {
                pending = false;
                // React Aria checkbox needs a proper MouseEvent, not native.click()
                var evt = new MouseEvent("click", {
                    bubbles: true,
                    cancelable: true,
                    view: doc.defaultView,
                    detail: 1
                });
                native.dispatchEvent(evt);
                setTimeout(sync, 50);
            } else {
                // Native not rendered yet: remember intent, toggle pill visually
                pending = true;
                btn.classList.toggle("on");
                sync();
            }
        });
        var tries = 0;
        var adoptTimer = setInterval(function () {
            tries += 1;
            var el = findNative();
            if (el) {
                attachNativeHandlers(el);
                if (pending) {
                    pending = false;
                    var evt = new MouseEvent("click", {
                        bubbles: true,
                        cancelable: true,
                        view: doc.defaultView,
                        detail: 1
                    });
                    el.dispatchEvent(evt);
                }
                sync();
                if (tries >= 2) clearInterval(adoptTimer);
            } else if (tries >= 200) {
                clearInterval(adoptTimer);
            }
        }, 250);
        if (doc.defaultView) doc.defaultView.__miaPillAdoptTimer = adoptTimer;
        sync();
    }

    wireToggle(thinkBtn, "Think mode");
    wireToggle(searchBtn, "Web search");

    // --- Speed menu ---
    function closeAllMenus(except) {
        if (menu && menu !== except) menu.classList.remove("open");
        if (skillsMenu && skillsMenu !== except) skillsMenu.classList.remove("open");
        if (speedMenu && speedMenu !== except) speedMenu.classList.remove("open");
    }

    if (speedBtn && speedMenu) {
        speedBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            var isOpen = speedMenu.classList.toggle("open");
            if (isOpen) {
                var rect = speedBtn.getBoundingClientRect();
                speedMenu.style.left = rect.left + "px";
                speedMenu.style.top = (rect.top - speedMenu.offsetHeight - 8) + "px";
                closeAllMenus(speedMenu);
            }
        });
        speedMenu.addEventListener("click", function (e) {
            var item = e.target.closest(".item");
            if (!item) return;
            var speed = item.dataset.speed;
            if (speed) {
                show("Speed: " + speed);
                speedBtn.textContent = speed.charAt(0).toUpperCase() +
                    speed.slice(1) + " \u25BE";
                speedMenu.classList.remove("open");
            }
        });
    }

    // --- Main menu (plus button) ---
    if (plusBtn && menu) {
        plusBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            var isOpen = menu.classList.toggle("open");
            if (isOpen) {
                var rect = plusBtn.getBoundingClientRect();
                menu.style.left = rect.left + "px";
                menu.style.top = (rect.top - menu.offsetHeight - 8) + "px";
                closeAllMenus(menu);
            }
        });
        menu.addEventListener("click", function (e) {
            var item = e.target.closest(".item");
            if (!item) return;
            var action = item.dataset.action;
            var mode = item.dataset.mode;
            if (action === "attach") {
                attachFile();
                menu.classList.remove("open");
            } else if (action === "attach-img") {
                attachFile("image/*");
                menu.classList.remove("open");
            } else if (mode) {
                switchMode(mode);
                menu.classList.remove("open");
            }
        });
    }

    // --- Attach a file by pasting or dropping it ---
    // The file uploader of Streamlit is a real input; the files of the
    // clipboard or of a drop can be handed to it directly.
    function attachFiles(files) {
        if (!files || !files.length) { return false; }
        var input = doc.querySelector(
            '[data-testid="stFileUploader"] input[type=file]');
        if (!input) {
            show("The attachment is not ready yet.");
            return false;
        }
        try {
            var dt = new DataTransfer();
            for (var i = 0; i < files.length; i++) {
                dt.items.add(files[i]);
            }
            input.files = dt.files;
            input.dispatchEvent(new Event("change", {bubbles: true}));
            show(files.length + " file(s) attached");
            return true;
        } catch (e) {
            show("The file could not be attached.");
            return false;
        }
    }

    if (doc.defaultView && doc.defaultView.__miaAttachWired !== true) {
        doc.defaultView.__miaAttachWired = true;
        doc.addEventListener("paste", function (e) {
            var dt = e.clipboardData;
            if (dt && dt.files && dt.files.length) {
                attachFiles(dt.files);
                e.preventDefault();
            }
        }, true);
    }
    // The listeners for the drop belong to the *element* - Streamlit
    // can replace the chat bar at any moment.  A flag on the window
    // would keep them from being attached to the new one, and the
    // drop would stop working.
    var pillEl = doc.getElementById("mia-pill");
    if (pillEl && pillEl.__miaDropWired !== true) {
        pillEl.__miaDropWired = true;
        ["dragenter", "dragover"].forEach(function (name) {
            pillEl.addEventListener(name, function (e) {
                e.preventDefault();
                e.stopPropagation();
                pillEl.classList.add("dropping");
            });
        });
        ["dragleave", "drop"].forEach(function (name) {
            pillEl.addEventListener(name, function (e) {
                e.preventDefault();
                e.stopPropagation();
                pillEl.classList.remove("dropping");
            });
        });
        pillEl.addEventListener("drop", function (e) {
            var dt = e.dataTransfer;
            if (dt && dt.files && dt.files.length) {
                attachFiles(dt.files);
            }
        });
    }

    // --- Mic (dictation) ---
    // The dedicated Voice page is gone (Round 24).  The microphone in
    // the chat bar now dictates: the browser records a snippet, the
    // server turns it into text and Mia types it into the chat box.
    // The live call lives in the sidebar (Talk -> Live Call).
    var recording = false;
    var recorder = null;
    var chunks = [];

    function stopRecording() {
        try {
            if (recorder && recorder.state !== "inactive") {
                recorder.stop();
            }
        } catch (e) {}
    }

    function setRecording(on) {
        recording = on;
        if (micBtn) {
            micBtn.classList.toggle("rec", on);
            micBtn.setAttribute("aria-pressed", on ? "true" : "false");
            micBtn.title = on ? "Stop the recording" : "Dictate";
        }
    }

    async function sendAudio(blob) {
        show("Mia is writing it down…");
        try {
            var res = await fetch("/_mia/transcribe", {
                method: "POST",
                body: blob,
                headers: {"Content-Type": "application/octet-stream"}
            });
            var data = await res.json();
            var text = (data && data.text) || "";
            if (text) {
                var el = doc.getElementById("mia-input");
                if (el) {
                    el.value = (el.value ? el.value + " " : "") + text;
                    el.dispatchEvent(new Event("input", {bubbles: true}));
                    el.focus();
                }
                show("Written down ✓");
            } else {
                show((data && data.error) ? String(data.error).slice(0, 60)
                                          : "I could not hear that.");
            }
        } catch (e) {
            show("The microphone is not available.");
        }
    }

    if (micBtn) {
        micBtn.addEventListener("click", function () {
            if (recording) {
                stopRecording();
                setRecording(false);
                return;
            }
            if (!navigator.mediaDevices
                || !navigator.mediaDevices.getUserMedia) {
                show("This browser cannot record.");
                return;
            }
            navigator.mediaDevices.getUserMedia({audio: true})
                .then(function (stream) {
                    chunks = [];
                    recorder = new MediaRecorder(stream);
                    recorder.ondataavailable = function (e) {
                        if (e.data && e.data.size) chunks.push(e.data);
                    };
                    recorder.onstop = function () {
                        try {
                            stream.getTracks().forEach(function (t) {
                                t.stop();
                            });
                        } catch (e) {}
                        if (!chunks.length) {
                            show("Nothing was recorded.");
                            return;
                        }
                        sendAudio(new Blob(chunks, {type: "audio/webm"}));
                    };
                    recorder.start();
                    setRecording(true);
                    show("Recording… click again to stop.");
                })
                .catch(function () {
                    show("The microphone was not allowed.");
                });
        });
    }

    // --- Skills menu ---
    if (skillsBtn && skillsMenu) {
        skillsBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            var isOpen = skillsMenu.classList.toggle("open");
            if (isOpen) {
                var rect = skillsBtn.getBoundingClientRect();
                skillsMenu.style.left = rect.left + "px";
                skillsMenu.style.top = (rect.top - skillsMenu.offsetHeight - 8) + "px";
                closeAllMenus(skillsMenu);
            }
        });
        skillsMenu.addEventListener("click", function (e) {
            console.log("[mia] skillsMenu click handler triggered");
            var item = e.target.closest(".item");
            if (!item) {
                console.log("[mia] no item found");
                return;
            }
            console.log("[mia] item found, dataset:", item.dataset);
            var action = item.dataset.skillsAction;
            console.log("[mia] action:", action);
            if (action === "toggle") {
                console.log("[mia] calling send(\\skills)");
                send("\\skills");
            } else if (action === "manage") {
                switchMode("🧰  Skills");
            } else if (action === "view") {
                var skillsEl = doc.getElementById("mia-active-skills");
                var active = skillsEl && skillsEl.dataset.skills
                    ? skillsEl.dataset.skills.split(",").filter(function (s) { return s; })
                    : [];
                if (active.length) {
                    show("Active: " + active.join(", "));
                } else {
                    show("No active skills");
                }
            }
            skillsMenu.classList.remove("open");
        });
        console.log("[mia] skillsMenu click listener attached");
    }

    // --- Submit (send) ---
    function send(text) {
        console.log("[mia] send called with:", text);
        // The element is looked up again: Streamlit replaces the
        // markup on every rerun, so the captured one can be stale.
        var box = doc.getElementById("mia-input");
        if (typeof text === "string") {
            if (box) box.value = text;
        }
        var value = box ? box.value.trim() : "";
        console.log("[mia] send value:", value);
        if (!value) return;
        var nativeInput = findNativeInput();
        var nativeSubmit = findNativeSubmit();
        console.log("[mia] send nativeInput:", !!nativeInput, "nativeSubmit:", !!nativeSubmit);
        if (nativeInput && nativeSubmit) {
            // CRITICAL: Set value and trigger onChange BEFORE removing mia-pill-on
            // Removing the class triggers a Streamlit re-render which changes React fiber keys
            nativeInput.value = value;
            
            // Try to trigger React's onChange directly via its internal props
            var reactKey = Object.keys(nativeInput).find(function (k) { return k.startsWith("__reactProps"); });
            if (reactKey && nativeInput[reactKey] && typeof nativeInput[reactKey].onChange === "function") {
                console.log("[mia] found react onChange, calling it");
                nativeInput[reactKey].onChange({
                    target: nativeInput,
                    currentTarget: nativeInput,
                    preventDefault: function () { },
                    stopPropagation: function () { },
                    persist: function () { },
                    bubbles: true,
                    type: "change"
                });
            } else {
                console.log("[mia] no react onChange found, falling back to events");
                nativeInput.dispatchEvent(new Event("input", { bubbles: true }));
                nativeInput.dispatchEvent(new Event("change", { bubbles: true }));
            }
            
            // Log keys BEFORE class removal
            console.log("[mia] send: nativeSubmit keys BEFORE class removal:", Object.keys(nativeSubmit).filter(function(k) { return k.indexOf("__react") !== -1; }));
            
            // NOW make native input visible (after onChange triggered)
            var hadClass = doc.body.classList.contains("mia-pill-on");
            if (hadClass) doc.body.classList.remove("mia-pill-on");
            
            // Re-find native elements AFTER class removal (Streamlit may have re-rendered)
            nativeInput = findNativeInput();
            nativeSubmit = findNativeSubmit();
            console.log("[mia] send re-found nativeInput:", !!nativeInput, "nativeSubmit:", !!nativeSubmit);
            console.log("[mia] send: nativeSubmit keys AFTER class removal:", nativeSubmit ? Object.keys(nativeSubmit).filter(function(k) { return k.indexOf("__react") !== -1; }) : "NO SUBMIT");
            
            // Wait for React to enable the button, then call React's onClick directly.
            var attempts = 0;
            function tryClick() {
                // ALWAYS re-find the submit button in case Streamlit re-rendered it
                nativeSubmit = findNativeSubmit();
                attempts++;
                console.log("[mia] send: attempt " + attempts + ", nativeSubmit:", !!nativeSubmit, "disabled:", nativeSubmit ? nativeSubmit.disabled : 'N/A');
                console.log("[mia] send: nativeSubmit id:", nativeSubmit ? nativeSubmit.id : 'N/A', "testId:", nativeSubmit ? nativeSubmit.getAttribute("data-testid") : 'N/A');
                console.log("[mia] send: nativeSubmit keys in tryClick:", nativeSubmit ? Object.keys(nativeSubmit).filter(function(k) { return k.indexOf("__react") !== -1; }) : 'NO SUBMIT');
                if (nativeSubmit && !nativeSubmit.disabled) {
                    // Re-find React props key (may have changed after re-render)
                    var allKeys = Object.keys(nativeSubmit);
                    var reactKeys = allKeys.filter(function (k) { return k.indexOf("__react") !== -1; });
                    console.log("[mia] send: submit keys:", allKeys.length, "reactKeys:", JSON.stringify(reactKeys), "tagName:", nativeSubmit.tagName, "testId:", nativeSubmit.getAttribute("data-testid"));
                    // Also check if doc is same as document
                    console.log("[mia] send: doc===document:", doc === document, "doc.location:", doc.location.href);
                    var submitReactKey = Object.keys(nativeSubmit).find(function (k) { return k.startsWith("__reactProps"); });
                    if (submitReactKey && nativeSubmit[submitReactKey] && typeof nativeSubmit[submitReactKey].onClick === "function") {
                        console.log("[mia] send: calling React onClick");
                        nativeSubmit[submitReactKey].onClick({
                            target: nativeSubmit,
                            currentTarget: nativeSubmit,
                            preventDefault: function () { },
                            stopPropagation: function () { },
                            persist: function () { },
                            bubbles: true,
                            type: "click",
                            nativeEvent: new MouseEvent("click", { bubbles: true, cancelable: true, view: doc.defaultView })
                        });
                        console.log("[mia] send: called React onClick");
                    } else {
                        console.log("[mia] send: no React onClick, trying trusted click");
                        // Try to dispatch a trusted-like click event
                        var clickEvent = new MouseEvent("click", {
                            bubbles: true,
                            cancelable: true,
                            view: doc.defaultView,
                            detail: 1
                        });
                        nativeSubmit.dispatchEvent(clickEvent);
                        console.log("[mia] send: dispatched click event");
                        // Also try native click as fallback
                        setTimeout(function() {
                            if (nativeSubmit && !nativeSubmit.disabled) {
                                console.log("[mia] send: fallback native click");
                                nativeSubmit.click();
                            }
                        }, 50);
                    }
                } else if (attempts < 20) {
                    setTimeout(tryClick, 100);
                } else {
                    console.log("[mia] send: timeout waiting for button to enable");
                }
            }
            setTimeout(tryClick, 100);
            
            // Restore mia-pill-on after a delay to let submit complete
            setTimeout(function() {
                if (hadClass) doc.body.classList.add("mia-pill-on");
            }, 500);
            
        } else {
            console.log("[mia] send: nativeInput=" + !!nativeInput + ", nativeSubmit=" + !!nativeSubmit);
        }
        if (input) {
            input.value = "";
            input.style.height = "auto";
        }
    }

    if (submitBtn) {
        submitBtn.addEventListener("click", function () { send(); });
    }

    // ---- the command palette -------------------------------------
    // The listeners are attached to the document, not to the input
    // element: Streamlit replaces the markup on every rerun, and a
    // listener on the old node would never fire again.
    var view = doc.defaultView;
    if (view && !view.__miaCmdWired) {
        view.__miaCmdWired = true;
        doc.addEventListener("input", function (e) {
            var t = e.target;
            if (!t || t.id !== "mia-input") return;
            updateCommands();
        }, true);
        doc.addEventListener("keydown", function (e) {
            var t = e.target;
            if (!t || t.id !== "mia-input") return;
            if (!cmdBox() || !cmdBox().classList.contains("open")) return;
            if (e.key === "Escape") {
                cmdBox().classList.remove("open");
                e.preventDefault();
            } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                e.preventDefault();
                moveSel(e.key === "ArrowDown" ? 1 : -1);
            } else if (e.key === "Enter" || e.key === "Tab") {
                e.preventDefault();
                e.stopPropagation();
                runSel();
            }
        }, true);
    }

    if (input) {
        input.addEventListener("keydown", function (e) {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
            }
        });
        input.addEventListener("input", function () {
            input.style.height = "auto";
            input.style.height = Math.min(input.scrollHeight, 200) + "px";
        });
        input.addEventListener("blur", function () {
            // The list closes a moment later, so a click on an entry
            // still works.
            setTimeout(function () {
                if (cmdBox()) cmdBox().classList.remove("open");
            }, 250);
        });
    }

    // ============================================================
    //  THE COMMAND PALETTE — typing "/" opens it
    // ============================================================
    var COMMANDS = [
        { id: "skills",  ico: "\uD83E\uDDF0", name: "/skills",
          desc: "Choose the skills for this chat" },
        { id: "help",    ico: "\u2753", name: "/help",
          desc: "Show the commands" },
        { id: "clear",   ico: "\uD83D\uDDD1", name: "/clear",
          desc: "Empty this chat" },
        { id: "live",    ico: "\uD83C\uDFA7", name: "/live",
          desc: "Go to the live call" },
        { id: "library", ico: "\uD83D\uDCC4", name: "/library",
          desc: "Go to the library" },
        { id: "prompts", ico: "\u26A1", name: "/prompts",
          desc: "Go to the prompt library" },
        { id: "insights", ico: "\uD83D\uDCCA", name: "/insights",
          desc: "See how Mia is doing" },
        { id: "look",    ico: "\uD83D\uDC64", name: "/look",
          desc: "Change the 3D model" }
    ];
    var cmdSel = 0;
    var cmdShown = [];

    function updateCommands() {
        if (!cmdBox()) return;
        var el = doc.getElementById("mia-input");
        var v = el ? (el.value || "") : "";
        if (v.charAt(0) !== "/") {
            cmdBox().classList.remove("open");
            cmdShown = [];
            return;
        }
        var needle = v.slice(1).toLowerCase().trim();
        cmdShown = COMMANDS.filter(function (c) {
            // The name starts with a slash - the needle does not.
            var bare = c.name.slice(1).toLowerCase();
            return !needle || bare.indexOf(needle) === 0
                || c.desc.toLowerCase().indexOf(needle) >= 0;
        });
        if (!cmdShown.length) {
            cmdBox().classList.remove("open");
            return;
        }
        cmdSel = 0;
        drawCommands();
    }

    function drawCommands() {
        if (!cmdBox()) return;
        // The markup is built from pieces: a "<" in a script body
        // makes Streamlit's sanitizer throw the script away.
        var LT = String.fromCharCode(60);
        var html = "";
        for (var i = 0; i < cmdShown.length; i++) {
            var c = cmdShown[i];
            html += LT + 'div class="cmd' + (i === cmdSel ? " sel" : "")
                + '" data-cmd="' + c.id + '">'
                + LT + 'span class="cico">' + c.ico + LT + '/span>'
                + LT + 'span class="cname">' + c.name + LT + '/span>'
                + LT + 'span class="cdesc">' + c.desc + LT + '/span>'
                + LT + '/div>';
        }
        cmdBox().innerHTML = html;
        cmdBox().classList.add("open");
        var items = cmdBox().querySelectorAll(".cmd");
        for (var j = 0; j < items.length; j++) {
            items[j].addEventListener("mousedown", function (ev) {
                ev.preventDefault();
                var id = ev.currentTarget.getAttribute("data-cmd");
                runCommand(id);
            });
        }
    }

    function moveSel(step) {
        if (!cmdShown.length) return;
        cmdSel = (cmdSel + step + cmdShown.length) % cmdShown.length;
        drawCommands();
        var sel = cmdBox().querySelector(".cmd.sel");
        if (sel && sel.scrollIntoView) sel.scrollIntoView({block: "nearest"});
    }

    function runSel() {
        if (cmdShown[cmdSel]) runCommand(cmdShown[cmdSel].id);
    }

    function runCommand(id) {
        if (cmdBox()) cmdBox().classList.remove("open");
        var el = doc.getElementById("mia-input");
        if (el) { el.value = ""; el.style.height = "auto"; }
        // The commands that change something are done by Mia herself
        // (the server), so there is one place that knows the rules.
        if (id === "skills") {
            send("/skills");
            return;
        }
        if (id === "help") {
            send("/help");
            return;
        }
        if (id === "clear") {
            send("/clear");
            return;
        }
        var modes = {
            live: "\uD83C\uDFA7  Live Call",
            library: "\uD83D\uDCC4  Library", prompts: "\u26A1  Prompts",
            insights: "\uD83D\uDCCA  Insights", look: "\uD83D\uDC64  Look"
        };
        if (modes[id]) {
            switchMode(modes[id]);
            show(modes[id]);
        }
    }

    // Close menus on outside click
    doc.addEventListener("click", function (e) {
        if (menu && !menu.contains(e.target) && e.target !== plusBtn)
            menu.classList.remove("open");
        if (skillsMenu && !skillsMenu.contains(e.target) && e.target !== skillsBtn)
            skillsMenu.classList.remove("open");
        if (speedMenu && !speedMenu.contains(e.target) && e.target !== speedBtn)
            speedMenu.classList.remove("open");
    });

    console.log("[mia] pill v14 loaded — static markup, resilient toggles");
})();
"""


def injected_payload(visible: bool = True, modal_open: bool = False) -> str:
    """The exact HTML + JS that :func:`inject` sends to the browser.

    Exposed so the regression test can check what is really shipped
    instead of re-guessing how the pieces are assembled.
    """
    pill_display = "display:flex" if visible else "display:none"
    collapsed_display = "display:none" if visible else "display:flex"

    html = (
        PILL_MARKUP
        .replace(PILL_DISPLAY_PLACEHOLDER, pill_display)
        .replace(COLLAPSED_DISPLAY_PLACEHOLDER, collapsed_display)
    )

    js = (
        PILL_JS
        .replace(MODE_PLACEHOLDER, "true" if visible else "false")
        .replace(MODAL_OPEN_PLACEHOLDER, "true" if modal_open else "false")
        .replace("PILL_CSS_PLACEHOLDER",
                 PILL_CSS.replace("`", "\\`").replace("${", "\\${"))
    )

    return html + "<script>" + js + "</script>"


def inject(components_module, visible=True, modal_open=False):
    """Inject the pill UI into the app page.

    ``components_module`` may be either:

    * the ``streamlit`` module itself -- uses native ``st.html`` with
      ``unsafe_allow_javascript=True`` (recommended), or
    * ``streamlit.components.v1`` -- renders in an iframe; the script
      moves the static markup into the parent document.

    The markup is static HTML outside the <script>; the script must
    never contain HTML-like tag strings (Streamlit drops such scripts).

    ``modal_open`` hides the pill's chat row while a modal is open, so
    it cannot peek out from under the modal.
    """
    full = injected_payload(visible, modal_open)

    if getattr(components_module, "__name__", "") == "streamlit":
        components_module.html(full, unsafe_allow_javascript=True)
    else:
        components_module.html(full, height=0, width=0)
