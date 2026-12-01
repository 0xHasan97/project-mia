"""Chat mode."""

import time

import streamlit as st
from core import state as state_mod
from core.agent import ask, stream as stream_agent
from core.handlers import extract_text, describe_image, image_mime
from core.skills import get_skills_manager
from ui import avatar as avatar_mod
from ui import message as msg_mod


def _close_skills_dialog():
    """Clear the dialog flag when the user dismisses the modal.

    Streamlit calls this before the next script run, so the dialog is
    not re-opened.
    """
    st.session_state["_open_skills_dialog"] = False


def _haystack(skill) -> str:
    """Everything the filter box searches in (name, id, description…)."""
    parts = [skill.name or "", skill.skill_id or "",
             skill.description or "", skill.category.value if skill.category else ""]
    try:
        parts.extend(skill.capabilities or [])
    except Exception:
        pass
    return " ".join(str(p) for p in parts).lower()


def _matches(skills, query: str):
    """The skills that survive the filter."""
    if not query:
        return list(skills)
    return [s for s in skills if query in _haystack(s)]


@st.dialog("🧰 Select Skills to Activate", width="large",
           on_dismiss=_close_skills_dialog)
def _skills_dialog():
    """Modal dialog for skill selection."""
    mgr = get_skills_manager()
    skills = mgr.list_skills()

    st.caption("Toggle skills to enable them for this conversation. Active skills will modify agent behavior.")

    # ---- bulk actions -------------------------------------------------
    # These buttons have to come *before* the checkboxes: Streamlit
    # refuses a write to a widget key after that widget was created in
    # the same run. Writing here means the checkboxes below pick the new
    # values up straight away.
    def _key(skill_id):
        return f"skill_toggle_{skill_id}"

    c1, c2, c3 = st.columns([1, 1, 2.4])
    with c1:
        if st.button("✅ Select all", width="stretch",
                     key="skills_select_all",
                     help="Activate every skill"):
            for skill in skills:
                st.session_state[_key(skill.skill_id)] = True
            st.rerun()
    with c2:
        if st.button("🚫 Clear all", width="stretch",
                     key="skills_clear_all",
                     help="Deactivate every skill"):
            for skill in skills:
                st.session_state[_key(skill.skill_id)] = False
            st.rerun()
    with c3:
        query = st.text_input("Filter", placeholder="Search skills…",
                               key="skills_filter").strip().lower()

    selected_now = [s for s in skills
                     if st.session_state.get(_key(s.skill_id), False)]
    st.caption(f"{len(selected_now)} of {len(skills)} skills selected"
               + (f" — showing {len(_matches(skills, query))} after the "
                  f"filter" if query else ""))

    # Group by category
    from collections import defaultdict
    by_category = defaultdict(list)
    for skill in skills:
        if query and query not in _haystack(skill):
            continue
        by_category[skill.category].append(skill)

    if not by_category:
        st.info(f"No skill matches “{query}”.")
        return

    for category, cat_skills in sorted(by_category.items(), key=lambda x: x[0].value):
        st.markdown(f"#### {category.value.title()} ({len(cat_skills)})")
        for skill in cat_skills:
            col1, col2 = st.columns([5, 1])
            with col1:
                st.markdown(f"**{skill.icon} {skill.name}**  \n`{skill.skill_id}` — {skill.description}")
                if skill.capabilities:
                    st.caption(f"Capabilities: {', '.join(skill.capabilities[:5])}{'...' if len(skill.capabilities) > 5 else ''}")
            with col2:
                # Read the checkbox's own session-state key directly — no
                # separate dict, so the visual state always matches the
                # underlying value on the same rerun.
                st.checkbox(
                    "Active",
                    key=_key(skill.skill_id),
                    label_visibility="collapsed",
                )
        st.divider()

    # Compute active skills from the checkbox session-state keys.
    active_skills = [
        s.skill_id for s in skills
        if st.session_state.get(f"skill_toggle_{s.skill_id}", False)
    ]

    if active_skills:
        st.info(f"📌 {len(active_skills)} skill(s) active: {', '.join(active_skills)}")
        if st.button("✅ Apply Selected Skills", type="primary", width="stretch"):
            # Store active skills for agent use
            st.session_state["active_skills"] = active_skills
            # Apply skill settings to agent
            base_settings = None
            for skill_id in active_skills:
                base_settings = mgr.get_settings_for_skill(skill_id, base_settings)
            st.session_state["active_skill_settings"] = base_settings.to_dict() if base_settings else {}
            st.success(f"Applied {len(active_skills)} skill(s) to this conversation!")
            # Close the dialog: clearing the flag keeps the next run
            # from opening it again.
            st.session_state["_open_skills_dialog"] = False
            st.rerun()
    else:
        st.caption("No skills selected. Toggle skills above to activate them.")


def show_skills_dialog():
    """Open the skills dialog (public entry point for ui.app)."""
    _skills_dialog()


def _handle_skills_command(agent, skills_manager: object) -> bool:
    """Handle \\skills command - show skill selector modal.
    Returns True if command was handled."""
    # The flag stays set while the dialog is open, so the modal survives
    # a rerun of the rest of the page; the dismiss callback clears it.
    st.session_state["_open_skills_dialog"] = True
    return True


#: The commands the chat understands.  Both ``/skills`` and
#: ``\skills`` work - the backslash was the old way.
COMMANDS = {
    "/skills": "Choose the skills for this chat",
    "/help": "Show this help",
    "/clear": "Empty this chat",
    "/live": "Open the live call",
    "/library": "Open the library",
    "/prompts": "Open the prompt library",
    "/insights": "See how Mia is doing",
    "/look": "Change the 3D model",
    "/team": "Let several Mias work on the question at once",
    "/remember": "What Mia knows about your files and chats",
}


def _run_command(cmd: str) -> bool:
    """Run a slash command.  True when it was handled."""
    cmd = cmd.strip().lower()
    if cmd.startswith("\\"):
        cmd = "/" + cmd[1:]
    if cmd == "/skills":
        _handle_skills_command(None, None)
        return True
    if cmd == "/help":
        st.session_state["show_help"] = True
        return True
    if cmd == "/clear":
        c = state_mod.conv(st)
        if c.get("messages"):
            c["messages"] = []
            state_mod.save_all(st)
            # A message that is shown before the rerun would be gone
            # when the page comes back, so it waits in the session.
            st.session_state["_flash"] = ("success", "🧹 The chat is empty.")
        else:
            st.session_state["_flash"] = ("info", "The chat was already empty.")
        return True
    modes = {
        "/live": "🎧  Live Call",
        "/library": "📄  Library",
        "/prompts": "⚡  Prompts",
        "/insights": "📊  Insights",
        "/look": "👤  Look",
    }
    if cmd in modes:
        st.session_state["mode_radio"] = modes[cmd]
        return True
    return False


def stream_reply(agent, user_text, extra_context="",
                 think=False, skip_add_user=False):
    # The avatar shows what Mia is doing while the answer streams in.
    from core import avatar_state

    if agent is None:
        # No model yet.  The page still works - Mia just cannot answer.
        st.error("Mia has no model yet. Open ⚙️ Settings and add a "
                 "provider key, then try again.")
        return

    if not skip_add_user:
        state_mod.add_msg(st, "user", user_text)
    full = f"{extra_context}\n\n{user_text}" if extra_context else user_text

    # What Mia knows about the question: the pieces of the files and
    # of the old chats that fit.  They go into the prompt, and the
    # answer can point at them.
    sources = []
    try:
        from core import knowledge as knowledge_mod
        ctx, sources = knowledge_mod.build_context(user_text, k=4)
        if ctx:
            full = f"{full}\n\n{ctx}"
    except Exception:
        sources = []

    tid = state_mod.conv(st)["thread_id"]
    started = time.perf_counter()

    if think:
        with st.chat_message("think", avatar="🧠"):
            ph = st.empty()
            reasoning = ""
            ph.markdown('<div class="think-panel"><div class="lbl">Reasoning</div>'
                        'Thinking…</div>', unsafe_allow_html=True)
            try:
                for chunk in stream_agent(
                    agent,
                    f"Think step by step. Show your reasoning. Do NOT answer yet."
                    f"\n\nQuestion: {full}", tid, True):
                    reasoning += chunk
                    ph.markdown(f'<div class="think-panel">'
                                f'<div class="lbl">Reasoning</div>'
                                f'{msg_mod.escape(reasoning)}</div>',
                                unsafe_allow_html=True)
            except Exception as e:
                reasoning = f"[reasoning failed: {e}]"
        state_mod.add_msg(st, "think", reasoning)

    with st.chat_message("assistant", avatar="🤖"):
        ph = st.empty()
        answer_meta = {}
        ph.markdown('<div class="typing-indicator">'
                    '<span></span><span></span><span></span></div>',
                    unsafe_allow_html=True)
        collected, first = "", True
        avatar_state.set_state("thinking")
        error = ""
        try:
            for chunk in stream_agent(agent, full, tid, False):
                if first:
                    ph.empty(); first = False
                collected += chunk
                ph.markdown(collected + "▌")
            if first:
                collected = ask(agent, full, tid)
            ph.markdown(collected)
        except Exception as e:
            ph.error(f"Error: {e}")
            collected = f"[error: {e}]"
            error = str(e)[:200]
        # How long the answer took is written to the insights log (see
        # core.insights) - that is what the Insights page shows.
        took = time.perf_counter() - started
        used = _last_model()
        _record_insight(took, collected, error, used)
        # Under the answer Mia shows which model answered and how long
        # it took - the router picks the model, so it should be visible.
        # The note is stored with the message: the page reruns after
        # the answer, and then the message is drawn again from the
        # chat - what is written here would be gone.
        answer_meta = {"model": used, "seconds": round(took, 2),
                       "sources": sources}

        # Mia remembers this exchange - the next time she is asked
        # about it, she finds it.
        try:
            from core import knowledge as knowledge_mod
            conv = state_mod.conv(st)
            knowledge_mod.index_chat(
                f"{conv.get('thread_id', 'chat')}:{len(conv.get('messages', []))}",
                conv.get("title", ""),
                [{"role": "user", "text": user_text},
                 {"role": "assistant", "text": collected}])
        except Exception:
            pass
        # Mia is "speaking" while the answer is on screen; the browser
        # falls back to idle on its own after a few seconds.
        avatar_state.set_state("speaking")
    state_mod.add_msg(st, "assistant", collected, meta=answer_meta)


def _last_model() -> str:
    """The model that answered the last message (empty when pinned)."""
    try:
        from core import brain
        name = (brain.LAST_MODEL or {}).get("name") or ""
        if name:
            provider = (brain.LAST_MODEL or {}).get("provider") or ""
            return f"{provider}::{name}" if provider else name
    except Exception:
        pass
    try:
        from core import config
        model = config.load().get("active_model", "auto") or "auto"
        return "" if model == "auto" else model
    except Exception:
        return ""


def _record_insight(seconds, answer, error="", model=""):
    """Write one line into the insights log."""
    try:
        from core import config, insights
        if not model:
            model = config.load().get("active_model", "auto") or "auto"
        insights.record(kind="reply", seconds=seconds, model=model,
                        chars=len(answer or ""), error=error)
    except Exception:
        pass


def render(agent):
    # Mia's 3D avatar, bottom right corner of the page.
    avatar_mod.render(model_url=avatar_mod.current_model_url(),
                      model_kind=avatar_mod.current_model_kind())

    # The avatar state lives on the server (the browser polls it), so it
    # is global to the process.  A fresh "thinking"/"speaking" state
    # belongs to the reply that is on screen - only an old one is
    # stale and gets reset.
    import time

    from core import avatar_state as avatar_state_mod
    current = avatar_state_mod.get_state()
    if current["state"] in ("thinking", "speaking") and \
            time.time() - current["updated"] < 30:
        pass                      # a reply is still on screen
    else:
        avatar_state_mod.set_state("idle")

    think = st.session_state.get("toggle_think", False)
    c = state_mod.conv(st)
    if c["messages"]:
        msg_mod.render_all(agent)
    else:
        _hero()

    # A message from a command of the last run.
    flash = st.session_state.pop("_flash", None)
    if flash:
        kind, text = flash
        getattr(st, kind)(text)

    # How much of the context this chat already uses.  A long chat
    # costs money and time on every message, so it is worth seeing.
    _context_meter(c)

    # Expose active skills to pill's client-side JS
    active_skills = st.session_state.get("active_skills", [])
    if active_skills:
        st.html(f'<div id="mia-active-skills" data-skills="{",".join(active_skills)}" style="display:none;"></div>')

    # Show skills dialog while it is open. The flag is cleared by the
    # dismiss callback (the X button / Escape) or by applying the
    # selection. It is rendered by ui.app (outside the mode dispatch)
    # so that it also works from the Skills page.

    # Show slash-command help
    if st.session_state.pop("show_help", False):
        with st.container(border=True):
            st.markdown("### Available Commands")
            for name, desc in COMMANDS.items():
                st.markdown(f"`{name}` — {desc}")
            st.caption("Type `/` in the chat box to see the list.")

    # Hidden attachment area. The pill's "+" button drives this.
    # Wrapped in a keyed container so CSS hides it visually while
    # keeping the file input alive in the DOM.
    with st.container(key="mia_attach_hidden"):
        with st.expander("📎 Attachments", expanded=False):
            ups = st.file_uploader(
                "Attach files or images",
                type=["pdf", "docx", "txt", "md", "csv", "json",
                      "png", "jpg", "jpeg", "webp", "mp3", "wav"],
                accept_multiple_files=True,
                label_visibility="collapsed",
                key="chat_attachments")
            extra = ""
            if ups:
                # A file is indexed once - not on every rerun.  The
                # embedding of a file costs money and time, and the
                # page reruns on every letter the user types.
                done_files = st.session_state.get("_chat_files_done", {})
                if not isinstance(done_files, dict):
                    done_files = {}
                for f in ups:
                    data = f.read()
                    # The name and the size are not enough - two files
                    # can have both the same.  A little bit of the
                    # content tells them apart.
                    import hashlib
                    mark = (f"{f.name}:{len(data)}:"
                            f"{hashlib.sha1(data[:4096]).hexdigest()[:8]}")
                    if f.name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                        if mark in done_files:
                            extra += done_files[mark]
                            continue
                        try:
                            piece = (f"\n[IMAGE: {f.name}]\n"
                                     + describe_image(
                                         data, "Describe this image.",
                                         mime_type=image_mime(f.name))
                                     + "\n")
                        except Exception as e:
                            piece = (f"\n[IMAGE: {f.name}] "
                                     f"(vision failed: {e})\n")
                        done_files[mark] = piece
                        extra += piece
                    else:
                        # The whole file goes into the knowledge of
                        # Mia - from now on she can be asked about it.
                        if mark in done_files:
                            extra += done_files[mark]
                            continue
                        try:
                            from core import knowledge as knowledge_mod
                            n = knowledge_mod.index_file(f.name, data)
                            if n:
                                piece = (f"\n[FILE: {f.name}]\n"
                                         f"(indexed - {n} pieces, Mia can "
                                         f"answer questions about it)\n")
                            else:
                                txt = extract_text(f.name, data)
                                piece = f"\n[FILE: {f.name}]\n{txt[:6000]}\n"
                        except Exception as e:
                            try:
                                txt = extract_text(f.name, data)
                                piece = f"\n[FILE: {f.name}]\n{txt[:6000]}\n"
                            except Exception:
                                piece = f"\n[FILE: {f.name}] (error: {e})\n"
                        done_files[mark] = piece
                        extra += piece
                st.session_state["_chat_files_done"] = done_files
            st.session_state["_chat_extra"] = extra

    # Handle pending prompt from prompt library
    pending_prompt = st.session_state.get("_pending_prompt", "")
    if pending_prompt:
        st.info("💡 **Selected Prompt from Library:**")
        edited_prompt = st.text_area("Edit prompt before sending:", value=pending_prompt, key="pending_prompt_box", height=80)
        col1, col2 = st.columns([1, 5])
        with col1:
            if st.button("🚀 Send Now", type="primary", width="stretch"):
                st.session_state.pop("_pending_prompt", None)
                extra = st.session_state.pop("_chat_extra", "")
                stream_reply(agent, edited_prompt, extra_context=extra, think=think)
                st.rerun()
        with col2:
            if st.button("✕ Dismiss", width="stretch"):
                st.session_state.pop("_pending_prompt", None)
                st.rerun()
        st.divider()

    # Check for slash commands in chat input
    if prompt := st.chat_input("Message Mia... (type / for commands)"):
        extra = st.session_state.pop("_chat_extra", "")
        
        # Handle slash commands.  Both "/" and "\" open them.
        stripped = prompt.strip()
        if stripped.startswith("/") or stripped.startswith("\\"):
            cmd = stripped.split()[0].lower()
            rest = stripped[len(stripped.split()[0]):].strip()
            if cmd in ("/team", "/research"):
                _team_answer(agent, rest)
                st.rerun()
                return
            if cmd == "/remember":
                _remember_answer(rest)
                st.rerun()
                return
            if _run_command(cmd):
                st.rerun()
                return
            st.warning(f"Unknown command `{cmd}`. Try /help.")
            st.rerun()
            return
        
        # Apply active skill settings if any
        active_skills = st.session_state.get("active_skills", [])
        if active_skills:
            skill_settings = st.session_state.get("active_skill_settings", {})
            if skill_settings:
                extra = f"[ACTIVE SKILLS: {', '.join(active_skills)}]\n{extra}"
        
        stream_reply(agent, prompt, extra_context=extra, think=think)
        st.rerun()


def _team_answer(agent, question: str):
    """Let several Mias answer the question at the same time."""
    question = (question or "").strip()
    if not question:
        st.warning("What should the team work on? Try: /team compare X and Y")
        return
    from core import team as team_mod
    from core import avatar_state

    state_mod.add_msg(st, "user", f"/team {question}")
    avatar_state.set_state("thinking")
    with st.chat_message("assistant", avatar="🤖"):
        ph = st.empty()
        ph.markdown('<div class="typing-indicator">'
                    '<span></span><span></span><span></span></div>',
                    unsafe_allow_html=True)
        try:
            with st.spinner("The team is working…"):
                res = team_mod.research(question, parts=3)
            ph.empty()
            for part, ans in zip(res["parts"], res["answers"]):
                st.markdown(f"**{part}**")
                st.markdown(ans)
            st.caption(f"{len(res['parts'])} workers, "
                       f"{res['seconds']} s")
            answer = "\n\n".join(res["answers"])
        except Exception as e:  # noqa: BLE001
            ph.error(f"Error: {e}")
            answer = ""
    state_mod.add_msg(st, "assistant", answer,
                      meta={"model": "team", "seconds": 0.0, "sources": []})
    avatar_state.set_state("speaking")


def _remember_answer(question: str):
    """What Mia knows - the files and the chats."""
    from core import knowledge as knowledge_mod
    question = (question or "").strip()
    hits = knowledge_mod.search(question, k=8) if question else []
    stat = knowledge_mod.stats()
    lines = [f"**Mia knows:** {stat['chunks']} pieces from "
             f"{stat['files']} file(s) and {stat['chats']} chat(s).", ""]
    if hits:
        for h in hits:
            lines.append(f"- **[{h['kind']}]** {h['title']} — "
                         f"{h['text'][:120]}…")
    else:
        lines.append("Nothing about that yet. Attach a file or ask Mia "
                     "something - she remembers it.")
    text = "\n".join(lines)
    with st.chat_message("assistant", avatar="🤖"):
        st.markdown(text)
    state_mod.add_msg(st, "assistant", text,
                      meta={"model": "knowledge", "seconds": 0.0,
                            "sources": []})


def _hero():
    st.markdown(
        '<div class="hero"><div class="hero-title">How can I help you today?</div>'
        '<div class="hero-sub">Ask anything — use 🧠 Think or 🌐 Search from the pill.</div>'
        '</div>', unsafe_allow_html=True)


def _context_meter(conv):
    """A small line that shows how big the current chat is."""
    try:
        messages = conv.get("messages", [])
        if not messages:
            return
        chars = sum(len(m.get("text", "")) for m in messages)
        tokens = chars // 4
        user_msgs = sum(1 for m in messages if m.get("role") == "user")
        st.caption(f"🧮 This chat: {user_msgs} message(s) · "
                   f"~{tokens:,} tokens · {chars:,} characters")
    except Exception:
        pass