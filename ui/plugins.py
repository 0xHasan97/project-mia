"""Plugin loader + manager."""

import importlib.util, os, shutil
from pathlib import Path
import streamlit as st

BASE = Path(__file__).parent.parent
PD = BASE / "plugins"
DD = PD / "_disabled"


def _dirs():
    PD.mkdir(exist_ok=True); DD.mkdir(exist_ok=True)


def discover():
    _dirs(); found = {}
    for f in sorted(os.listdir(PD)):
        if f == "_disabled" or f.startswith("_") or not f.endswith(".py"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f[:-3], str(PD / f))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if not hasattr(mod, "render"): continue
            name = getattr(mod, "MODE_NAME", f[:-3])
            icon = getattr(mod, "MODE_ICON", "🧩")
            found[f"{icon}  {name}"] = mod
        except Exception as e:
            print(f"[plugin] {f} failed: {e}")
    return found


class PluginContext:
    def __init__(self, st_module, agent, ask_fn, history,
                 add_message_fn, personality, thread_id):
        self.st = st_module; self.agent = agent; self.ask = ask_fn
        self.history = history; self.add_message = add_message_fn
        self.personality = personality; self.thread_id = thread_id


_Q3 = '"' * 3
TEMPLATE = (_Q3 + "\n{name}\n\n{description}\n" + _Q3 + "\n\n"
            'MODE_NAME = "{name}"\nMODE_ICON = "{icon}"\n\n\n'
            'def render(ctx):\n    st = ctx.st\n\n'
            '    st.caption("{description}")\n\n'
            '    text = st.text_input("Input:")\n'
            '    if st.button("Run") and text:\n'
            '        with st.spinner("Working..."):\n'
            '            result = ctx.ask(text)\n'
            '        st.markdown(result)\n'
            '        ctx.add_message("user", text)\n'
            '        ctx.add_message("assistant", result)\n')


def render_manager():
    st.header("🧩 Plugins"); _dirs()
    with st.expander("➕ Create New Plugin"):
        with st.form("np", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            with c1: name = st.text_input("Name", placeholder="My Mode")
            with c2: icon = st.text_input("Icon", value="✨", max_chars=4)
            desc = st.text_input("Description")
            if st.form_submit_button("Create") and name.strip():
                safe = name.strip().replace(" ", "_") + ".py"
                (PD / safe).write_text(
                    TEMPLATE.format(name=name.strip(),
                                    icon=(icon or "✨").strip(),
                                    description=(desc or "Custom").strip()),
                    encoding="utf-8")
                st.rerun()
    for f in sorted(os.listdir(PD)):
        if f == "_disabled" or f.startswith("_") or not f.endswith(".py"):
            continue
        p = PD / f
        with st.expander(f"🧩 {f}"):
            content = p.read_text(encoding="utf-8")
            edited = st.text_area("Code", value=content, height=280,
                                  key=f"e_{f}", label_visibility="collapsed")
            b1, b2, b3 = st.columns(3)
            with b1:
                if st.button("💾 Save", key=f"sv_{f}"):
                    if edited != content:
                        p.write_text(edited, encoding="utf-8"); st.rerun()
            with b2:
                if st.button("⏸️ Disable", key=f"dis_{f}"):
                    shutil.move(str(p), str(DD / f)); st.rerun()
            with b3:
                if st.button("🗑️ Delete", key=f"dl_{f}"):
                    p.unlink(); st.rerun()
    for f in sorted(os.listdir(DD)):
        if f.startswith("_") or not f.endswith(".py"): continue
        p = DD / f
        c1, c2, c3 = st.columns([5, 1, 1])
        with c1: st.caption(f"⏸️ {f}")
        with c2:
            if st.button("▶️", key=f"en_{f}"):
                shutil.move(str(p), str(PD / f)); st.rerun()
        with c3:
            if st.button("🗑️", key=f"dd_{f}"):
                p.unlink(); st.rerun()
