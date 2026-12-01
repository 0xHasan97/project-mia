"""Settings — providers, model, style, order, raw."""

import streamlit as st
import requests

from core import config
from core import memory as memory_mod
from core import grok
from core.agent import PERSONALITIES, RESPONSE_STYLES
from ui import avatar as avatar_mod


# ============================================================
#  Helpers
# ============================================================
def _mask(s):
    if not s:
        return "(empty)"
    return s[:6] + "…" + s[-4:] if len(s) > 12 else "•" * len(s)


def _test(name, info):
    try:
        from core.agent import _extract_text
        from core.brain import _build_one
        llm = _build_one(name, info, 0.0, None)
        r = llm.invoke("Reply with exactly: OK")
        text = _extract_text(getattr(r, 'content', r))
        return True, f"OK — {text[:40]}"
    except Exception as e:
        return False, str(e)[:200]


def _fetch_openai_compat(url, key, timeout=15):
    r = requests.get(f"{url.rstrip('/')}/models",
                     headers={"Authorization": f"Bearer {key}"},
                     timeout=timeout)
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]


def _fetch_gemini(key, timeout=15):
    r = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/models?key={key}",
        timeout=timeout)
    r.raise_for_status()
    return [m["name"].replace("models/", "")
            for m in r.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]


def _fetch_models(name, info):
    key = info.get("key", "")
    url = info.get("url", "")
    try:
        if name == "gemini":
            return _fetch_gemini(key), None
        defaults = {
            "groq": "https://api.groq.com/openai/v1",
            "cerebras": "https://api.cerebras.ai/v1",
            "together": "https://api.together.xyz/v1",
            "openrouter": "https://openrouter.ai/api/v1",
            "deepseek": "https://api.deepseek.com/v1",
            "openai": "https://api.openai.com/v1",
            "mistral": "https://api.mistral.ai/v1",
            "freellmapi": "http://127.0.0.1:31415/v1",
        }
        base = url or defaults.get(name, "")
        if not base:
            return None, f"No URL configured for '{name}'"
        return _fetch_openai_compat(base, key), None
    except requests.exceptions.ConnectionError:
        return None, f"Cannot reach {name}."
    except requests.exceptions.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        return None, f"HTTP {code}: {str(e)[:120]}"
    except Exception as e:
        return None, str(e)[:160]


NON_CHAT = [
    "whisper", "tts", "audio", "speech", "voice",
    "orpheus", "playai", "resemble", "bark", "sovits",
    "embedding", "embed", "moderation", "guard", "safety",
    "-image", "dall-e", "dalle", "flux", "stable-diffusion",
    "sd-", "image-generation", "vision-image",
    "veo", "video", "sora", "rerank", "deprecated",
]


def probe_models(name, info, models, timeout=8, limit=6):
    """Return the models that actually answer, fastest first.

    The model list a provider advertises is not the same as the list
    that works right now: Google retires models, aliases such as
    "gemini-flash-latest" can 404, and busy models answer with 429/503.
    Probing each candidate with a short timeout keeps the configured
    order useful instead of failing over on every request.
    """
    import time

    from core.brain import _build_one

    responsive = []
    for m in list(models)[:limit + 4]:
        try:
            llm = _build_one(name, info, 0.0, m)
        except Exception:
            continue
        start = time.perf_counter()
        try:
            llm.invoke("ping", timeout=timeout)
            responsive.append((time.perf_counter() - start, m))
        except Exception:
            continue
    responsive.sort()
    return [m for _, m in responsive]


def _is_chat_model(model_id):
    m = model_id.lower()
    return not any(x in m for x in NON_CHAT)


def _pick_best(name, models, limit=16):
    if not models:
        return []
    usable = [m for m in models if _is_chat_model(m)]
    prefs = {
        "groq": [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "openai/gpt-oss-safeguard-20b",
            "allam-2-7b",
            "meta-llama/llama-prompt-guard-2-22m",
            "meta-llama/llama-prompt-guard-2-86m",
            "qwen/qwen3.8-27b"
        ],
        "gemini": [
            "gemini-3.8-flash",
            "gemini-3.7-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-flash-latest",
            "gemini-flash-lite-latest",
            "gemini-3-flash-preview",
            "gemini-3.1-flash-lite-preview",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemma-4-31b-it"
        ],
        "openai": ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-4.1"],
        "deepseek": ["deepseek-chat", "deepseek-reasoner"],
        "openrouter": ["deepseek/deepseek-chat",
                       "meta-llama/llama-3.3-70b-instruct:free",
                       "google/gemini-flash-1.5:free"],
        "cerebras": ["llama-3.3-70b", "llama3.1-70b", "llama3.1-8b"],
        "mistral": ["mistral-large-latest", "mistral-small-latest"],
        "freellmapi": ["auto"],
    }
    picked = []
    for pref in prefs.get(name, []):
        for m in usable:
            if (m == pref or pref in m) and m not in picked:
                picked.append(m)
                if len(picked) >= limit:
                    return picked
    for m in usable:
        if m not in picked:
            picked.append(m)
        if len(picked) >= limit:
            break
    return picked


def _mcp_servers():
    """The MCP servers - the tools of other programs."""
    from core import mcp as mcp_mod
    st.markdown("---")
    st.markdown("##### 🔌 MCP servers")
    st.caption("A MCP server is a program that offers tools. Mia calls "
               "them while she answers - a file server, a database, a "
               "home assistant, anything that speaks MCP.")
    servers = mcp_mod.load_servers()
    if servers:
        for s in servers:
            c1, c2 = st.columns([6, 1])
            with c1:
                on = "🟢" if s.get("enabled", True) else "⏸️"
                st.markdown(f"{on} **{s.get('name')}** — "
                            f"`{s.get('command')} "
                            f"{' '.join(s.get('args') or [])}`")
            with c2:
                if st.button("🗑️", key=f"rm_mcp_{s.get('name')}"):
                    mcp_mod.remove_server(s.get("name"))
                    st.rerun()
    else:
        st.info("No MCP server yet. REA (the reverse engineering one) "
                "comes with Mia.")
    with st.form("new_mcp", clear_on_submit=True):
        c1, c2 = st.columns([2, 3])
        with c1:
            mname = st.text_input("Name", placeholder="files")
        with c2:
            mcmd = st.text_input("Command", placeholder="npx")
        margs = st.text_input("Arguments", placeholder="-y mcp-files")
        if st.form_submit_button("Add the server"):
            if mname.strip() and mcmd.strip():
                mcp_mod.add_server(mname.strip(), mcmd.strip(),
                                   margs.split() if margs.strip() else [])
                st.rerun()


def _model_health(cfg):
    """Show which of the configured models still answer.

    Providers retire models without a warning, so a list can be half
    dead.  Every dead model costs a timeout on every request before
    the next one answers.  This button asks them all - and can throw
    the dead ones away.
    """
    st.markdown("---")
    st.markdown("##### 🩺 Health of the models")
    st.caption("Ask every model of every provider whether it still "
               "answers. The dead ones slow every question down.")
    if not st.button("🔍 Check the models", key="check_models"):
        return
    from core.brain import _build_one
    import time
    import concurrent.futures

    dead = []
    shaky = []
    rows = []

    # Every model that is asked at the same time: one slow model must
    # not make the whole page wait for it.
    jobs = []
    for pname, info in (cfg.get("providers") or {}).items():
        if not isinstance(info, dict) or not info.get("enabled", True):
            continue
        models = info.get("models") or []
        if isinstance(models, str):
            models = [models]
        for m in models:
            jobs.append((pname, info, m))

    def _ask(job):
        pname, info, m = job
        start = time.perf_counter()
        try:
            llm = _build_one(pname, info, 0.0, m)
            llm.invoke("ping", timeout=12)
            took = time.perf_counter() - start
            return (pname, m, f"answers in {took:.1f} s", took, "")
        except Exception as e:  # noqa: BLE001
            took = time.perf_counter() - start
            msg = str(e)
            if "404" in msg or "NOT_FOUND" in msg:
                why = "gone (404)"
            elif "503" in msg or "UNAVAILABLE" in msg:
                why = "busy (503)"
            elif "Deadline" in msg or "timeout" in msg.lower():
                why = "too slow"
            else:
                why = msg[:60]
            return (pname, m, f"{why} after {took:.0f} s", took, why)

    if jobs:
        bar = st.progress(0.0, text="Asking the models ...")
        done = 0
        with concurrent.futures.ThreadPoolExecutor(
                max_workers=min(8, len(jobs))) as pool:
            futures = [pool.submit(_ask, job) for job in jobs]
            for fut in concurrent.futures.as_completed(futures):
                try:
                    pname, m, state, took, why = fut.result()
                except Exception:  # noqa: BLE001
                    continue
                done += 1
                bar.progress(min(1.0, done / len(jobs)),
                             text=f"{state}  ({done}/{len(jobs)})")
                rows.append({"Model": m, "Provider": pname, "State": state})
                if "gone (404)" in state:
                    dead.append((pname, m))
                elif why:
                    shaky.append((pname, m))
        bar.empty()
    if not rows:
        st.info("No models are configured.")
        return
    st.dataframe(rows, hide_index=True, use_container_width=True)
    if shaky:
        st.caption(f"{len(shaky)} model(s) are busy or too slow right now - "
                   "they are kept, they only come later in the line.")
    if dead:
        st.warning(f"{len(dead)} model(s) are gone for good (404).")
        if st.button(f"🗑️ Remove the {len(dead)} dead model(s)",
                     key="rm_dead_models"):
            for pname, m in dead:
                info = (cfg.get("providers") or {}).get(pname) or {}
                models = [x for x in (info.get("models") or []) if x != m]
                info["models"] = models
                config.save(cfg)
            st.success("The dead models are gone.")
            st.rerun()


# ============================================================
#  Main render
# ============================================================
def render():
    st.header("⚙️ Settings")
    t_prov, t_model, t_order, t_raw, t_backup, t_style = st.tabs([
        "🔑 Providers",
        "🤖 Model",
        "🔀 Order",
        "📄 Raw",
        "💾 Backup",
        "🎭 Style",
    ])

    # ============================================================
    #  STYLE TAB — fun mode, personality, response style
    # ============================================================
    with t_style:
        st.caption("Fun mode, personality, and response style. "
                   "Applies to all new chats.")
        mem = memory_mod.load()

        # --- the look ---
        st.subheader("🎨 Look")
        c1, c2 = st.columns(2)
        with c1:
            light = st.toggle("☀️ Light theme",
                              value=bool(mem.get("light_theme", False)),
                              key="set_light_theme",
                              help="A light version of Mia. The choice is "
                                   "remembered for the next start.")
        with c2:
            st.caption("The dark glass is Mia's default. The light theme "
                       "keeps the glass, but on a light background.")
        if light != bool(mem.get("light_theme", False)):
            mem["light_theme"] = light
            memory_mod.save(mem)
            st.rerun()

        st.subheader("🎭 Fun Mode")
        fun_keys = list(grok.FUN_PROMPTS.keys())
        cur_fun = mem.get("fun_mode", "Normal")
        fun_mode = st.selectbox(
            "Fun mode", fun_keys,
            index=fun_keys.index(cur_fun) if cur_fun in fun_keys else 0,
            key="set_fun_mode",
            label_visibility="collapsed")
        if fun_mode != cur_fun:
            mem["fun_mode"] = fun_mode
            memory_mod.save(mem)
            st.success(f"Fun mode set to: {fun_mode}")
        for k in fun_keys:
            with st.expander(f"ℹ️ {k}"):
                st.caption(grok.FUN_PROMPTS[k] or "Default — no extra instructions.")

        st.subheader("🎙️ Personality")
        pkeys = list(PERSONALITIES.keys())
        cur_p = mem.get("default_personality", "Assistant")
        personality = st.selectbox(
            "Personality", pkeys,
            index=pkeys.index(cur_p) if cur_p in pkeys else 0,
            key="set_personality",
            label_visibility="collapsed")
        if personality != cur_p:
            mem["default_personality"] = personality
            memory_mod.save(mem)
            st.success(f"Personality set to: {personality}")

        st.subheader("📝 Response Style")
        skeys = list(RESPONSE_STYLES.keys())
        cur_s = mem.get("default_style", "Balanced")
        style = st.selectbox(
            "Response style", skeys,
            index=skeys.index(cur_s) if cur_s in skeys else 0,
            # The key follows the stored style: with a fixed key the
            # widget would keep an old choice and write it back, so
            # the Memory page and this page would undo each other.
            key="set_style_" + str(cur_s),
            label_visibility="collapsed")
        if style != cur_s:
            mem["default_style"] = style
            memory_mod.save(mem)
            st.success(f"Response style set to: {style}")
        st.caption(f"Effect: {RESPONSE_STYLES.get(style, '') or 'Default tone'}")

        # ---- Mia's look -------------------------------------------------
        # The models have their own page now ("Mia's look" in the
        # sidebar): there they can be previewed and turned, and a
        # model can be added from the computer.
        models = avatar_mod.list_models()
        current_entry = avatar_mod.current_model()
        if models:
            st.caption(
                f"{len(models)} models in models/avatars - Mia wears "
                f"**{current_entry['label'] if current_entry else 'the built-in character'}**. "
                "The MMD characters are for personal, non-commercial use "
                "only and must not be redistributed.")
            if st.button("👤 Open Mia's look", key="settings_open_look"):
                st.session_state["mode_radio"] = "\U0001F464  Look"
                st.rerun()
        else:
            st.info("No 3D models found. Run tools/prepare_avatars.py to "
                    "unpack the archives in models/.")

    # ============================================================
    #  PROVIDERS TAB
    # ============================================================
    with t_prov:
        st.caption("Add keys here. Changes apply immediately.")
        cfg = config.load()
        existing = cfg.get("providers", {})

        if existing:
            c1, c2 = st.columns([1, 4])
            with c1:
                if st.button("🔄 Refresh ALL",
                             width="stretch",
                             type="primary",
                             key="refresh_all"):
                    _refresh_all(existing)
            with c2:
                st.caption("Fetch the current model list from every provider.")

        if existing:
            st.subheader(f"Configured ({len(existing)})")
            for name, info in list(existing.items()):
                _provider_card(name, info)

        _mcp_servers()

        st.divider()
        st.subheader("➕ Add a provider")
        all_p = list(config.PROVIDERS.keys())
        avail = [p for p in all_p if p not in existing]
        if not avail:
            st.success("✅ All available providers are configured.")
        else:
            pick = st.selectbox(
                "Provider type", avail,
                format_func=lambda k: config.PROVIDERS[k]["label"],
                key="add_pick")
            if pick not in avail:
                # the widget still remembers a provider that was
                # removed in the meantime
                pick = avail[0]
            meta = config.PROVIDERS[pick]
            st.caption(meta["help"])
            with st.form("add_provider", clear_on_submit=True):
                key = st.text_input("API key", type="password")
                url = ""
                models_csv = ""
                if meta.get("needs_url") or pick == "custom":
                    url = st.text_input("Base URL")
                if pick == "custom" or meta.get("default_models") == []:
                    models_csv = st.text_input("Models (comma-separated)")
                if st.form_submit_button("Add", type="primary"):
                    if not key.strip():
                        st.error("Key required.")
                    else:
                        models = ([m.strip() for m in models_csv.split(",")
                                   if m.strip()]
                                  or meta.get("default_models", []))
                        config.add_provider(pick, key.strip(),
                                            url.strip(), models)
                        st.success(f"Added {meta['label']}")
                        st.rerun()

    # ============================================================
    #  MODEL TAB
    # ============================================================
    with t_model:
        st.caption("Pick which model runs.")
        cfg = config.load()
        active = config.list_all_models()
        current = cfg.get("active_model", "auto")
        options = ["auto"] + [f"{p}::{m}" for p, m in active]

        def fmt(v):
            if v == "auto":
                return "auto — Mia picks the model that fits the question"
            p, m = v.split("::", 1)
            return f"{m}  ({p})"

        idx = 0
        for i, o in enumerate(options):
            if o == current or (o != "auto" and o.endswith(f"::{current}")):
                idx = i
                break

        chosen = st.radio("Model", options, index=idx,
                          format_func=fmt,
                          # The key follows the stored model.  With a
                          # fixed key the radio would keep an old
                          # selection and write it back - the model
                          # that the probe (or the brain) picked would
                          # be lost.
                          key="model_pick_" + str(current))
        if chosen != current:
            # Store "provider::model" so the right model is sent to the
            # right provider. Storing only the model name sent e.g. a
            # Groq-only model to OpenAI/Gemini as well.
            config.set_active_model(chosen)
            st.success(f"Set: {fmt(chosen)}")
            st.rerun()

        _model_health(cfg)

    # ============================================================
    #  ORDER TAB
    # ============================================================
    with t_order:
        st.caption("Try providers top-to-bottom.")
        cfg = config.load()
        order = cfg.get("order", [])
        if not order:
            st.info("Add a provider first.")
        else:
            for i, name in enumerate(order):
                meta = config.PROVIDERS.get(name, {})
                c1, c2, c3 = st.columns([6, 1, 1])
                with c1:
                    p = cfg["providers"].get(name, {})
                    mark = "✅" if p.get("enabled") else "⏸️"
                    st.markdown(f"{mark} **{i+1}.** {meta.get('label', name)}")
                with c2:
                    if i > 0 and st.button("↑", key=f"up_{name}"):
                        order[i-1], order[i] = order[i], order[i-1]
                        config.set_order(order)
                        st.rerun()
                with c3:
                    if i < len(order)-1 and st.button("↓", key=f"dn_{name}"):
                        order[i+1], order[i] = order[i], order[i+1]
                        config.set_order(order)
                        st.rerun()

    # ============================================================
    #  RAW TAB
    # ============================================================
    with t_raw:
        st.caption("Stored in `data/providers.json`.")
        import json as _j
        st.code(_j.dumps(config.load(), indent=2), language="json")

    # ============================================================
    #  BACKUP TAB
    # ============================================================
    with t_backup:
        from core import backup as backup_mod
        st.caption("One ZIP with the chats, the memory, the projects, the "
                   "automations and the prompt library. The API keys are "
                   "not part of a backup - they stay in `data/providers.json` "
                   "and `.env`.")

        c1, c2 = st.columns(2)
        with c1:
            try:
                payload = backup_mod.export_bytes()
                from datetime import datetime
                stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
                st.download_button(
                    "⬇️ Download a backup", data=payload,
                    file_name=f"mia-backup-{stamp}.zip",
                    mime="application/zip", width="stretch")
                info = backup_mod.describe(payload)
                st.caption(f"{len(payload) / 1024:.0f} KB")
                if info["ok"]:
                    st.caption("In it: " + ", ".join(info["files"]))
                    missing = info["info"].get("missing") or []
                    if missing:
                        st.caption("There was nothing yet for: "
                                   + ", ".join(missing))
            except Exception as e:
                st.error(f"Could not make the backup: {e}")
        with c2:
            st.markdown("**Restore**")
            upload = st.file_uploader("Choose a backup", type=["zip"],
                                      key="backup_upload",
                                      label_visibility="collapsed")
            if upload is not None:
                data = upload.getvalue()
                info = backup_mod.describe(data)
                if not info["ok"]:
                    st.error(info["error"] or "That file cannot be read.")
                else:
                    st.write("The file contains: " +
                             ", ".join(info["files"]))
                    if st.button("♻️ Restore", type="primary",
                                 width="stretch"):
                        result = backup_mod.restore(data)
                        if result["error"]:
                            st.error(result["error"])
                        else:
                            st.success("Restored: " +
                                       ", ".join(result["restored"]))
                            st.info("The chats are back after the next "
                                    "restart - use 🗑️ on a chat to remove "
                                    "it for good.")
                            st.rerun()


# ============================================================
#  Provider card
# ============================================================
def _provider_card(name, info):
    meta = config.PROVIDERS.get(name, {})
    key_id = name.replace("_", "__")

    with st.container(border=True):
        c1, c2, c3 = st.columns([3, 2, 1])
        with c1:
            st.markdown(f"**{meta.get('label', name)}**")
            st.caption(f"`{name}` · URL: `{info.get('url') or '—'}`")
        with c2:
            st.caption(f"Key: `{_mask(info.get('key', ''))}`")
            st.caption(f"Models: {len(info.get('models', []))}")
        with c3:
            en = st.toggle("Enabled",
                           value=info.get("enabled", True),
                           key=f"en_{key_id}")
            if en != info.get("enabled", True):
                config.set_enabled(name, en)
                st.rerun()

        b1, b2, b3, b4, b5 = st.columns([1, 1, 1, 1, 1])
        with b1:
            if st.button("🧪 Test", key=f"t_{key_id}",
                         width="stretch"):
                with st.spinner("Testing..."):
                    ok, msg = _test(name, info)
                st.session_state[f"tres_{key_id}"] = (ok, msg)
        with b2:
            if st.button("🔄 Refresh", key=f"r_{key_id}",
                         width="stretch"):
                with st.spinner("Fetching..."):
                    models, err = _fetch_models(name, info)
                if err:
                    st.session_state[f"rres_{key_id}"] = ("err", err)
                else:
                    picked = _pick_best(name, models)
                    if not picked:
                        st.session_state[f"rres_{key_id}"] = (
                            "warn", f"{len(models)} returned, none usable")
                    else:
                        cfg = config.load()
                        if name in cfg["providers"]:
                            cfg["providers"][name]["models"] = picked
                            config.save(cfg)
                        st.session_state[f"rres_{key_id}"] = (
                            "ok", f"Updated → {len(picked)} models")
                        st.rerun()
        with b3:
            if st.button("👁️ Reveal", key=f"rv_{key_id}",
                         width="stretch"):
                st.session_state[f"showkey_{key_id}"] = True
        with b4:
            if st.button("🗑️ Remove", key=f"rm_{key_id}",
                         width="stretch"):
                config.remove_provider(name)
                st.rerun()
        with b5:
            if st.button("🔬 Probe", key=f"pr_{key_id}",
                         width="stretch",
                         help="Check which models answer right now"):
                with st.spinner("Probing models..."):
                    good = probe_models(name, info,
                                        info.get("models", []) or
                                        config.get_provider_models(name))
                if good:
                    cfg = config.load()
                    if name in cfg["providers"]:
                        current = cfg["providers"][name].get("models", [])
                        # Responsive models first, the rest kept as
                        # fallbacks for later.
                        cfg["providers"][name]["models"] = good + [
                            m for m in current if m not in good]
                        config.save(cfg)
                    st.session_state[f"rres_{key_id}"] = (
                        "ok", f"Responsive models: {len(good)}")
                    st.rerun()
                else:
                    st.session_state[f"rres_{key_id}"] = (
                        "warn", "No model answered — check the key/limits")

        if st.session_state.get(f"showkey_{key_id}"):
            st.code(info.get("key", ""), language=None)
            if st.button("Hide", key=f"hk_{key_id}"):
                st.session_state.pop(f"showkey_{key_id}", None)
                st.rerun()

        tr = st.session_state.get(f"tres_{key_id}")
        if tr:
            (st.success if tr[0] else st.error)(tr[1])
        rr = st.session_state.get(f"rres_{key_id}")
        if rr:
            kind, msg = rr
            if kind == "ok":
                st.success(f"✅ {msg}")
            elif kind == "warn":
                st.warning(f"⚠️ {msg}")
            else:
                st.error(f"❌ {msg}")

        models = info.get("models", [])
        if models:
            st.caption("Current models: " +
                       " · ".join(f"`{m}`" for m in models))


def _refresh_all(providers):
    prog = st.progress(0.0, text="Refreshing...")
    success, failed = [], []
    total = len(providers)
    for i, (name, info) in enumerate(providers.items()):
        prog.progress((i + 0.5) / total, text=f"Fetching {name}…")
        models, err = _fetch_models(name, info)
        if err:
            failed.append(f"{name}: {err}")
        else:
            picked = _pick_best(name, models)
            if picked:
                cfg = config.load()
                if name in cfg["providers"]:
                    cfg["providers"][name]["models"] = picked
                    config.save(cfg)
                success.append(f"{name} ({len(picked)})")
            else:
                failed.append(f"{name}: no usable chat models")
    prog.progress(1.0, text="Done")
    prog.empty()
    if success:
        st.success("✅ Updated: " + ", ".join(success))
    if failed:
        st.error("❌ Failed:\n" + "\n".join(f"  · {f}" for f in failed))
    if success:
        st.rerun()
