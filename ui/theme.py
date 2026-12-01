"""Base CSS — dark theme, popovers, blue glow hover everywhere."""

BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
* { font-family: 'Inter', -apple-system, sans-serif; }

.stApp { background: #0a0a0a !important; color: #ECECEC; }
#MainMenu, footer { visibility: hidden; }
[data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] { display: none !important; }
/* Streamlit's own advertisement for its "skills" - a white card in
   the middle of the dark page. */
[data-testid="stSkillsNudge"], [data-testid="stSkillsNudgeAnchor"] {
    display: none !important;
}

/* The buttons of Mia (the one that folds the sidebar away) take
   their colours from here - the light theme has its own. */
:root {
    --mia-collapse-bg: #141414;
    --mia-collapse-border: #2a2a2e;
    --mia-collapse-fg: #cccccc;
}

/* ============================================================
   SIDEBAR
   ============================================================ */
section[data-testid="stSidebar"] {
    background: #0a0a0a !important;
    border-right: 1px solid #1a1a1a !important;
    min-width: 280px !important;
    max-width: 280px !important;
    transition-duration: 0.12s !important;
}
section[data-testid="stSidebar"] > div:first-child {
    padding: 0.9rem 0.6rem 0.75rem !important;
}

/* ============================================================
   BRAND + SECTION LABELS
   ============================================================ */
.brand {
    padding: 0.4rem 0.8rem 0.9rem;
    font-size: 1.05rem;
    font-weight: 600;
    color: #FFFFFF;
}
.sec {
    font-size: 0.68rem;
    color: #555;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    margin: 1.1rem 0 0.4rem;
    padding: 0 0.9rem;
}
.cat-pop-active, .cat-pop-idle { display: none !important; }

/* ============================================================
   BASE SIDEBAR BUTTONS
   ============================================================ */
[data-testid="stSidebar"] [data-testid="stButton"] > button {
    background: transparent !important;
    border: 1px solid transparent !important;
    color: #b8b8bd !important;
    font-size: 0.86rem !important;
    font-weight: 500 !important;
    padding: 0.5rem 0.75rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    border-radius: 10px !important;
    min-height: 34px !important;
    width: 100% !important;
    box-sizing: border-box !important;
    transition: all 0.18s cubic-bezier(.4,0,.2,1) !important;
    outline: none !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] > button:focus,
[data-testid="stSidebar"] [data-testid="stButton"] > button:focus-visible {
    outline: none !important;
    box-shadow: none !important;
    border-color: transparent !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] > button p,
[data-testid="stSidebar"] [data-testid="stButton"] > button span {
    color: inherit !important;
    font-size: 0.86rem !important;
    font-weight: inherit !important;
    text-align: left !important;
    margin: 0 !important;
}
/* Streamlit centres the label inside its own wrapper div.  Without
   this the plain buttons ("New chat", "Memory", ...) are centred while
   the popover buttons ("Talk", "Create", ...) are left aligned - the
   sidebar looked like a mixture of two different menus. */
[data-testid="stSidebar"] [data-testid="stButton"] > button > div {
    justify-content: flex-start !important;
}
[data-testid="stSidebar"] [data-testid="stButton"] > button > div > span {
    justify-content: flex-start !important;
}

/* the collapse button must not scroll over the modes */
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
    position: sticky !important;
    top: 0 !important;
    z-index: 6 !important;
    background: #0a0a0a !important;
}

/* the small labels of the sidebar (e.g. "Mia's look") */
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] {
    font-size: 0.72rem !important;
    color: #6f6f78 !important;
    letter-spacing: 0.02em;
    margin-bottom: 0.1rem !important;
}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    font-size: 0.72rem !important;
    color: #6f6f78 !important;
}

/* ============================================================
   SEARCH INPUT
   ============================================================ */
[class*="st-key-conv_search_input"] input {
    background: #141416 !important;
    border: 1px solid #26262c !important;
    color: #ddd !important;
    border-radius: 8px !important;
    font-size: 0.82rem !important;
    height: 32px !important;
    padding: 0 10px !important;
}
[class*="st-key-conv_search_input"] input:focus {
    border-color: #4D6BFE !important;
    box-shadow: 0 0 0 3px rgba(77,107,254,0.15) !important;
}
[class*="st-key-conv_search_input"] input::placeholder {
    color: #555 !important;
}

/* ============================================================
   CHAT LIST ICON BUTTONS — pin / rename / delete
   ============================================================ */
[class*="st-key-pin_"] button,
[class*="st-key-ren_"] button,
[class*="st-key-del_"] button {
    min-width: 26px !important;
    max-width: 26px !important;
    width: 26px !important;
    min-height: 26px !important;
    max-height: 26px !important;
    height: 26px !important;
    padding: 0 !important;
    border-radius: 6px !important;
    font-size: 13px !important;
    font-weight: 700 !important;
    justify-content: center !important;
    align-items: center !important;
    text-align: center !important;
    color: #777 !important;
    background: rgba(255,255,255,0.03) !important;
    border: 1px solid rgba(255,255,255,0.05) !important;
    transition: all 0.15s ease !important;
}
[class*="st-key-pin_"] button p,
[class*="st-key-ren_"] button p,
[class*="st-key-del_"] button p {
    text-align: center !important;
    margin: 0 !important;
    font-size: 13px !important;
    line-height: 1 !important;
}
[class*="st-key-pin_"] button:hover,
[class*="st-key-ren_"] button:hover {
    background: #4D6BFE !important;
    color: #fff !important;
    border-color: #4D6BFE !important;
    box-shadow:
        0 0 0 2px rgba(77,107,254,0.35),
        0 0 12px rgba(77,107,254,0.45) !important;
}
[class*="st-key-del_"] button:hover {
    background: #F87171 !important;
    color: #fff !important;
    border-color: #F87171 !important;
    box-shadow:
        0 0 0 2px rgba(248,113,113,0.35),
        0 0 12px rgba(248,113,113,0.45) !important;
}

/* Rename save/cancel row */
[class*="st-key-rsave_"] button {
    background: #4D6BFE !important;
    color: #fff !important;
    border: 1px solid #4D6BFE !important;
    min-height: 32px !important;
    border-radius: 8px !important;
    font-size: 0.82rem !important;
}
[class*="st-key-rsave_"] button:hover {
    background: #5B7AFF !important;
    box-shadow: 0 0 16px rgba(77,107,254,0.55) !important;
}
[class*="st-key-rcancel_"] button {
    background: rgba(255,255,255,0.05) !important;
    color: #aaa !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    min-height: 32px !important;
    border-radius: 8px !important;
    font-size: 0.82rem !important;
}
[class*="st-key-rcancel_"] button:hover {
    background: rgba(255,255,255,0.08) !important;
    color: #ddd !important;
}

/* ============================================================
   CATEGORY POPOVER TRIGGERS
   ============================================================ */
[class*="st-key-catpop_"] {
    margin-top: 8px !important;
}
[class*="st-key-catpop_"] button {
    background: linear-gradient(
        90deg,
        rgba(30, 30, 36, 0.9) 0%,
        rgba(22, 22, 26, 0.9) 100%
    ) !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    color: #FFFFFF !important;
    font-size: 0.95rem !important;
    font-weight: 700 !important;
    padding: 0.65rem 0.85rem !important;
    min-height: 44px !important;
    width: 100% !important;
    border-radius: 10px !important;
    justify-content: flex-start !important;
    text-align: left !important;
    transition: all 0.18s ease !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4) !important;
    position: relative !important;
    cursor: pointer !important;
    outline: none !important;
}
[class*="st-key-catpop_"] button p,
[class*="st-key-catpop_"] button span {
    color: inherit !important;
    font-size: 0.95rem !important;
    font-weight: 700 !important;
    text-align: left !important;
}
[class*="st-key-catpop_"] button:hover {
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
    color: #FFFFFF !important;
    box-shadow:
        0 0 0 3px rgba(77, 107, 254, 0.35),
        0 0 20px rgba(77, 107, 254, 0.55) !important;
}
[class*="st-key-catpop_"] button:focus,
[class*="st-key-catpop_"] button:focus-visible {
    outline: none !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4) !important;
}
[class*="st-key-catpop_"]:has(.cat-pop-active) button {
    background: linear-gradient(
        90deg,
        rgba(139, 92, 246, 0.42) 0%,
        rgba(139, 92, 246, 0.15) 100%
    ) !important;
    border: 1px solid rgba(139, 92, 246, 0.70) !important;
    box-shadow:
        0 0 0 1px rgba(139, 92, 246, 0.40),
        0 0 16px rgba(139, 92, 246, 0.30),
        0 0 32px rgba(139, 92, 246, 0.12) !important;
}
[class*="st-key-catpop_"]:has(.cat-pop-active) button::before {
    content: "";
    position: absolute;
    left: 0;
    top: 20%;
    bottom: 20%;
    width: 3px;
    background: #A78BFA;
    border-radius: 0 3px 3px 0;
    box-shadow: 0 0 12px rgba(167, 139, 250, 1);
    z-index: 1;
}
[class*="st-key-catpop_"]:has(.cat-pop-active) button:hover {
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
}
[class*="st-key-catpop_"]:has(.cat-pop-active) button:hover::before {
    background: #FFFFFF !important;
}

/* ============================================================
   POPOVER CONTENT
   ============================================================ */
[data-testid="stPopoverBody"],
div[data-baseweb="popover"] > div {
    background: #141416 !important;
    border: 1px solid #2a2a30 !important;
    border-radius: 12px !important;
    box-shadow:
        0 12px 40px rgba(0, 0, 0, 0.7),
        0 0 0 1px rgba(255, 255, 255, 0.04) !important;
    padding: 6px !important;
    min-width: 200px !important;
    margin-left: 262px !important;
    margin-top: -50px !important;
}
div[data-baseweb="popover"] {
    z-index: 99999 !important;
    transition: none !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button {
    background: transparent !important;
    border: 1px solid transparent !important;
    color: #d8d8e0 !important;
    font-size: 0.9rem !important;
    font-weight: 500 !important;
    padding: 0.55rem 0.6rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    border-radius: 8px !important;
    min-height: 38px !important;
    width: 100% !important;
    margin: 0 !important;
    box-shadow: none !important;
    outline: none !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:focus,
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:focus-visible {
    outline: none !important;
    box-shadow: none !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button p,
[data-testid="stPopoverBody"] [data-testid="stButton"] > button span {
    color: inherit !important;
    font-size: 0.9rem !important;
    font-weight: inherit !important;
    text-align: left !important;
    margin: 0 !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:hover {
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
    color: #FFFFFF !important;
    box-shadow:
        0 0 0 2px rgba(77, 107, 254, 0.35),
        0 0 16px rgba(77, 107, 254, 0.45) !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:hover p,
[data-testid="stPopoverBody"] [data-testid="stButton"] > button:hover span {
    color: #FFFFFF !important;
}

/* ============================================================
   PINNED + EXPORT — all blue glow hover
   ============================================================ */
[data-testid="stSidebar"] [class*="st-key-pinned_"] button,
[data-testid="stSidebar"] [class*="st-key-export_md"] button,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button,
    padding-left: 0.85rem !important;
    justify-content: flex-start !important;
    text-align: left !important;
    min-height: 36px !important;
    border-radius: 8px !important;
    font-size: 0.86rem !important;
    background: rgba(28, 28, 30, 0.75) !important;
    border: 1px solid rgba(255, 255, 255, 0.06) !important;
    color: #c0c0c8 !important;
    transition: all 0.18s ease !important;
}
/* The items under PINNED sit in the middle of their button - both
   ways.  Before that the text hung a little low and to the left,
   which made the list look crooked. */
[data-testid="stSidebar"] [class*="st-key-pinned_"] button {
    justify-content: center !important;
    align-items: center !important;
    text-align: center !important;
    padding-left: 0.4rem !important;
    padding-right: 0.4rem !important;
}
/* Streamlit puts the label in a block that fills the whole button,
   so the button alone cannot centre it.  The blocks in between are
   flex containers - and a flex item is always blockified, so the
   label cannot simply be given another display.  The flex boxes
   themselves have to do the centring. */
[data-testid="stSidebar"] [class*="st-key-pinned_"] button > div,
[data-testid="stSidebar"] [class*="st-key-pinned_"] button span {
    justify-content: center !important;
    align-items: center !important;
    text-align: center !important;
}
[data-testid="stSidebar"] [class*="st-key-export_md"] button,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button {
    justify-content: center !important;
    text-align: center !important;
    padding-left: 0.75rem !important;
}
[data-testid="stSidebar"] [class*="st-key-pinned_"] button:hover,
[data-testid="stSidebar"] [class*="st-key-export_md"] button:hover,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button:hover,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button:hover,
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
    color: #FFFFFF !important;
    box-shadow:
        0 0 0 2px rgba(77, 107, 254, 0.35),
        0 0 16px rgba(77, 107, 254, 0.45) !important;
    transform: translateX(2px) !important;
}
[data-testid="stSidebar"] [class*="st-key-export_md"] button:hover,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button:hover,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button:hover {
    transform: none !important;
}
[data-testid="stSidebar"] [class*="st-key-pinned_"] button p,
[data-testid="stSidebar"] [class*="st-key-pinned_"] button span,
[data-testid="stSidebar"] [class*="st-key-export_md"] button p,
[data-testid="stSidebar"] [class*="st-key-export_md"] button span,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button p,
[data-testid="stSidebar"] [class*="st-key-export_pdf_btn"] button span,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button p,
[data-testid="stSidebar"] [class*="st-key-export_pdf_dl"] button span,
    color: inherit !important;
    font-size: 0.86rem !important;
    text-align: inherit !important;
}

/* Pinned: the text itself sits in the middle too.  This comes after
   the rule above that hands the alignment down from the button. */
[data-testid="stSidebar"] [class*="st-key-pinned_"] button p,
[data-testid="stSidebar"] [class*="st-key-pinned_"] button span {
    text-align: center !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}

/* Pinned active state — blue tint */
[data-testid="stSidebar"] [class*="st-key-pinned_"] button[kind="primary"] {
    background: linear-gradient(
        90deg,
        rgba(77, 107, 254, 0.35) 0%,
        rgba(77, 107, 254, 0.12) 100%
    ) !important;
    border: 1px solid rgba(77, 107, 254, 0.55) !important;
    box-shadow:
        0 0 0 1px rgba(77, 107, 254, 0.30),
        0 0 14px rgba(77, 107, 254, 0.30) !important;
}


/* ============================================================
   NEW CHAT
   ============================================================ */
[class*="st-key-new_chat"] button {
    background: rgba(28, 28, 30, 0.9) !important;
    border: 1px solid rgba(77, 107, 254, 0.20) !important;
    color: #FFFFFF !important;
    font-weight: 500 !important;
    min-height: 40px !important;
    padding: 0.55rem 0.9rem !important;
    justify-content: center !important;
    text-align: center !important;
}
[class*="st-key-new_chat"] button:hover {
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
    color: #FFFFFF !important;
    box-shadow:
        0 0 0 2px rgba(77, 107, 254, 0.35),
        0 0 16px rgba(77, 107, 254, 0.45) !important;
}
[class*="st-key-new_chat"] button p {
    text-align: center !important;
    color: #FFFFFF !important;
}

/* ============================================================
   CHAT TITLE BUTTONS
   ============================================================ */
[class*="st-key-cv_"] button {
    font-size: 0.84rem !important;
    padding: 0.4rem 0.7rem !important;
    min-height: 32px !important;
    color: #c0c0c8 !important;
}
[class*="st-key-cv_"] button p { font-size: 0.84rem !important; }
[class*="st-key-cv_"] button:hover {
    background: #4D6BFE !important;
    border-color: #4D6BFE !important;
    color: #FFFFFF !important;
    box-shadow:
        0 0 0 2px rgba(77, 107, 254, 0.35),
        0 0 16px rgba(77, 107, 254, 0.45) !important;
}
[class*="st-key-cv_"] button:hover p { color: #FFFFFF !important; }

/* ============================================================
   HIDDEN CONTAINERS
   ============================================================ */
.st-key-mia_chat_toggles_hidden,
[class*="st-key-mia_chat_toggles_hidden"],
[class*="stContainer-mia_chat_toggles_hidden"],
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

/* ============================================================
   CHAT MESSAGES
   ============================================================ */
[data-testid="stChatMessage"] {
    background: transparent !important;
    border: none !important;
    padding: 0.5rem 0 !important;
}
/* The message of the user is a bubble on the right; the answer of Mia
   is plain text on the left - the same alignment as the chat of Kimi.
   (Streamlit marks the two with an aria-label on the content.) */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
    justify-content: flex-end !important;
    padding: 0.35rem 0 0.1rem 0 !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])
    [data-testid="stChatMessageContent"] {
    background: transparent !important;
    border-radius: 16px !important;
    padding: 0.6rem 0.9rem !important;
    max-width: 78% !important;
    width: fit-content !important;
    /* The content must not grow - otherwise it fills the whole row
       and the badge of the user stays at the left edge. */
    flex: 0 1 auto !important;
    /* Streamlit centres the content with automatic margins - the
       bubble has to sit on the right instead. */
    margin-left: 0 !important;
    margin-right: 0 !important;
}
/* The bubble hugs the text. */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])
    [data-testid="stChatMessageContent"] > div {
    width: fit-content !important;
    max-width: 100% !important;
    align-items: flex-start !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) {
    background: transparent !important;
    background-image: none !important;
    border: none !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    border-radius: 0 !important;
    max-width: 100% !important;
    width: auto !important;
    justify-content: flex-start !important;
    margin: 0.15rem 0 0.05rem 0 !important;
    padding: 0.2rem 0 !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"])
    [data-testid="stChatMessageContent"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    border-radius: 0 !important;
    max-width: 100% !important;
    width: auto !important;
    padding: 0 !important;
    margin-left: 0 !important;
    margin-right: auto !important;
    flex: 1 1 auto !important;
}
/* The answer has no avatar - the text starts at the left edge. */
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"])
    > div:first-child {
    display: none !important;
}
/* The badge of the user is small. */
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])
    > div:first-child {
    width: 1.6rem !important;
    height: 1.6rem !important;
    min-width: 1.6rem !important;
    font-size: 0.78rem !important;
    background: rgba(255, 255, 255, 0.09) !important;
    border-radius: 50% !important;
    align-self: flex-start !important;
    margin-top: 0.35rem !important;
    margin-right: 0.45rem !important;
}

/* The row of the small icons under a message. */
[class*="st-key-mia_actions_"] {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 0.05rem !important;
    margin: -0.25rem 0 0.55rem 0 !important;
}
/* The icons of the user sit under the bubble, on the right. */
[class*="st-key-mia_actions_user"] {
    justify-content: flex-end !important;
}
[class*="st-key-mia_actions_"] > [data-testid="stElementContainer"] {
    width: auto !important;
    min-width: 0 !important;
    flex: 0 0 auto !important;
}
[class*="st-key-mia_actions_"] [data-testid="stButton"] {
    width: auto !important;
}

/* The icons themselves: small, without a box. */
button.mia-mini-btn,
[class*="st-key-mia_actions_"] [data-testid="stButton"] button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    min-width: 1.6rem !important;
    width: 1.6rem !important;
    height: 1.6rem !important;
    /* Streamlit gives its buttons a minimum height of 2.5rem - it has
       to go, otherwise the icons of the row do not line up. */
    min-height: 1.6rem !important;
    padding: 0 !important;
    border-radius: 50% !important;
    color: #8b8b96 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    transition: color .15s ease, background .15s ease;
}
button.mia-mini-btn {
    font-family: 'Mia Symbols' !important;
    font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 20;
    font-size: 1.05rem !important;
    line-height: 1 !important;
    cursor: pointer;
}
[class*="st-key-mia_actions_"] [data-testid="stButton"] button
    [data-testid="stIconMaterial"] {
    font-size: 1.05rem !important;
}
[class*="st-key-mia_actions_"] [data-testid="stButton"] button:hover,
button.mia-mini-btn:hover {
    background: rgba(255, 255, 255, 0.08) !important;
    color: #EDEDF2 !important;
}
[class*="st-key-mia_actions_"] [data-testid="stButton"] button[kind="primary"],
[class*="st-key-mia_actions_"] [data-testid="stButton"] button
    [data-testid="stBaseButton-primary"] {
    color: #6EA8FE !important;
}
[data-testid="stChatMessage"] p {
    color: #ECECEC !important;
    font-size: 0.94rem;
    line-height: 1.65;
}
/* Which model answered, and how long it took. */
.mia-answer-meta {
    color: #8b8b96;
    font-size: 0.72rem;
    margin-top: 0.15rem;
    letter-spacing: 0.02em;
}
/* The sources of an answer. */
.mia-sources {
    list-style: none;
    margin: 0.1rem 0 0.15rem 0;
    padding: 0;
    font-size: 0.76rem;
    color: #9a9aa6;
}
.mia-sources li {
    margin: 0.05rem 0;
}
.mia-src-n {
    color: #6EA8FE;
    margin-right: 0.25rem;
    font-variant-numeric: tabular-nums;
}
[data-testid="stChatMessage"] code {
    background: #2a2a2a;
    color: #93B4FF;
    padding: 0.15rem 0.4rem;
    border-radius: 5px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85em;
}
[data-testid="stChatMessage"] pre {
    background: #111 !important;
    border: 1px solid #262626;
    border-radius: 10px;
    padding: 1rem;
}
[data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"] {
    background: #4D6BFE !important;
    color: white !important;
    border-radius: 50% !important;
}

/* ============================================================
   MAIN CONTENT
   ============================================================ */
.block-container {
    padding-top: 1.5rem !important;
    max-width: 1080px !important;
    /* The chat bar sits at the bottom of the window - the messages
       must not slide under it. */
    padding-bottom: 8.5rem !important;
}
.hero {
    text-align: center;
    padding: 4rem 1rem 2rem;
    max-width: 640px;
    margin: 0 auto;
}
.hero-title {
    font-size: 2rem;
    font-weight: 500;
    color: #F5F5F5;
    margin-bottom: 0.5rem;
    letter-spacing: -0.02em;
}
.hero-sub { color: #666; font-size: 0.95rem; }

/* ============================================================
   GENERAL BUTTONS + INPUTS
   ============================================================ */
[data-testid="stButton"] > button {
    background: #1a1a1a;
    color: #ECECEC;
    border: 1px solid #2a2a2a;
    border-radius: 10px;
    padding: 0.5rem 1rem;
    font-size: 0.9rem;
    transition: all 0.15s ease;
}
[data-testid="stButton"] > button:hover {
    background: #262626;
    border-color: #4D6BFE;
    color: #FFF;
    box-shadow: 0 0 16px rgba(77, 107, 254, 0.25);
}
[data-testid="stButton"] > button[kind="primary"] {
    background: #4D6BFE;
    border: 1px solid #4D6BFE;
    color: white;
}
.stTextInput input, .stTextArea textarea {
    background: #1a1a1a !important;
    border: 1px solid #2a2a2a !important;
    border-radius: 10px !important;
    color: #ECECEC !important;
}
.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: #4D6BFE !important;
}
.stAlert {
    background: #1a1a1a !important;
    border: 1px solid #2a2a2a !important;
    color: #ECECEC !important;
}
hr { border-color: #1f1f1f !important; }

/* ============================================================
   THINKING PANEL
   ============================================================ */
.think-panel {
    background: #12141a !important;
    border: 1px solid #263042;
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
    margin: 0.5rem 0;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #8ba0c9;
    max-height: 320px;
    overflow-y: auto;
}
.think-panel .lbl {
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #5d7299;
    font-weight: 600;
    margin-bottom: 0.4rem;
}

/* ============================================================
   STATUS DOTS + TYPING
   ============================================================ */
.status-dot {
    display: inline-block;
    width: 7px; height: 7px;
    border-radius: 50%;
    margin-right: 6px;
    vertical-align: middle;
}
.status-online {
    background: #4ADE80;
    box-shadow: 0 0 8px rgba(74, 222, 128, 0.6);
}
.status-offline {
    background: #F87171;
    box-shadow: 0 0 8px rgba(248, 113, 113, 0.6);
}
.status-warn { background: #FBBF24; }

.typing-indicator {
    display: inline-flex; gap: 4px; padding: 6px 0;
}
.typing-indicator span {
    width: 6px; height: 6px;
    border-radius: 50%;
    background: #6E8FFF;
    animation: bounce 1.4s infinite ease-in-out;
}
.typing-indicator span:nth-child(2) { animation-delay: 0.15s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.3s; }
@keyframes bounce {
    0%, 60%, 100% { transform: translateY(0); opacity: 0.35; }
    30% { transform: translateY(-5px); opacity: 1; }
}
</style>
"""


#: The icon font Streamlit draws its arrows with.  When the font is
#: missing the ligature name ("expand_more") is drawn as text and lands
#: on top of the label - the sidebar becomes unreadable.  Mia therefore
#: serves the font itself (see ``assets/`` and ``mia_app.py``) and every
#: icon is forced to use it.
ICON_FONT_CSS = """
<style>
@font-face {
    font-family: 'Mia Symbols';
    src: url('/_mia/assets/MaterialSymbolsRounded.woff2') format('woff2');
    font-weight: 100 700;
    font-style: normal;
    font-display: block;
}
[data-testid="stIconMaterial"] {
    font-family: 'Mia Symbols' !important;
    font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
}
/* Last resort: no icon font at all.  The ligature names are replaced
   with plain characters, so nothing covers a label any more. */
body.mia-icon-fallback [data-testid="stIconMaterial"].mia-icon-glyph {
    font-family: inherit !important;
    font-size: 15px !important;
    line-height: 1 !important;
    font-variation-settings: normal !important;
}
body.mia-icon-fallback [data-testid="stIconMaterial"].mia-icon-blank {
    font-size: 0 !important;
}
</style>
"""


#: Checks whether the icon font really works and repairs the icons when
#: it does not.  The Streamlit sanitiser drops every script whose body
#: contains a "<" followed by a letter, so no such comparison is used.
ICON_FONT_JS = """
<script>
(function () {
    var MAP = {
        'expand_more': '▾', 'expand_less': '▴',
        'keyboard_arrow_right': '›', 'keyboard_arrow_left': '‹',
        'keyboard_double_arrow_right': '»',
        'keyboard_double_arrow_left': '«',
        'close': '✕', 'check': '✓', 'done': '✓',
        'upload': '↑', 'download': '↓', 'add': '+',
        'search': '⌕', 'more_vert': '⋮',
        'arrow_upward': '↑', 'arrow_downward': '↓',
        'arrow_forward': '→', 'arrow_back': '←',
        'settings': '⚙', 'info': 'ℹ', 'warning': '⚠',
        'auto_awesome': '✨', 'send': '➤', 'delete': '✗',
        'edit': '✎', 'refresh': '↻', 'menu': '☰',
        'chevron_right': '›', 'chevron_left': '‹',
        'visibility': '◎', 'help': '?', 'lock': 'ὑ2',
        'person': '●', 'folder': '■', 'image': '▣',
        'volume_up': '♪', 'content_copy': '⎘', 'thumb_up': '👍',
        'thumb_down': '👎', 'share': '↗'
    };

    function icons() {
        return document.querySelectorAll('[data-testid="stIconMaterial"]');
    }

    function glyph(name) {
        return Object.prototype.hasOwnProperty.call(MAP, name) ? MAP[name] : '';
    }

    function convert() {
        var list = icons();
        for (var i = 0; list.length > i; i++) {
            var e = list[i];
            if (e.getAttribute('data-mia-icon')) { continue; }
            var name = (e.textContent || '').trim();
            if (!name) { continue; }
            var g = glyph(name);
            e.setAttribute('data-mia-icon', name);
            if (g) {
                e.classList.add('mia-icon-glyph');
                e.textContent = g;
            } else {
                e.classList.add('mia-icon-blank');
            }
        }
    }

    function restore() {
        var list = icons();
        for (var i = 0; list.length > i; i++) {
            var e = list[i];
            var name = e.getAttribute('data-mia-icon');
            if (!name) { continue; }
            e.classList.remove('mia-icon-glyph');
            e.classList.remove('mia-icon-blank');
            e.removeAttribute('data-mia-icon');
            e.textContent = name;
        }
    }

    function measure() {
        var s = document.createElement('span');
        s.setAttribute('style', 'position:absolute;left:-9999px;top:-9999px;' +
            'font-family:"Mia Symbols";font-size:24px;visibility:hidden;' +
            'white-space:nowrap;');
        s.textContent = 'expand_more';
        document.body.appendChild(s);
        var w = s.getBoundingClientRect().width;
        document.body.removeChild(s);
        return w > 48;
    }

    function state(missing) {
        var c = document.body.classList;
        if (missing) { c.add('mia-icon-fallback'); }
        else { c.remove('mia-icon-fallback'); }
    }

    function check() {
        var missing = measure();
        state(missing);
        if (missing) { convert(); } else { restore(); }
    }

    if (window.miaIconFontChecked) { return; }
    window.miaIconFontChecked = true;

    try {
        if (window.MutationObserver) {
            window.miaIconObserver = new MutationObserver(function () {
                if (document.body.classList.contains('mia-icon-fallback')) {
                    convert();
                }
            });
            window.miaIconObserver.observe(document.body,
                {childList: true, subtree: true});
        }
    } catch (e) {}

    try {
        if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
            document.fonts.ready.then(check).catch(function () { check(); });
        }
    } catch (e) {}
    setTimeout(check, 300);
    setTimeout(check, 2000);
})();
</script>
"""


#: Mia can be installed as an app (a PWA).  The manifest and the
#: service worker live in ``static/``.
PWA_JS = """
<script>
(function () {
    try {
        var link = document.createElement("link");
        link.rel = "manifest";
        link.href = "/_mia/static/manifest.json";
        document.head.appendChild(link);
        var meta = document.createElement("meta");
        meta.name = "theme-color";
        meta.content = "#4D6BFE";
        document.head.appendChild(meta);
        if ("serviceWorker" in navigator) {
            navigator.serviceWorker.register("/_mia/static/sw.js").catch(function () {});
        }
    } catch (e) {}
})();
</script>
"""


def inject(md, html=None):
    """Send the stylesheet and the icon-font guard to the page.

    ``html`` should be ``st.html``.  Only that way a ``<script>`` is
    actually executed - markup that goes through ``st.markdown`` is
    inserted as text and never runs.

    The glass comes last: it has to win over the plain dark theme.
    """
    md(BASE_CSS, unsafe_allow_html=True)
    md(ICON_FONT_CSS, unsafe_allow_html=True)
    try:
        from ui.glass import GLASS_CSS
        md(GLASS_CSS, unsafe_allow_html=True)
    except Exception:
        pass
    # The light theme comes last - it has to win over the dark one.
    try:
        from core import memory as memory_mod
        if memory_mod.load().get("light_theme"):
            from ui.light import LIGHT_CSS
            md(LIGHT_CSS, unsafe_allow_html=True)
    except Exception:
        pass
    if html is not None:
        try:
            html(ICON_FONT_JS, unsafe_allow_javascript=True)
            try:
                html(PWA_JS, unsafe_allow_javascript=True)
            except Exception:
                pass
            return
        except Exception:
            pass
    md(ICON_FONT_JS, unsafe_allow_html=True)
    md(PWA_JS, unsafe_allow_html=True)
