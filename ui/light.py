"""The light theme - the same glass, but on a light background.

Streamlit paints its own colours with hard values (it does not use CSS
variables for the theme), so the light theme is a set of overrides that
comes **after** the dark theme and the glass.  Everything that is
important is covered: the background, the text, the sidebar, the inputs,
the buttons, the cards and the chat.

The choice lives in the memory of Mia (``data/memory.json``), so it
survives a restart.
"""

LIGHT_CSS = r"""
<style>
/* ==========================================================
   The light theme
   ========================================================== */
:root {
    --mia-bg: #eef0f6;
    --mia-card: rgba(255, 255, 255, 0.78);
    --mia-text: #16161c;
    --mia-text-dim: #5c5c68;
    --mia-line: rgba(20, 20, 40, 0.12);
}

/* --- the surfaces --- */
.stApp,
section[data-testid="stMain"],
[data-testid="stAppViewContainer"],
[data-testid="stMain"] .block-container,
[data-testid="stBottomBlockContainer"],
[data-testid="stBottom"],
[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {
    background: var(--mia-bg) !important;
    color: var(--mia-text) !important;
}
body, .stApp, [data-testid="stAppViewContainer"] * {
    scrollbar-color: rgba(0, 0, 0, 0.25) transparent;
}

/* --- the sidebar --- */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] [data-testid="stSidebarContent"],
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
    background: rgba(255, 255, 255, 0.92) !important;
    color: var(--mia-text) !important;
    border-right: 1px solid var(--mia-line) !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
    background: rgba(255, 255, 255, 0.88) !important;
}

/* --- the text --- */
[data-testid="stMarkdown"] p,
[data-testid="stMarkdown"] li,
[data-testid="stMarkdown"] h1,
[data-testid="stMarkdown"] h2,
[data-testid="stMarkdown"] h3,
[data-testid="stMarkdown"] h4,
[data-testid="stMarkdown"] span,
[data-testid="stMarkdown"] strong,
[data-testid="stMarkdown"] em,
.stMarkdown,
[data-testid="stChatMessage"] p,
[data-testid="stChatMessage"] li,
[data-testid="stChatMessageContent"],
[data-testid="stWidgetLabel"] p,
[data-testid="stChatMessage"] code {
    color: var(--mia-text) !important;
}
[data-testid="stMarkdown"] code {
    background: rgba(20, 20, 40, 0.06) !important;
    color: #2f4fbf !important;
}
.mia-answer-meta, .mia-sources {
    color: var(--mia-text-dim) !important;
}

/* --- the inputs --- */
[data-testid="stChatInput"] textarea,
[data-testid="stTextInput"] input,
[data-testid="stTextInput"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stChatInput"] {
    background: #ffffff !important;
    color: var(--mia-text) !important;
    border-color: var(--mia-line) !important;
}
[data-testid="stChatInput"] textarea::placeholder,
[data-testid="stTextInput"] input::placeholder {
    color: #8b8b98 !important;
}

/* --- the buttons --- */
[data-testid="stButton"] button,
[data-testid="stBaseButton-secondary"],
[data-testid="stFormSubmitButton"] button {
    background: rgba(255, 255, 255, 0.85) !important;
    color: var(--mia-text) !important;
    border: 1px solid var(--mia-line) !important;
    box-shadow: 0 1px 2px rgba(20, 20, 40, 0.06) !important;
}
[data-testid="stButton"] button:hover,
[data-testid="stFormSubmitButton"] button:hover {
    background: #e9ecfb !important;
    border-color: rgba(77, 107, 254, 0.45) !important;
}
[data-testid="stButton"] button[kind="primary"],
[data-testid="stBaseButton-primary"] {
    background: #4D6BFE !important;
    color: #ffffff !important;
    border-color: #4D6BFE !important;
}
[data-testid="stButton"] button:disabled {
    color: #9a9aa6 !important;
}

/* --- the cards, the tabs, the popovers --- */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stExpander"],
[data-testid="stForm"],
[data-testid="stTabs"],
[data-testid="stDialog"],
[data-testid="stPopover"] > div,
[data-testid="stDropdown"],
div[data-testid="stSelectbox"] > div,
[data-testid="stMenu"] > div {
    background: var(--mia-card) !important;
    border-color: var(--mia-line) !important;
    color: var(--mia-text) !important;
    box-shadow: 0 1px 2px rgba(20, 20, 40, 0.05),
                0 12px 28px -22px rgba(20, 20, 40, 0.4) !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p,
[role="tab"] {
    color: var(--mia-text) !important;
}
[role="tab"][aria-selected="true"] {
    color: #2f4fbf !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"])
    [data-testid="stChatMessageContent"] {
    background: rgba(77, 107, 254, 0.10) !important;
    border: 1px solid rgba(77, 107, 254, 0.22) !important;
    color: var(--mia-text) !important;
}

/* --- the glass of the sidebar and the chat bar --- */
section[data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"],
section[data-testid="stSidebar"] [data-testid="stExpander"] {
    background: rgba(255, 255, 255, 0.72) !important;
}
#mia-pill {
    background: rgba(255, 255, 255, 0.88) !important;
    border: 1px solid var(--mia-line) !important;
    box-shadow: 0 10px 30px -14px rgba(20, 20, 40, 0.35) !important;
}
#mia-input {
    color: var(--mia-text) !important;
}
#mia-input::placeholder { color: #8b8b98 !important; }
#mia-think, #mia-search, #mia-speed, #mia-plus, #mia-skills, #mia-mic,
#mia-btn, #mia-submit {
    color: var(--mia-text-dim) !important;
}
#mia-menu, #mia-skills-menu, #mia-speed-menu, #mia-commands, #mia-toast {
    background: rgba(255, 255, 255, 0.96) !important;
    color: var(--mia-text) !important;
    border-color: var(--mia-line) !important;
}
#mia-menu .item:hover,
#mia-commands .item:hover {
    background: rgba(77, 107, 254, 0.12) !important;
}
[data-testid="stChatMessage"] .stMarkdown a,
[data-testid="stMarkdown"] a {
    color: #2f4fbf !important;
}

/* --- the select boxes and the brand --- */
[data-testid="stSelectbox"] > div,
[data-testid="stSelectbox"] div[role="combobox"],
[data-testid="stSelectbox"] div[data-baseweb="select"] > div,
[data-testid="stSelectbox"] div[data-baseweb="select"],
[data-testid="stMultiSelect"] > div,
[data-testid="stSelectbox"] svg {
    background: #ffffff !important;
    color: var(--mia-text) !important;
    border-color: var(--mia-line) !important;
}
section[data-testid="stSidebar"] [data-testid="stSelectbox"] * {
    background: transparent !important;
    color: var(--mia-text) !important;
}
.brand {
    color: var(--mia-text) !important;
}
.sec {
    color: #8a8a96 !important;
}
[data-testid="stSidebar"] [data-testid="stTextInput"] input {
    color: var(--mia-text) !important;
}

/* --- the dataframes and the small labels --- */
[data-testid="stDataFrame"] {
    background: #ffffff !important;
}
[data-testid="stCaptionContainer"] p,
[data-testid="stCaptionContainer"] span,
.stCaptionContainer {
    color: var(--mia-text-dim) !important;
}
[data-testid="stMetricValue"] {
    color: var(--mia-text) !important;
}
[data-testid="stToggle"] label,
[data-testid="stCheckbox"] label {
    color: var(--mia-text) !important;
}
hr, [data-testid="stDivider"] {
    border-color: var(--mia-line) !important;
}
</style>
"""
