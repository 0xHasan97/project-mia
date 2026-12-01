"""Sidebar collapse — our own « and » buttons, both fully styled."""

COLLAPSE_JS = r"""
<div style="display:none"></div>
<script>
(function () {
    let p, doc;
    try {
        // Works inside a components iframe and when injected directly
        // into the app page via st.html().
        p = (window.parent && window.parent.document) ? window.parent : window;
        doc = p.document;
    }
    catch (e) { console.error("[mia] parent blocked:", e); return; }
    if (!doc || !doc.body) return;

    // The script is re-injected on every Streamlit rerun. Installing a
    // fresh interval, ResizeObserver and MutationObserver each time made
    // the page accumulate hundreds of live observers. Install once and
    // just refresh the button positions afterwards.
    const KEY = "__miaCollapseState";
    if (p[KEY]) {
        p[KEY].update();
        return;
    }

    ["mia-expand-btn", "mia-collapse-btn", "mia-collapse-style"]
        .forEach(id => {
            const el = doc.getElementById(id);
            if (el) el.remove();
        });

    // Clear stuck inline styles from earlier versions
    const sb0 = doc.querySelector('[data-testid="stSidebar"]');
    if (sb0) {
        ["transform", "margin-left", "left", "position",
         "visibility", "display", "opacity"].forEach(prop => {
            sb0.style.removeProperty(prop);
        });
    }
    doc.body.classList.remove("mia-collapsed");

    // ---- Hide Streamlit's native buttons entirely ----
    const styleEl = doc.createElement("style");
    styleEl.id = "mia-collapse-style";
    styleEl.textContent = `
    [data-testid="stSidebarCollapseButton"] {
        position: absolute !important;
        opacity: 0 !important;
        width: 1px !important;
        height: 1px !important;
        overflow: hidden !important;
        pointer-events: auto !important;
        z-index: -1 !important;
    }
    [data-testid="stExpandSidebarButton"] {
        position: absolute !important;
        opacity: 0 !important;
        width: 1px !important;
        height: 1px !important;
        overflow: hidden !important;
        pointer-events: auto !important;
        z-index: -1 !important;
    }
    `;
    doc.head.appendChild(styleEl);

    // ============================================================
    //  Our own visible buttons (styled exactly like v18's blue box)
    // ============================================================
    // The colours come from the page: the light theme gives its own
    // values, and nobody has to know about the other theme here.
    const BASE_BG = "var(--mia-collapse-bg, #141414)";
    const BASE_BORDER = "var(--mia-collapse-border, #2a2a2e)";
    const BASE_COLOR = "var(--mia-collapse-fg, #cccccc)";
    const HOVER_BG = "#4D6BFE";
    const HOVER_GLOW = "0 0 0 4px rgba(77,107,254,0.25), 0 0 24px rgba(77,107,254,0.55)";

    function makeButton(id, symbol, onClick) {
        const b = doc.createElement("button");
        b.id = id;
        b.type = "button";
        b.innerHTML = symbol;

        const style = {
            position: "fixed",
            width: "44px",
            height: "44px",
            background: BASE_BG,
            border: "1px solid " + BASE_BORDER,
            "border-radius": "10px",
            color: BASE_COLOR,
            "font-size": "22px",
            "font-weight": "600",
            "font-family": "'Inter', sans-serif",
            "line-height": "1",
            cursor: "pointer",
            "z-index": "2147483647",
            "padding": "0",
            "box-shadow": "0 4px 14px rgba(0,0,0,0.6)",
            "transition": "background 0.15s, box-shadow 0.15s, transform 0.15s, border-color 0.15s, color 0.15s",
            "display": "none",
            "align-items": "center",
            "justify-content": "center",
        };
        for (const k in style) b.style.setProperty(k, style[k], "important");

        b.addEventListener("mouseenter", () => {
            b.style.setProperty("background", HOVER_BG, "important");
            b.style.setProperty("border-color", HOVER_BG, "important");
            b.style.setProperty("color", "#fff", "important");
            b.style.setProperty("box-shadow", HOVER_GLOW, "important");
            b.style.setProperty("transform", "scale(1.06)", "important");
        });
        b.addEventListener("mouseleave", () => {
            b.style.setProperty("background", BASE_BG, "important");
            b.style.setProperty("border-color", BASE_BORDER, "important");
            b.style.setProperty("color", BASE_COLOR, "important");
            b.style.setProperty("box-shadow", "0 4px 14px rgba(0,0,0,0.6)", "important");
            b.style.setProperty("transform", "scale(1)", "important");
        });

        b.addEventListener("click", (e) => {
            e.preventDefault();
            e.stopPropagation();
            onClick();
            // Track animation continuously
            if (_rafId) cancelAnimationFrame(_rafId);
            let steps = 0;
            function track() {
                update();
                steps++;
                if (steps > 40) return;
                _rafId = requestAnimationFrame(track);
            }
            _rafId = requestAnimationFrame(track);
        });

        doc.body.appendChild(b);
        return b;
    }

    // ---- Collapse « button ----
    const collapseBtn = makeButton("mia-collapse-btn", "«", () => {
        const native = doc.querySelector('[data-testid="stSidebarCollapseButton"]');
        if (native) {
            const inner = native.querySelector("button") || native;
            inner.click();
        }
    });
    collapseBtn.title = "Collapse sidebar";
    collapseBtn.setAttribute("aria-label", "Collapse sidebar");

    // ---- Expand » button ----
    const expandBtn = makeButton("mia-expand-btn", "»", () => {
        const native = doc.querySelector('[data-testid="stExpandSidebarButton"]');
        if (native) {
            const inner = native.querySelector("button, [role='button']") || native;
            inner.click();
        }
    });
    expandBtn.title = "Open sidebar";
    expandBtn.setAttribute("aria-label", "Expand sidebar");

    // ============================================================
    //  Position buttons based on sidebar state
    // ============================================================
    function update() {
        const sidebar = doc.querySelector('[data-testid="stSidebar"]');
        if (!sidebar) return;

        const rect = sidebar.getBoundingClientRect();
        const style = p.getComputedStyle(sidebar);
        const transform = style.transform;
        const marginLeft = parseInt(style.marginLeft) || 0;
        const isTranslated =
            transform !== "none" && transform !== "matrix(1, 0, 0, 1, 0, 0)";
        const collapsed =
            rect.width < 100 ||
            rect.left < -50 ||
            isTranslated ||
            marginLeft < -100 ||
            style.display === "none" ||
            style.visibility === "hidden";

        if (collapsed) {
            collapseBtn.style.setProperty("display", "none", "important");
            expandBtn.style.setProperty("display", "flex", "important");
            expandBtn.style.setProperty("top", "12px", "important");
            expandBtn.style.setProperty("left", "12px", "important");
        } else {
            collapseBtn.style.setProperty("display", "flex", "important");
            expandBtn.style.setProperty("display", "none", "important");

            const sidebarRight = rect.left + rect.width;
            collapseBtn.style.setProperty(
                "top", (rect.top + 14) + "px", "important");
            collapseBtn.style.setProperty(
                "left", (sidebarRight - 56) + "px", "important");
        }
    }

    // Use ResizeObserver + MutationObserver for style changes
    const sidebar = doc.querySelector('[data-testid="stSidebar"]');
    if (sidebar && typeof ResizeObserver !== "undefined") {
        new ResizeObserver(update).observe(sidebar);
    }
    if (sidebar && typeof MutationObserver !== "undefined") {
        new MutationObserver(update).observe(sidebar, {
            attributes: true,
            attributeFilter: ["style", "class"],
        });
    }
    p.addEventListener("resize", update);
    // Light polling: only runs update() when sidebar state actually changes
    let _lastCollapsed = null;
    let _rafId = null;
    const _pollId = setInterval(() => {
        const rect = sidebar?.getBoundingClientRect();
        const style = sidebar ? p.getComputedStyle(sidebar) : null;
        const transform = style?.transform || "none";
        const marginLeft = parseInt(style?.marginLeft) || 0;
        const isTranslated =
            transform !== "none" && transform !== "matrix(1, 0, 0, 1, 0, 0)";
        const collapsed =
            rect?.width < 100 ||
            rect?.left < -50 ||
            isTranslated ||
            marginLeft < -100 ||
            style?.display === "none" ||
            style?.visibility === "hidden";
        if (collapsed !== _lastCollapsed) {
            _lastCollapsed = collapsed;
            update();
        }
    }, 120);
    update();

    // Remember the live pieces so a later re-injection can reuse them
    // instead of adding another set of observers.
    p[KEY] = { update: update, pollId: _pollId, rafId: _rafId };

    console.log("[mia] collapse v22 loaded — ResizeObserver + MutationObserver");
})();
</script>
"""


def inject(components_module):
    """Inject the sidebar collapse UI.

    Accepts either ``streamlit.components.v1`` (deprecated) or the
    ``streamlit`` module itself, which uses the modern ``st.html``.
    """
    if (hasattr(components_module, "html")
            and getattr(components_module, "__name__", "") == "streamlit"):
        components_module.html(COLLAPSE_JS, unsafe_allow_javascript=True)
        return
    components_module.html(COLLAPSE_JS, height=0, width=0)