"""Sidebar — chats, categories, pinned, settings, export, wake."""

import streamlit as st

from core.state import new_conv
from core import config as config_mod
from core import memory as memory_mod
from core.rea_integration.manager import get_rea_manager
from ui.chat_management import render_chat_list
from ui.chat_settings import (effective_personality, effective_fun_mode)
from ui import avatar as avatar_mod
from ui import model_library
from ui.export_ui import render_export_buttons


def _router_configured() -> bool:
    """True when the optional local free-llm router is set up."""
    try:
        cfg = config_mod.load()
        fp = (cfg.get("providers") or {}).get("freellmapi") or {}
        return bool(fp.get("key"))
    except Exception:
        return False


CATEGORIES = {
    "talk": {
        "label": "Talk",
        "icon": "\U0001F4AC",
        "modes": [
            "\u270E  Chat",
            "\U0001F3A7  Live Call",
            "\U0001F52C  DeepSearch",
        ],
    },
    "create": {
        "label": "Create",
        "icon": "\u2728",
        "modes": [
            "\U0001F3A8  Imagine",
            "\U0001F5BC\uFE0F  Image Compare",
            "\U0001F4D0  Canvas",
            "\u26A1  Prompts",
            "\u2601\uFE0F  Puter",
        ],
    },
    "analyze": {
        "label": "Analyze",
        "icon": "\U0001F50D",
        "modes": [
            "\U0001F4C4  Library",
            "\U0001F5A5\uFE0F  Screen",
            "\U0001F4F7  Camera",
            "\U0001F575\uFE0F  Reverse Engineer",
            "\U0001F4CA  Insights",
        ],
    },
    "organize": {
        "label": "Organize",
        "icon": "\U0001F4C1",
        "modes": [
            "\U0001F4C1  Projects",
            "\U0001F552  Automations",
            "\U0001F464  Look",
        ],
    },
}

PINNED = [
    "\U0001F50C  Integrations",
    "\U0001F9E0  Memory",
    "\u2699\uFE0F  Settings",
    "\U0001F9E9  Plugins",
    "\U0001F9F0  Skills",
]


def _init():
    if "mode_radio" not in st.session_state:
        st.session_state.mode_radio = "\u270E  Chat"


def _active_category():
    active = st.session_state.mode_radio
    for key, cat in CATEGORIES.items():
        if active in cat["modes"]:
            return key
    return None


def _set_mode(mode: str):
    st.session_state.mode_radio = mode
    st.rerun()


def _render_look_picker():
    """A quick switch for the 3D model Mia wears."""
    models = avatar_mod.list_models()
    if not models:
        return
    options = ["Procedural"] + [m["label"] for m in models]
    current = avatar_mod.current_model()
    current_label = current["label"] if current else "Procedural"
    # the key follows the current model, so a model that was added or
    # removed cannot be reverted by a stale widget state
    chosen = st.selectbox(
        "👤 Mia's look", options,
        index=options.index(current_label) if current_label in options else 0,
        key="sidebar_look_" + (current["id"] if current else "none"))
    if chosen != current_label:
        entry = next((m for m in models if m["label"] == chosen), None)
        model_library.set_avatar_model(entry["id"] if entry else "")
        st.rerun()


def render():
    _init()

    mem = memory_mod.load()
    # Per-chat overrides win over the global defaults; see
    # ui.chat_settings.effective_*().
    personality = mem.get("default_personality", "Assistant")
    fun_mode = mem.get("fun_mode", "Normal")

    with st.container(key="mia_chat_toggles_hidden"):
        st.checkbox("Think mode", value=False, key="toggle_think")
        st.checkbox("Web search", value=True, key="toggle_search")

    with st.sidebar:
        st.markdown("<div class='brand'>\U0001F916 Mia</div>",
                    unsafe_allow_html=True)

        if st.button("\uFF0B  New chat", type="primary",
                     width="stretch", key="new_chat"):
            new_conv(st)
            st.rerun()

        _render_look_picker()

        render_chat_list()

        # Category popovers
        active_cat = _active_category()

        for key, cat in CATEGORIES.items():
            is_active = (key == active_cat)
            marker = "cat-pop-active" if is_active else "cat-pop-idle"

            with st.container(key=f"catpop_{key}"):
                st.markdown(
                    f'<span class="{marker}" style="display:none;"></span>',
                    unsafe_allow_html=True,
                )
                header = f"{cat['icon']}  {cat['label']}"

                with st.popover(header, width="stretch"):
                    for m in cat["modes"]:
                        m_active = st.session_state.mode_radio == m
                        dot = "\u25CF  " if m_active else "\u25CB  "
                        if st.button(
                            f"{dot}{m}",
                            key=f"pop_{key}_{m}",
                            width="stretch",
                        ):
                            _set_mode(m)

        st.markdown("<div class='sec'>Pinned</div>",
                    unsafe_allow_html=True)
        for m in PINNED:
            active = st.session_state.mode_radio == m
            btype = "primary" if active else "secondary"
            if st.button(m, key=f"pinned_{m}",
                         width="stretch", type=btype):
                _set_mode(m)

        render_export_buttons()

        # The wake-word controls pull in the speech libraries, and the
        # router check pulls in the whole LLM stack.  Both are only
        # imported when they are really used - they cost half a second
        # at every start of Mia.
        from ui.voice_wake import render_controls as render_wake_controls
        render_wake_controls()

        # The free-llm router is an optional local service.  Only say
        # something about it when the user actually configured it -
        # a red "Router offline" on every start looked like an error.
        if _router_configured():
            from core.brain import router_online
            if router_online():
                st.markdown(
                    "<div style='color:#4ADE80;font-size:0.78rem;"
                    "padding:0.5rem 0.8rem;'>"
                    "<span class='status-dot status-online'></span>"
                    "Router online</div>",
                    unsafe_allow_html=True)
            else:
                st.markdown(
                    "<div style='color:#8b8b93;font-size:0.78rem;"
                    "padding:0.5rem 0.8rem;'>"
                    "<span class='status-dot status-offline'></span>"
                    "Router not running</div>",
                    unsafe_allow_html=True)

        # REA status badge
        try:
            if get_rea_manager().is_available():
                st.markdown(
                    "<div style='color:#60A5FA;font-size:0.78rem;"
                    "padding:0.4rem 0.8rem 0rem;"
                    "border-top:1px solid #1a1a1a;margin-top:0.5rem;'>"
                    "<span class='status-dot status-online'></span>"
                    "REA ready</div>",
                    unsafe_allow_html=True)
        except Exception:
            pass

    return st.session_state.mode_radio, effective_personality(), effective_fun_mode()
