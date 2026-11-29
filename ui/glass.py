"""The liquid-glass look.

Apple's "liquid glass" is not a blur alone - it is a **layer of glass
in front of something colourful**.  Three parts make it work:

1. something to refract (the colour fields behind the interface),
2. the glass itself (blur + saturation + a faint tint),
3. the light on the edge of the glass (a bright hairline at the top,
   a dark one at the bottom) and a little grain, so the surface does
   not look like flat plastic.

This module holds the stylesheet for all three.  It is sent after
``ui.theme.BASE_CSS``, so it wins over the plain dark theme.

Everything is CSS - there is no JavaScript, so it also works inside the
shadow root of the live-call component.
"""

#: The stylesheet of the glass.
GLASS_CSS = """
<style>
/* ============================================================
   1. the colour fields behind the glass
   Without something to refract, a blur is just grey.
   ============================================================ */
.stApp {
    background:
        radial-gradient(90vw 70vh at 62% 118%,
            rgba(96, 74, 255, 0.20) 0%, transparent 68%),
        radial-gradient(70vw 55vh at 84% -8%,
            rgba(0, 196, 255, 0.13) 0%, transparent 68%),
        radial-gradient(60vw 50vh at 16% -6%,
            rgba(255, 92, 168, 0.10) 0%, transparent 66%),
        #07070a !important;
    color: #ECECEC;
}
.stApp::before,
.stApp::after {
    content: "";
    position: fixed;
    z-index: 0;
    pointer-events: none;
    border-radius: 50%;
    filter: blur(90px);
    opacity: 0.62;
}
.stApp::before {
    width: 68vw;
    height: 68vw;
    left: 2vw;
    top: -26vw;
    background: radial-gradient(circle,
        rgba(77, 107, 254, 0.52) 0%,
        rgba(120, 87, 255, 0.22) 45%,
        transparent 70%);
    animation: mia-drift-a 34s ease-in-out infinite alternate;
}
.stApp::after {
    width: 54vw;
    height: 54vw;
    right: -16vw;
    bottom: -20vw;
    background: radial-gradient(circle,
        rgba(0, 212, 255, 0.34) 0%,
        rgba(0, 122, 255, 0.16) 48%,
        transparent 72%);
    animation: mia-drift-b 41s ease-in-out infinite alternate;
}
/* a third field - a warm one, so the glass has something to bend */
[data-testid="stAppViewContainer"]::before {
    content: "";
    position: fixed;
    z-index: 0;
    pointer-events: none;
    width: 40vw;
    height: 40vw;
    left: 34vw;
    bottom: -22vw;
    border-radius: 50%;
    filter: blur(90px);
    opacity: 0.45;
    background: radial-gradient(circle,
        rgba(255, 94, 168, 0.30) 0%,
        rgba(150, 60, 255, 0.12) 50%,
        transparent 72%);
    animation: mia-drift-c 47s ease-in-out infinite alternate;
}
@keyframes mia-drift-c {
    from { transform: translate3d(-4vw, 2vh, 0) scale(0.95); }
    to   { transform: translate3d(5vw, -5vh, 0) scale(1.15); }
}
@keyframes mia-drift-a {
    from { transform: translate3d(-4vw, 2vh, 0) scale(1); }
    to   { transform: translate3d(6vw, 6vh, 0) scale(1.12); }
}
@keyframes mia-drift-b {
    from { transform: translate3d(3vw, -3vh, 0) scale(1.08); }
    to   { transform: translate3d(-5vw, 4vh, 0) scale(0.94); }
}
[data-testid="stMainBlockContainer"],
[data-testid="stMain"],
[data-testid="stVerticalBlock"],
[data-testid="stHorizontalBlock"],
[data-testid="stAppViewContainer"] {
    background: transparent !important;
}
[data-testid="stMainBlockContainer"] { position: relative; z-index: 1; }

/* ============================================================
   2. the glass itself
   Every glass surface gets the same three layers:
   the tint, the blur, and the light on the edge.
   ============================================================ */
:root {
    --mia-glass-tint: rgba(255, 255, 255, 0.055);
    --mia-glass-blur: blur(26px) saturate(180%);
    --mia-glass-edge: rgba(255, 255, 255, 0.16);
    --mia-glass-shadow:
        0 1px 0 rgba(255, 255, 255, 0.10) inset,
        0 -1px 0 rgba(0, 0, 0, 0.35) inset,
        0 12px 34px -14px rgba(0, 0, 0, 0.75);
    --mia-grain:
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.42'/%3E%3C/svg%3E");
}

/* the sidebar is the oldest glass of the interface */
section[data-testid="stSidebar"] {
    background-image:
        radial-gradient(48vw 48vw at -14% 6%,
            rgba(126, 96, 255, 0.24) 0%, transparent 62%),
        radial-gradient(42vw 42vw at 0% 96%,
            rgba(0, 168, 255, 0.18) 0%, transparent 62%),
        linear-gradient(180deg,
            rgba(21, 21, 28, 0.50) 0%,
            rgba(11, 11, 16, 0.64) 100%) !important;
    backdrop-filter: var(--mia-glass-blur) !important;
    -webkit-backdrop-filter: var(--mia-glass-blur) !important;
    border-right: 1px solid rgba(255, 255, 255, 0.09) !important;
    box-shadow: 1px 0 0 rgba(255, 255, 255, 0.05) inset,
                18px 0 48px -30px rgba(0, 0, 0, 0.9) !important;
}
section[data-testid="stSidebar"] > div:first-child {
    position: relative;
}
/* Streamlit paints the head of the sidebar in solid black - that
   would be a hole in the glass.  The rule needs the same strength
   as the one in the theme, so it carries the sidebar prefix too. */
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
    background: linear-gradient(180deg,
        rgba(14, 14, 20, 0.32) 0%,
        rgba(14, 14, 20, 0.00) 100%) !important;
    backdrop-filter: blur(12px) saturate(150%) !important;
    -webkit-backdrop-filter: blur(12px) saturate(150%) !important;
    box-shadow: none !important;
}
section[data-testid="stSidebar"] > div:first-child::after {
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image: var(--mia-grain);
    opacity: 0.030;
    mix-blend-mode: overlay;
}

/* ============================================================
   3. the buttons - glass chips
   ============================================================ */
[data-testid="stSidebar"] [data-testid="stButton"] button,
[data-testid="stPopoverBody"] [data-testid="stButton"] button,
[data-testid="stChatMessage"] [data-testid="stButton"] button,
[data-testid="stTabPanel"] [data-testid="stButton"] button,
section[role="dialog"] [data-testid="stButton"] button,
[data-testid="stButton"] button {
    background-color: transparent !important;
    background-image:
        linear-gradient(126deg, rgba(255, 255, 255, 0.12) 0%,
                                rgba(255, 255, 255, 0) 40%),
        linear-gradient(180deg,
            rgba(255, 255, 255, 0.085) 0%,
            rgba(255, 255, 255, 0.028) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.09) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.11) inset,
                0 6px 18px -10px rgba(0, 0, 0, 0.8) !important;
    backdrop-filter: blur(14px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(14px) saturate(160%) !important;
    transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1),
                box-shadow 0.22s ease, background 0.22s ease,
                border-color 0.22s ease !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover,
[data-testid="stPopoverBody"] [data-testid="stButton"] button:hover,
[data-testid="stChatMessage"] [data-testid="stButton"] button:hover,
[data-testid="stTabPanel"] [data-testid="stButton"] button:hover,
section[role="dialog"] [data-testid="stButton"] button:hover,
[data-testid="stButton"] button:hover {
    background: linear-gradient(180deg,
        rgba(120, 150, 255, 0.34) 0%,
        rgba(77, 107, 254, 0.15) 100%) !important;
    border-color: rgba(150, 175, 255, 0.45) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.22) inset,
                0 0 0 1px rgba(120, 150, 255, 0.22),
                0 10px 30px -12px rgba(77, 107, 254, 0.65) !important;
    transform: translateY(-1px) !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] button:active,
[data-testid="stPopoverBody"] [data-testid="stButton"] button:active,
[data-testid="stChatMessage"] [data-testid="stButton"] button:active,
[data-testid="stButton"] button:active {
    transform: translateY(0) scale(0.985) !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"],
[data-testid="stPopoverBody"] [data-testid="stButton"] button[kind="primary"],
[data-testid="stButton"] button[kind="primary"] {
    background: linear-gradient(180deg,
        rgba(125, 155, 255, 0.42) 0%,
        rgba(77, 107, 254, 0.20) 100%) !important;
    border-color: rgba(163, 187, 255, 0.50) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.25) inset,
                0 10px 28px -12px rgba(77, 107, 254, 0.55) !important;
}

/* ============================================================
   4. the panels - cards, expanders, dialogs
   ============================================================ */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stExpander"],
[data-testid="stPopoverBody"],
section[role="dialog"] {
    background-color: transparent !important;
    background-image:
        linear-gradient(128deg, rgba(255, 255, 255, 0.13) 0%,
                                rgba(255, 255, 255, 0) 34%),
        linear-gradient(160deg,
            rgba(255, 255, 255, 0.075) 0%,
            rgba(255, 255, 255, 0.028) 42%,
            rgba(255, 255, 255, 0.045) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.10) !important;
    border-radius: 18px !important;
    box-shadow: var(--mia-glass-shadow) !important;
    backdrop-filter: var(--mia-glass-blur) !important;
    -webkit-backdrop-filter: var(--mia-glass-blur) !important;
}
/* The backdrop of a dialog is not a panel - it only has to dim the
   page behind it.  (Streamlit puts the panel into a portal, so the
   test-id of the dialog is the backdrop, not the glass.) */
[data-testid="stDialog"] {
    background: rgba(4, 4, 9, 0.58) !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    backdrop-filter: blur(7px) saturate(120%) !important;
    -webkit-backdrop-filter: blur(7px) saturate(120%) !important;
}
section[role="dialog"] {
    border-radius: 24px !important;
    border-color: rgba(255, 255, 255, 0.14) !important;
    overflow: hidden;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    position: relative;
}
[data-testid="stVerticalBlockBorderWrapper"]::after,
section[role="dialog"]::after {
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    border-radius: inherit;
    background-image: var(--mia-grain);
    opacity: 0.028;
    mix-blend-mode: overlay;
}
[data-testid="stExpander"] {
    border-radius: 16px !important;
    background-color: transparent !important;
    background-image:
        linear-gradient(128deg, rgba(255, 255, 255, 0.10) 0%,
                                rgba(255, 255, 255, 0) 32%),
        linear-gradient(160deg,
            rgba(255, 255, 255, 0.055) 0%,
            rgba(255, 255, 255, 0.022) 100%) !important;
}
[data-testid="stExpander"] summary:hover {
    background: rgba(255, 255, 255, 0.05) !important;
}
[data-testid="stDialog"] > div { background: transparent !important; }

/* ============================================================
   5. the fields
   ============================================================ */
[data-testid="stTextInputField"],
[data-testid="stTextAreaRootElement"] textarea,
[data-baseweb="select"] > div {
    background: rgba(255, 255, 255, 0.055) !important;
    border: 1px solid rgba(255, 255, 255, 0.10) !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.07) inset !important;
    backdrop-filter: blur(14px) saturate(150%) !important;
    -webkit-backdrop-filter: blur(14px) saturate(150%) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
[data-testid="stTextInputField"]:focus-within,
[data-testid="stTextAreaRootElement"] textarea:focus {
    border-color: rgba(140, 165, 255, 0.55) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.12) inset,
                0 0 0 3px rgba(77, 107, 254, 0.20) !important;
}
[data-testid="stTextInputField"] input,
[data-testid="stTextAreaRootElement"] textarea {
    background: transparent !important;
    color: #ECECEC !important;
}
[data-testid="stRadio"] label,
[data-testid="stCheckbox"] label {
    background: rgba(255, 255, 255, 0.04) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 12px !important;
    transition: background 0.2s ease, border-color 0.2s ease !important;
}
[data-testid="stRadio"] label:hover,
[data-testid="stCheckbox"] label:hover {
    background: rgba(255, 255, 255, 0.085) !important;
    border-color: rgba(140, 165, 255, 0.35) !important;
}

/* ============================================================
   6. the tabs - a row of glass pills
   ============================================================ */
[data-testid="stTabs"] [role="tablist"] {
    background: transparent !important;
    gap: 0.3rem !important;
}
[data-testid="stTabs"] [role="tab"] {
    background: rgba(255, 255, 255, 0.045) !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 11px !important;
    padding: 0.35rem 0.75rem !important;
    margin-bottom: 0.5rem !important;
    transition: background 0.22s ease, border-color 0.22s ease,
                color 0.22s ease, transform 0.22s ease !important;
}
[data-testid="stTabs"] [role="tab"]:hover {
    background: rgba(255, 255, 255, 0.085) !important;
    border-color: rgba(255, 255, 255, 0.16) !important;
    transform: translateY(-1px) !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    background: linear-gradient(180deg,
        rgba(125, 155, 255, 0.40) 0%,
        rgba(77, 107, 254, 0.20) 100%) !important;
    border-color: rgba(163, 187, 255, 0.50) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.20) inset,
                0 8px 24px -12px rgba(77, 107, 254, 0.6) !important;
    color: #FFFFFF !important;
}
[data-testid="stTabPanel"] {
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    border-radius: 18px !important;
    padding: 1rem 1.1rem !important;
    background-color: transparent !important;
    background-image:
        linear-gradient(128deg, rgba(255, 255, 255, 0.09) 0%,
                                rgba(255, 255, 255, 0) 30%),
        linear-gradient(160deg,
            rgba(255, 255, 255, 0.05) 0%,
            rgba(255, 255, 255, 0.018) 100%) !important;
    box-shadow: var(--mia-glass-shadow) !important;
    backdrop-filter: blur(20px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(20px) saturate(160%) !important;
}

/* ============================================================
   7. the chat - the messages
   Only the message of the user is a bubble of glass; the answer of
   Mia is plain text on the left (the alignment of the chat of Kimi).
   ============================================================ */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
    background-color: transparent !important;
    background-image: none !important;
    border: none !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
}
/* The bubble of the user is the glass - not the whole row. */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])
    [data-testid="stChatMessageContent"] {
    background-color: rgba(255, 255, 255, 0.055) !important;
    background-image:
        linear-gradient(128deg, rgba(255, 255, 255, 0.11) 0%,
                                rgba(255, 255, 255, 0) 30%),
        linear-gradient(160deg,
            rgba(255, 255, 255, 0.055) 0%,
            rgba(255, 255, 255, 0.022) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.075) !important;
    border-radius: 18px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.08) inset,
                0 12px 28px -18px rgba(0, 0, 0, 0.8) !important;
    backdrop-filter: blur(18px) saturate(150%) !important;
    -webkit-backdrop-filter: blur(18px) saturate(150%) !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) {
    background-color: transparent !important;
    background-image: none !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
}

/* ============================================================
   8. the pill of Mia - the glass bar at the bottom
   ============================================================ */
#mia-pill {
    background-color: transparent !important;
    background-image:
        linear-gradient(122deg, rgba(255, 255, 255, 0.16) 0%,
                                rgba(255, 255, 255, 0) 32%),
        linear-gradient(180deg,
            rgba(255, 255, 255, 0.095) 0%,
            rgba(255, 255, 255, 0.032) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.13) !important;
    border-radius: 26px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.15) inset,
                0 -1px 0 rgba(0, 0, 0, 0.30) inset,
                0 18px 44px -18px rgba(0, 0, 0, 0.88) !important;
    backdrop-filter: var(--mia-glass-blur) !important;
    -webkit-backdrop-filter: var(--mia-glass-blur) !important;
}
#mia-input {
    background: transparent !important; border: none !important;
    outline: none; resize: none; color: #ECECEC; font-size: 15px;
    line-height: 1.5;
    min-height: 26px; max-height: 200px; padding: 6px 8px;
    font-family: inherit; width: 100%; box-sizing: border-box;
}
#mia-input::placeholder { color: rgba(235, 235, 245, 0.45) !important; }
#mia-pill:focus-within {
    border-color: rgba(140, 170, 255, 0.55) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.20) inset,
                0 0 0 3px rgba(77, 107, 254, 0.18),
                0 20px 50px -18px rgba(77, 107, 254, 0.45) !important;
}
.mia-btn {
    background: transparent !important; border: none !important;
    color: #a8a8ae; border-radius: 50%;
    cursor: pointer; display: flex; align-items: center;
    justify-content: center; font-size: 17px;
    transition: background .12s, color .12s; flex-shrink: 0;
    padding: 0; font-family: inherit; line-height: 1;
}
.mia-btn:hover {
    background: rgba(255, 255, 255, 0.10) !important;
    color: #fff !important;
}
.mia-btn.active {
    background: linear-gradient(180deg,
        rgba(125, 155, 255, 0.85) 0%,
        rgba(77, 107, 254, 0.70) 100%) !important;
    color: #fff !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.35) inset,
                0 6px 16px -6px rgba(77, 107, 254, 0.7) !important;
}
.mia-text {
    color: #a8a8ae !important; font-size: 12.5px; padding: 4px 10px;
    border-radius: 8px; cursor: pointer;
    display: flex; align-items: center; gap: 4px;
    transition: all .12s; user-select: nowrap; white-space: nowrap;
    border: 1px solid transparent !important;
}
.mia-text:hover {
    background: rgba(255, 255, 255, 0.10) !important;
    color: #fff !important;
}
.mia-text.on {
    color: #BFD0FF !important;
    background: rgba(90, 120, 240, 0.22) !important;
    border-color: rgba(140, 170, 255, 0.25) !important;
}
.mia-submit {
    background: linear-gradient(180deg, #ffffff 0%, #d9e2ff 100%) !important;
    border: none !important; color: #0a0a0a;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.9) inset,
                0 8px 22px -8px rgba(255, 255, 255, 0.55) !important;
    transition: transform .15s, box-shadow .2s;
}
.mia-submit:hover { transform: translateY(-1px) scale(1.04); }
#mia-commands {
    background-image:
        linear-gradient(170deg,
            rgba(30, 30, 40, 0.55) 0%,
            rgba(16, 16, 24, 0.72) 100%) !important;
    background-color: transparent !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    border-radius: 18px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.16) inset,
                0 30px 70px -24px rgba(0, 0, 0, 0.9) !important;
    backdrop-filter: blur(28px) saturate(180%) !important;
    -webkit-backdrop-filter: blur(28px) saturate(180%) !important;
}
#mia-commands .cmd {
    border-radius: 11px !important;
    transition: background 0.18s ease !important;
}
#mia-commands .cmd:hover,
#mia-commands .cmd.sel {
    background: rgba(255, 255, 255, 0.07) !important;
}

/* ============================================================
   9. the greeting of the chat
   ============================================================ */
.hero {
    padding: 3rem 2rem 2.2rem !important;
    border-radius: 26px !important;
    background-color: transparent !important;
    background-image:
        linear-gradient(128deg, rgba(255, 255, 255, 0.10) 0%,
                                rgba(255, 255, 255, 0) 36%),
        linear-gradient(160deg,
            rgba(255, 255, 255, 0.055) 0%,
            rgba(255, 255, 255, 0.020) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.085) !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.10) inset,
                0 24px 60px -30px rgba(0, 0, 0, 0.9) !important;
    backdrop-filter: blur(22px) saturate(170%) !important;
    -webkit-backdrop-filter: blur(22px) saturate(170%) !important;
}
.hero-title {
    color: #F7F7FB !important;
    text-shadow: 0 2px 18px rgba(120, 150, 255, 0.22) !important;
}
.hero-sub { color: rgba(210, 214, 230, 0.62) !important; }

/* ============================================================
   10. the avatar and the 3D stage
   ============================================================ */
#mia-avatar-dock {
    background-color: transparent !important;
    background-image:
        linear-gradient(130deg, rgba(255, 255, 255, 0.14) 0%,
                                rgba(255, 255, 255, 0) 36%),
        linear-gradient(180deg,
            rgba(255, 255, 255, 0.075) 0%,
            rgba(255, 255, 255, 0.022) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.11) !important;
    border-radius: 20px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.13) inset,
                0 20px 50px -20px rgba(0, 0, 0, 0.9) !important;
    backdrop-filter: blur(24px) saturate(170%) !important;
    -webkit-backdrop-filter: blur(24px) saturate(170%) !important;
}
#mia-look-stage {
    background-color: transparent !important;
    background-image:
        linear-gradient(130deg, rgba(255, 255, 255, 0.12) 0%,
                                rgba(255, 255, 255, 0) 34%),
        linear-gradient(170deg,
            rgba(255, 255, 255, 0.06) 0%,
            rgba(255, 255, 255, 0.018) 100%) !important;
    border: 1px solid rgba(255, 255, 255, 0.10) !important;
    border-radius: 20px !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.10) inset,
                0 24px 60px -26px rgba(0, 0, 0, 0.9) !important;
    backdrop-filter: blur(22px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(22px) saturate(160%) !important;
}

/* ============================================================
   11. the small things - metrics, tables, scrollbars
   ============================================================ */
[data-testid="stMetric"] {
    background: rgba(255, 255, 255, 0.045) !important;
    border: 1px solid rgba(255, 255, 255, 0.085) !important;
    border-radius: 16px !important;
    padding: 0.7rem 0.9rem !important;
    box-shadow: 0 1px 0 rgba(255, 255, 255, 0.07) inset !important;
    backdrop-filter: blur(14px) saturate(150%) !important;
    -webkit-backdrop-filter: blur(14px) saturate(150%) !important;
}
[data-testid="stDataFrame"] {
    border-radius: 14px !important;
    overflow: hidden;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
}
[data-testid="stHeader"] { background: transparent !important; }
.stMarkdown a {
    color: #9db4ff !important;
    text-decoration-color: rgba(157, 180, 255, 0.4) !important;
}
hr { border-color: rgba(255, 255, 255, 0.10) !important; }
::-webkit-scrollbar { width: 9px; height: 9px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb {
    background: rgba(255, 255, 255, 0.13);
    border-radius: 8px;
}
::-webkit-scrollbar-thumb:hover { background: rgba(255, 255, 255, 0.24); }
</style>
"""
