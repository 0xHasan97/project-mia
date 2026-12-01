"""Streamlit app — orchestrator."""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from ui import (theme, pill, sidebar, chat, modes, grok_modes, settings,
                collapse, plugins as plugins_mod)
from ui.chat_settings import effective_response_style, effective_extra_prompt
from ui.skills_mode import render_skills_mode
from core import state as state_mod, config as config_mod
from core import memory as memory_mod
from core import grok
from core.agent import build_agent, ask, PERSONALITIES, RESPONSE_STYLES


@st.cache_resource(show_spinner=False)
def _agent(cfg_hash, prompt, model, search, active_skills=None, active_skill_settings=None):
    return build_agent(prompt, temperature=0.7,
                       model=model, enable_search=search,
                       active_skills=active_skills,
                       active_skill_settings=active_skill_settings)


def _personality():
    """The personality of Mia - the one the user chose."""
    try:
        from ui.chat_settings import effective_personality
        return effective_personality()
    except Exception:
        return st.session_state.get("personality", "Assistant")


def _prompt(name, fun_mode):
    base = PERSONALITIES.get(name, PERSONALITIES["Assistant"])
    prefix = memory_mod.build_memory_prefix()
    style = RESPONSE_STYLES.get(effective_response_style(), "")
    extra = effective_extra_prompt()
    parts = [base]
    if prefix:
        parts.append(prefix)
    if style:
        parts.append(style)
    if extra:
        parts.append(extra)
    parts.append(
        "When the user asks for a small program, a chart, a calculator or "
        "a little page, answer with one fenced code block that starts with "
        '```artifact and contains the whole HTML page (the style and the '
        "script inside it). Mia draws it in a box under the answer.")
    return grok.apply_fun_mode("\n\n".join(parts), fun_mode)


def main():
    st.set_page_config(page_title="Mia", page_icon="🤖", layout="wide",
                       initial_sidebar_state="expanded")

    # ---- The scheduler: Mia does her automations on her own ----
    # It starts once per process and never dies.
    try:
        from core import scheduler
        scheduler.start()
    except Exception:
        pass

    # ---- Base theme ----
    theme.inject(st.markdown, st.html)

    # ---- Sidebar collapse ----
    collapse.inject(st)

    # ---- Grok pill — only in chat-like modes ----
    # The skills dialog is a modal over the page; the pill's chat row is
    # fixed to the bottom of the viewport and peeked out underneath it,
    # which looked like a second chat box. The pill hides its row while
    # the modal is open, but stays "on" so Streamlit's own chat input
    # remains hidden.
    mode_for_pill = st.session_state.get("mode_radio", "✎  Chat")
    modal_open = bool(st.session_state.get("_open_skills_dialog", False))
    pill.inject(st, visible=(mode_for_pill == "✎  Chat"), modal_open=modal_open)

    # ---- Session state ----
    state_mod.init(st)
    plugins = plugins_mod.discover()

    # ---- Sidebar renders ----
    mode, personality, fun_mode = sidebar.render()

    # ---- No key yet: say so, but let the user look around ----
    # The pages used to be blocked and Mia jumped to the settings.
    # Then every click in the sidebar looked like it did nothing -
    # the 3D models, the insights and the avatar were unreachable
    # until a key was set.  Now every page stays open and the
    # missing key is only announced.
    if not config_mod.active_providers():
        st.info("👋 Welcome! Add an API key first - until then Mia "
                "cannot answer. Open ⚙️ Settings, or read "
                "`INSTALL.md` in the folder.")

    # ---- The agent ----
    # Building it imports langchain and langgraph, and that took more
    # than a second.  Only the pages that really talk to a model need
    # it - Insights, Look, Settings and the memory pages do not.
    search = st.session_state.get("toggle_search", True)
    prompt_text = _prompt(personality, fun_mode)
    cfg_hash = config_mod.config_hash()
    model = config_mod.load().get("active_model", "auto")

    # Skills bridge integration
    active_skills = st.session_state.get("active_skills", [])
    active_skill_settings = st.session_state.get("active_skill_settings", None)

    _agent_box = {"agent": None, "error": ""}

    def get_agent():
        """The agent - built the first time a page needs it."""
        if _agent_box["agent"] is None and not _agent_box["error"]:
            try:
                _agent_box["agent"] = _agent(cfg_hash, prompt_text, model,
                                            search, active_skills,
                                            active_skill_settings)
            except Exception as e:       # noqa: BLE001
                _agent_box["error"] = str(e)
        return _agent_box["agent"]

    def need_agent():
        """The agent, or a message that says why there is none."""
        agent = get_agent()
        if agent is None:
            st.error(f"Could not build agent: {_agent_box['error']}")
            st.info("Open ⚙️ Settings to add a provider.")
        return agent

    # ---- Dispatch to the current mode ----
    try:
        _dispatch(mode, need_agent, plugins)
    finally:
        # A marker of the page that is open.  It is invisible and it
        # comes last, so it shows up when the page is really finished
        # - that is what the speed test measures.
        slug = "".join(ch for ch in mode if ch.isalnum()).lower() or "page"
        st.markdown(f'<span id="mia-page-{slug}" style="display:none"></span>',
                    unsafe_allow_html=True)


def _dispatch(mode, need_agent, plugins):
    """Send the page on to the right place."""
    if mode == "✎  Chat":
        # The chat page draws even without a model: the hero, the avatar
        # and the input must be there on a fresh install, and the reason
        # why Mia cannot answer is told above them.
        chat.render(need_agent())
    elif mode == "🎧  Live Call":
        from ui.live_call_mode import render as render_live_call
        agent = need_agent()
        if agent is None:
            return
        render_live_call(agent)
    elif mode == "🔬  DeepSearch":
        agent = need_agent()
        if agent is None:
            return
        grok_modes.deep_search(agent)
    elif mode == "📷  Camera":
        grok_modes.camera()
    elif mode == "🎨  Imagine":
        modes.imagine()
    elif mode == "🖼️  Image Compare":
        grok_modes.image_compare()
    elif mode == "📄  Library":
        agent = need_agent()
        if agent is None:
            return
        modes.library(agent)
    elif mode == "🖥️  Screen":
        modes.screen()
    elif mode == "📁  Projects":
        agent = need_agent()
        if agent is None:
            return
        grok_modes.projects(agent)
    elif mode == "🕒  Automations":
        agent = need_agent()
        if agent is None:
            return
        grok_modes.automations(agent)
    elif mode == "🕵️  Reverse Engineer":
        from core.rea_integration.mia_integration import render_rea_tab
        agent = need_agent()
        if agent is None:
            return
        render_rea_tab(agent)
    elif mode == "📐  Canvas":
        modes.canvas()
    elif mode == "⚡  Prompts":
        modes.prompts()
    elif mode == "🧠  Memory":
        modes.memory()
    elif mode == "🧰  Skills":
        agent = need_agent()
        if agent is None:
            return
        render_skills_mode(agent)
    elif mode == "⚙️  Settings":
        settings.render()
    elif mode == "🔌  Integrations":
        from ui.integrations_mode import render as render_integrations
        agent = need_agent()
        if agent is None:
            return
        render_integrations(agent)
    elif mode == "🧩  Plugins":
        plugins_mod.render_manager()
    elif mode == "👤  Look":
        from ui.look_mode import render as render_look
        render_look()
    elif mode == "📊  Insights":
        from ui.insights_mode import render as render_insights
        render_insights()

    # ---- Skills dialog ----
    # Rendered outside the mode dispatch so it can be opened from the
    # chat (the \skills command) *and* from the Skills page.
    if st.session_state.get("_open_skills_dialog", False):
        chat.show_skills_dialog()
    elif mode in plugins:
        plugin = plugins[mode]
        agent = need_agent()
        if agent is None:
            return
        c = state_mod.conv(st)
        ctx = plugins_mod.PluginContext(
            st_module=st,
            agent=agent,
            ask_fn=lambda msg, **kw: ask(agent, msg, c["thread_id"]),
            history=c["messages"],
            add_message_fn=lambda r, t: state_mod.add_msg(st, r, t),
            personality=_personality(),
            thread_id=c["thread_id"],
        )
        try:
            plugin.render(ctx)
        except Exception as e:
            st.error(f"Plugin error: {e}")


if __name__ == "__main__":
    main()