"""Grok modes: DeepSearch, Camera, Projects, Automations, Image Compare."""

import os
import streamlit as st
from datetime import datetime

from core import grok
from core import projects as proj_mod
from core import automations as auto_mod
from core import state as state_mod
from core.handlers import describe_image, image_mime


def deep_search(agent):
    st.markdown("### 🔬 DeepSearch")
    st.caption("Multi-hop research: decompose → search → synthesize.")
    q = st.text_input("What should Mia research?",
                      placeholder="State of fusion energy in 2026",
                      key="ds_question")
    if st.button("🔍 Research", type="primary") and q.strip():
        steps = st.container()
        tid = state_mod.conv(st)["thread_id"]

        def on_step(label, text):
            with steps:
                with st.expander(f"▸ {label}", expanded=(label == "Synthesize")):
                    st.markdown(text)

        with st.spinner("Running DeepSearch…"):
            try:
                report = grok.deep_search(agent, q, tid, on_step=on_step)
                st.success("Research complete")
                st.markdown("---")
                st.markdown(report)
                st.download_button(
                    "💾 Download report", data=report,
                    file_name=f"research_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
                    mime="text/markdown")
                state_mod.add_msg(st, "user", q)
                state_mod.add_msg(st, "assistant", report)
            except Exception as e:
                st.error(f"DeepSearch failed: {e}")


def camera():
    st.markdown("### 📷 Camera")
    img = st.camera_input("Take a photo")
    if not img: return
    st.image(img, caption="Captured", width=400)
    q = st.text_input("Ask about this photo:", "What do you see?", key="cam_q")
    if st.button("Analyze", type="primary") and q:
        with st.spinner("Analyzing…"):
            try: st.markdown(describe_image(img.read(), q, mime_type=image_mime(img.name)))
            except Exception as e: st.error(str(e))


def projects(agent):
    st.markdown("### 📁 Projects")
    st.caption("Group chats + shared reference files.")
    data = proj_mod.load()
    with st.expander("➕ New project"):
        with st.form("new_project", clear_on_submit=True):
            name = st.text_input("Project name")
            if st.form_submit_button("Create") and name.strip():
                proj_mod.create(name.strip()); st.rerun()
    if not data:
        st.info("No projects yet."); return
    current = st.selectbox("Project", list(data.keys()), key="proj_select")
    if current not in data:
        # the widget still remembers a project that was deleted
        current = list(data.keys())[0]
    st.divider()
    c1, c2 = st.columns([3, 1])
    with c1:
        st.subheader(f"📄 Files in '{current}'")
        files = data[current].get("files", [])
        if not files: st.caption("No files yet.")
        for f in files:
            with st.expander(f"📎 {f['name']}"):
                st.text(f["content"][:800])
                if st.button("Remove", key=f"rm_f_{current}_{f['name']}"):
                    proj_mod.remove_file(current, f["name"]); st.rerun()
        up = st.file_uploader("Add file",
            type=["pdf", "docx", "txt", "md", "csv", "json"],
            label_visibility="collapsed", key=f"proj_up_{current}")
        if up:
            from core.handlers import extract_text
            try:
                content = extract_text(up.name, up.read())
                proj_mod.add_file(current, up.name, content)
                st.success(f"Added {up.name}"); st.rerun()
            except Exception as e: st.error(str(e))
    with c2:
        st.subheader("Actions")
        # --- the memory of the project ---
        st.markdown("##### 🧠 Memory")
        st.caption("What every chat of this project knows.")
        for fact in proj_mod.facts(current):
            c_f, c_x = st.columns([4, 1])
            with c_f:
                st.write(fact)
            with c_x:
                if st.button("🗑️", key=f"rm_fact_{current}_{fact[:12]}"):
                    proj_mod.remove_fact(current, fact)
                    proj_mod.index_project(current)
                    st.rerun()
        with st.form(f"add_fact_{current}", clear_on_submit=True):
            new_fact = st.text_input("Add a fact",
                                     placeholder="The deadline is the 15th")
            if st.form_submit_button("Remember it"):
                if new_fact.strip():
                    proj_mod.add_fact(current, new_fact.strip())
                    proj_mod.index_project(current)
                    st.rerun()
        if st.button("🧠 Let Mia know it all", width="stretch",
                     key=f"tell_proj_{current}"):
            from ui.chat import stream_reply
            ctx = proj_mod.context_block(current)
            if ctx:
                stream_reply(agent, "What do you know about this project?",
                             extra_context=ctx)
                st.session_state["mode_radio"] = "✎  Chat"
                st.rerun()
        st.divider()
        if st.button("💬 New chat in project", width="stretch"):
            cid = state_mod.new_conv(st)
            proj_mod.add_chat(current, cid)
            st.session_state["mode_radio"] = "✎  Chat"
            st.rerun()
        if st.button("🗑️ Delete project", width="stretch"):
            proj_mod.delete(current); st.rerun()
    st.divider()
    st.subheader("Ask Mia in this project")
    q = st.text_input("Question", key=f"proj_q_{current}")
    if st.button("Send", type="primary", key=f"proj_send_{current}") and q.strip():
        ctx = proj_mod.context_block(current)
        from ui.chat import stream_reply
        stream_reply(agent, q, extra_context=ctx)


def automations(agent):
    st.markdown("### 🕒 Automations")
    st.caption("Tasks Mia can do for you - by hand, or on a schedule.")

    # The scheduler does the work in the background.
    from core import scheduler
    if scheduler.start():
        pass

    with st.expander("➕ New automation"):
        with st.form("new_auto", clear_on_submit=True):
            name = st.text_input("Name", placeholder="Translate to French")
            icon = st.text_input("Icon", value="⚙️", max_chars=4)
            tpl = st.text_area("Template (use {variable})")
            trigger = st.selectbox("Runs", ["manual", "every", "daily",
                                            "weekly"],
                                   index=0,
                                   help="manual = only with the button. "
                                        "every = every N minutes. "
                                        "daily = every day at a time. "
                                        "weekly = one day of the week.")
            schedule = st.text_input(
                "Schedule", placeholder="every 30 min  |  daily at 09:00  |  "
                                        "weekly on monday at 09:00",
                disabled=(trigger == "manual"))
            if st.form_submit_button("Save") and name.strip() and tpl.strip():
                auto_mod.add(name.strip(), tpl.strip(), (icon or "⚙️").strip(),
                             trigger=trigger, schedule=schedule.strip())
                st.rerun()
            if (trigger != "manual" and schedule.strip()
                    and not auto_mod.parse_schedule(schedule)):
                st.warning("Mia does not understand that schedule. Use "
                           "`every 30 min`, `daily at 09:00` or "
                           "`weekly on monday at 09:00`.")

    items = auto_mod.load()
    for item in items:
        uid = item.get('id', item['name'])
        trigger = (item.get("trigger") or "manual").lower()
        nxt = auto_mod.next_run(item)
        head = f"{item['icon']}  {item['name']}"
        if trigger != "manual" and item.get("enabled"):
            head += f"  ⏰ {nxt.strftime('%d.%m. %H:%M') if nxt else '—'}"
            if not nxt:
                head += "  ⚠️"
        with st.expander(head):
            st.code(item["template"], language=None)

            # --- the trigger ---
            c1, c2 = st.columns([2, 3])
            with c1:
                new_trigger = st.selectbox(
                    "Runs", ["manual", "every", "daily", "weekly"],
                    index=["manual", "every", "daily", "weekly"].index(trigger)
                    if trigger in ("manual", "every", "daily", "weekly") else 0,
                    key=f"tr_{uid}", label_visibility="collapsed")
            with c2:
                new_schedule = st.text_input(
                    "Schedule", value=item.get("schedule", ""),
                    key=f"sch_{uid}", label_visibility="collapsed",
                    disabled=(new_trigger == "manual"),
                    placeholder="every 30 min | daily at 09:00")
            c3, c4 = st.columns([2, 3])
            with c3:
                if st.button("💾 Save the trigger", key=f"sv_{uid}"):
                    auto_mod.set_trigger(uid, new_trigger,
                                         new_schedule.strip())
                    st.rerun()
            with c4:
                if trigger != "manual":
                    on = st.toggle("On", value=bool(item.get("enabled")),
                                   key=f"on_{uid}")
                    if on != bool(item.get("enabled")):
                        auto_mod.set_enabled(uid, on)
                        st.rerun()
            if item.get("last_run"):
                st.caption(f"last run: {item['last_run']}")

            # An automation with variables waits for the values - it
            # must not ask the model about an empty {url}.
            try:
                from core import scheduler as sched_mod
                waiting = sched_mod.missing_values(item)
            except Exception:
                waiting = []
            if waiting and trigger != "manual":
                st.caption("It waits for the values you fill in below "
                           "(" + ", ".join(waiting) + ").")

            # --- the variables ---
            values = {}
            for v in item["variables"]:
                values[v] = st.text_area(v.capitalize(),
                                         key=f"av_{uid}_{v}", height=100)
            c1, c2 = st.columns([1, 5])
            with c1:
                if st.button("▶️ Run", type="primary", key=f"run_{uid}"):
                    # The values are remembered - the scheduled run
                    # needs them as well.
                    auto_mod.set_values(uid, values)
                    prompt = auto_mod.render_template(item, values)
                    from ui.chat import stream_reply
                    stream_reply(agent, prompt)
                    st.session_state["mode_radio"] = "✎  Chat"
                    st.rerun()
            with c2:
                if st.button("🗑️ Delete", key=f"rm_auto_{uid}"):
                    auto_mod.remove_by_id(uid); st.rerun()

    # --- what Mia did on her own ---
    runs = auto_mod.load_runs(limit=20)
    if runs:
        st.markdown("#### 📥 What Mia did on her own")
        for r in runs:
            with st.expander(f"{r.get('icon', '⚙️')}  {r.get('name', '')}  "
                             f"—  {r.get('t', '')[:16].replace('T', ' ')}"):
                if r.get("error"):
                    st.warning(r["error"])
                st.markdown(r.get("answer") or "_(no answer)_")
        if st.button("🧹 Clear the list", key="clear_runs"):
            auto_mod.clear_runs()
            st.rerun()


def image_compare():
    st.markdown("### 🖼️ Image Compare")
    files = st.file_uploader("Upload images",
                             type=["png", "jpg", "jpeg", "webp"],
                             accept_multiple_files=True,
                             label_visibility="collapsed")
    if not files or len(files) < 2:
        st.info("Upload at least 2 images."); return
    cols = st.columns(min(len(files), 4))
    for i, f in enumerate(files[:4]):
        with cols[i]: st.image(f, caption=f.name)
    q = st.text_input("What should Mia compare?",
                      value="What are the key differences between these images?")
    if st.button("Compare", type="primary") and q:
        with st.spinner("Comparing…"):
            try:
                # Check both .env and providers.json for the key
                gem = os.getenv("GEMINI_API_KEY", "").strip()
                if not gem:
                    from core import config
                    cfg = config.load()
                    gem = cfg.get("providers", {}).get("gemini", {}).get("key", "").strip()
                if not gem:
                    st.error("Set GEMINI_API_KEY in .env or Settings"); return
                from google import genai
                client = genai.Client(api_key=gem)
                parts = [q]
                for f in files[:4]:
                    parts.append(genai.types.Part.from_bytes(
                        data=f.read(), mime_type=image_mime(f.name)))
                r = client.models.generate_content(
                    model="gemini-3.8-flash", contents=parts)
                st.markdown(r.text)
            except Exception as e: st.error(str(e))
