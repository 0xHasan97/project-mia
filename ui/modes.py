"""Imagine, Library, Screen, Canvas, Prompts, Memory."""

import os
from datetime import datetime
from pathlib import Path as _P
import streamlit as st

from core.state import conv, add_msg
from core.handlers import (capture_screen, describe_image, extract_text,
                           image_mime)
from core import memory as memory_mod
from core import prompts as prompt_mod
from core import imagegen


def imagine():
    st.markdown("### 🎨 Imagine")
    st.caption("Generate images with 6 providers.")
    t1, t2 = st.tabs(["✨ Create", "🖼️ Gallery"])
    with t1: _imagine_create()
    with t2: _imagine_gallery()


def _imagine_create():
    mem = memory_mod.load()
    keys = list(imagegen.PROVIDERS.keys())
    default = mem.get("image_provider", "pollinations")
    if default not in keys:
        default = "pollinations"
    c1, c2 = st.columns([2, 2])
    with c1:
        provider = st.selectbox(
            "Provider", keys, index=keys.index(default),
            format_func=lambda k: imagegen.PROVIDERS[k]["label"],
            key="img_provider")
        if provider != mem.get("image_provider"):
            mem["image_provider"] = provider; memory_mod.save(mem)
    with c2:
        st.caption(imagegen.PROVIDERS[provider]["help"])
    meta = imagegen.PROVIDERS[provider]
    c3, c4 = st.columns([2, 1])
    with c3:
        model = st.selectbox("Model", meta["models"] or ["auto"],
                              key="img_model") \
            if meta["models"] else ""
        st.caption("Model auto-selected.")
    with c4:
        size = st.selectbox("Size", meta["sizes"], key="img_size")

    # Art style dropdown for Perchance
    art_style = None
    if provider == "perchance" and meta.get("art_styles"):
        style_keys = list(meta["art_styles"].keys())
        art_style = st.selectbox(
            "Art Style", ["auto"] + style_keys,
            key="img_art_style")
        if art_style == "auto":
            art_style = None

    prompt = st.text_area("Prompt",
        placeholder="A cozy cabin in a snowy forest, cinematic lighting",
        height=100, key="imagine_prompt")
    c5, c6 = st.columns([1, 1])
    with c5:
        num = st.slider("How many?", 1, 32, 1, key="img_num")
    with c6:
        seed = st.number_input("Seed (-1 = random)", value=-1, step=1,
                               key="img_seed")
    if st.button("🎨 Generate", type="primary") and prompt.strip():
        prog = st.progress(0.0, text="Starting...")
        results = []
        errors = []
        try:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            def _gen(i):
                try:
                    img, path = imagegen.generate(
                        prompt=prompt, provider=provider, size=size,
                        model=model, seed=(int(seed) + i) if seed >= 0 else -1,
                        art_style=art_style)
                    return img, path, None
                except Exception as e:
                    return None, None, str(e)
            with ThreadPoolExecutor(max_workers=num) as ex:
                futs = {ex.submit(_gen, i): i for i in range(num)}
                for j, fut in enumerate(as_completed(futs), 1):
                    img, path, err = fut.result()
                    if err:
                        errors.append(err)
                    else:
                        results.append((img, path))
                    prog.progress(j / num,
                        text=f"Generating {j}/{num}…")
            prog.empty()
            if results:
                st.success(f"Generated {len(results)} — saved to data/gallery/")
                if errors:
                    st.warning("Failed: " + "; ".join(errors))
                cols = st.columns(min(len(results), 2))
                for i, (img, path) in enumerate(results):
                    with cols[i % 2]:
                        st.image(img, caption=prompt[:60],
                                  width="stretch")
                        st.download_button(
                            "⬇️ Download", data=img,
                            file_name=path.name if path else f"mia_{i}.png",
                            mime="image/png",
                            key=f"dl_img_{i}")
            else:
                st.error("All generations failed: " + "; ".join(errors))
        except Exception as e:
            prog.empty(); st.error(f"❌ {e}")


def _imagine_gallery():
    items = imagegen.list_gallery()
    if not items:
        st.info("No images yet."); return
    st.caption(f"{len(items)} image(s)")
    cols = st.columns(3)
    for i, path in enumerate(items[:60]):
        with cols[i % 3]:
            st.image(str(path), width="stretch")
            st.caption(path.name)
            c1, c2 = st.columns(2)
            with c1:
                st.download_button("⬇️", data=path.read_bytes(),
                                   file_name=path.name, mime="image/png",
                                   key=f"gdl_{i}", width="stretch")
            with c2:
                if st.button("🗑️", key=f"gdel_{i}", width="stretch"):
                    imagegen.delete_from_gallery(path); st.rerun()


def library(agent):
    st.markdown("### 📄 Library")
    up = st.file_uploader("Upload any file",
        type=["pdf", "docx", "txt", "md", "csv", "json",
              "png", "jpg", "jpeg", "mp3", "wav"],
        label_visibility="collapsed", key="library_upload")
    if not up: return
    data = up.read()
    try: content = extract_text(up.name, data)
    except Exception as e: content = f"[error: {e}]"
    st.success(f"Loaded {up.name}")
    with st.expander("Preview"): st.text(content[:1500])
    q = st.text_input("Ask about this file:", "Summarize it.")
    if st.button("Send", type="primary") and q:
        from ui.chat import stream_reply
        stream_reply(agent, q,
                     extra_context=f"[FILE: {up.name}]\n{content[:8000]}")


def screen():
    st.markdown("### 🖥️ Screen")
    if st.button("📸 Capture Screen", type="primary"):
        try:
            st.session_state.screen = capture_screen()
            st.image(st.session_state.screen, caption="Captured")
        except Exception as e:
            st.error(f"Capture failed: {e}")
    if "screen" in st.session_state:
        q = st.text_input("Ask about the screen:", "Describe this.")
        if st.button("Analyze", type="primary") and q:
            with st.spinner("Analyzing..."):
                try:
                    st.markdown(describe_image(st.session_state.screen, q))
                except Exception as e:
                    st.error(str(e))


def canvas():
    st.markdown("### 📐 Canvas")
    if "canvas_text" not in st.session_state:
        st.session_state.canvas_text = "# My Canvas\n\nStart typing.\n"

    # If canvas_text was updated via prompt buttons, update the widget state BEFORE instantiation
    if "canvas_update_pending" in st.session_state:
        st.session_state.canvas_text = st.session_state.pop("canvas_update_pending")
        # NB: do not also write st.session_state["canvas_area"] — the
        # widget below already receives the value, and setting both makes
        # Streamlit complain about a conflicting widget value.

    c1, c2 = st.columns([2, 1])
    with c1:
        text_val = st.text_area(
            "Canvas", value=st.session_state.canvas_text,
            height=520, key="canvas_area", label_visibility="collapsed")
        if text_val != st.session_state.canvas_text:
            st.session_state.canvas_text = text_val

    with c2:
        st.markdown("**Actions**")
        if st.button("💾 Save", width="stretch"):
            os.makedirs("data", exist_ok=True)
            _P("data/canvas.md").write_text(st.session_state.canvas_text,
                                            encoding="utf-8")
            st.success("Saved")
        if st.button("📥 Download", width="stretch"):
            st.download_button("Download", data=st.session_state.canvas_text,
                               file_name="canvas.md", mime="text/markdown",
                               key="canvas_dl")
        st.divider()
        st.markdown("**Insert prompt**")
        for p in prompt_mod.load()[:5]:
            if st.button(f"{p['icon']} {p['title']}",
                         key=f"cv_p_{p.get('id', p['title'])}", width="stretch"):
                # Queue the update for the next run before widget instantiation
                st.session_state.canvas_update_pending = st.session_state.canvas_text + "\n\n" + p["prompt"]
                st.rerun()


def prompts():
    st.markdown("### ⚡ Prompt Library")
    st.caption("Saved prompts - a click sends them to the chat.")

    saved = prompt_mod.load()
    if saved:
        needle = st.text_input("🔎 Look for a prompt",
                               placeholder="title or text…",
                               key="prompts_find").strip().lower()
        shown = [p for p in saved
                 if not needle or needle in (p["title"] + " " + p["prompt"]).lower()]

    with st.expander("➕ Add new"):
        with st.form("new_prompt", clear_on_submit=True):
            t = st.text_input("Title")
            ic = st.text_input("Icon", value="⭐", max_chars=4)
            pr = st.text_area("Prompt text")
            if st.form_submit_button("Save") and t.strip() and pr.strip():
                prompt_mod.add(t.strip(), pr.strip(), ic.strip() or "⭐")
                st.rerun()
    if not saved:
        st.info("No prompts yet - add one above.")
        return
    st.caption(f"{len(shown) if saved else 0} of {len(saved)} prompts")
    for p in shown:
        c1, c2 = st.columns([6, 1])
        with c1:
            if st.button(f"{p['icon']}  {p['title']}",
                         key=f"use_{p.get('id', p['title'])}",
                         width="stretch"):
                st.session_state["_pending_prompt"] = p["prompt"]
                st.session_state["mode_radio"] = "✎  Chat"
                st.rerun()
        with c2:
            if st.button("🗑️", key=f"rm_prompt_{p.get('id', p['title'])}"):
                prompt_mod.remove_by_id(p.get("id", p["title"]))
                st.rerun()


def memory():
    st.markdown("### 🧠 Memory & Preferences")
    mem = memory_mod.load()
    st.subheader("Your name")
    name = st.text_input("Name", value=mem["user_name"], key="mem_name")
    if name != mem["user_name"]:
        mem["user_name"] = name; memory_mod.save(mem)
    st.subheader("Custom instructions")
    ci = st.text_area("How should Mia behave?",
                      value=mem["custom_instructions"], height=120,
                      key="mem_ci")
    if ci != mem["custom_instructions"]:
        mem["custom_instructions"] = ci; memory_mod.save(mem)
    st.subheader("Facts Mia should remember")
    with st.form("add_fact", clear_on_submit=True):
        nf = st.text_input("Add a fact", placeholder="I live in Dhaka")
        if st.form_submit_button("Save") and nf.strip():
            memory_mod.add_fact(nf.strip()); st.rerun()
    for f in memory_mod.load()["facts"]:
        c1, c2 = st.columns([6, 1])
        with c1: st.markdown(f"• {f.get('text', f)}")
        with c2:
            if st.button("×", key=f"rm_fact_{f.get('id', f)}"):
                # the id removes exactly this fact
                memory_mod.remove_fact(f.get("id", f.get("text", f)))
                st.rerun()
    st.divider()
    st.subheader("Response style")
    from core.agent import RESPONSE_STYLES
    keys = list(RESPONSE_STYLES.keys())
    style = st.selectbox("Default style", keys,
                         index=keys.index(mem.get("default_style", "Balanced")),
                         # The key follows the stored style, so the
                         # page shows what Settings says and cannot
                         # write an old value back.
                         key="mem_style_" + str(mem.get("default_style",
                                                        "Balanced")))
    if style != mem.get("default_style"):
        mem["default_style"] = style; memory_mod.save(mem)
