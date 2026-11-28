"""
REA tab for Mia's Streamlit UI.
"""

import streamlit as st
from typing import List

from core.rea_integration.manager import get_rea_manager, ReaManager


def render_rea_sidebar():
    """Render REA status indicator in the sidebar."""
    mgr = get_rea_manager()
    if mgr.is_available():
        st.sidebar.markdown(
            "<div style='color:#60A5FA;font-size:0.78rem;"
            "padding:0.4rem 0.8rem;'>"
            "<span class='status-dot status-online'></span>"
            "REA ready</div>",
            unsafe_allow_html=True,
        )
    else:
        st.sidebar.markdown(
            "<div style='color:#F87171;font-size:0.78rem;"
            "padding:0.4rem 0.8rem;'>"
            "<span class='status-dot status-offline'></span>"
            "REA not found</div>",
            unsafe_allow_html=True,
        )


def _show_result(result) -> None:
    """Display a ReaResult in the Streamlit UI."""
    if not result.ok:
        st.error(f"❌ REA failed (exit {result.exit_code})")
        if result.stderr:
            with st.expander("Error details"):
                st.code(result.stderr, language=None)
        elif result.stdout:
            with st.expander("Output"):
                st.code(result.stdout, language=None)
        return

    st.success(f"✅ REA {result.command} completed in {result.duration_ms}ms")

    if isinstance(result.data, dict):
        st.json(result.data, expanded=False)
    elif isinstance(result.data, list):
        st.json(result.data, expanded=False)
    elif isinstance(result.data, str):
        st.code(result.data, language=None)
    elif result.data is not None:
        st.json(result.data, expanded=False)
    else:
        if result.stdout:
            st.code(result.stdout, language=None)


def render_rea_tab(agent=None):
    """Main REA tab rendered in Mia's app."""
    st.markdown("## 🕵️ Reverse Engineer (REA)")
    st.markdown(
        "Analyze binaries, applications, and files with REA "
        "(Reverse Engineer Anything). REA runs locally via its CLI."
    )

    mgr = get_rea_manager()

    if not mgr.is_available():
        st.warning(
            "⚠️ REA is not available. "
            "Make sure `rea/scripts/rea.mjs` exists and Node.js is installed."
        )
        st.code(
            f"Expected CLI: {mgr._client.REA_CLI}\n"
            f"REA directory: {mgr._client.REA_DIR}"
        )
        return

    status = mgr.status()
    with st.expander("💡 Status", expanded=False):
        st.json(status)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📦 Analyze a file or app")
        target = st.text_input(
            "Target path (exe, dll, apk, .js bundle, .wasm, .sqlite…)",
            key="rea_target",
            placeholder="e.g. C:\\Windows\\system32\\notepad.exe",
        )
        analysis_type = st.selectbox(
            "Analysis type",
            [
                "Auto-detect (analyze)",
                "Inspect artifact",
                "Binary layout",
                "Managed (.NET PE)",
                "Go binary",
                "Rust binary",
                "SQLite database",
                "WASM artifact",
                "PE resources",
                "JavaScript/Electron app",
            ],
            key="rea_analysis_type",
        )
        run_btn = st.button("🔍 Analyze", type="primary",
                            width="stretch", key="rea_analyze_btn")

    with col2:
        st.subheader("🔍 Search / Trace")
        search_tab = st.radio(
            "Operation", ["Search strings", "Trace feature"],
            horizontal=True, key="rea_search_tab",
        )
        query = st.text_input(
            "Query / feature name",
            key="rea_query",
            placeholder="e.g. 'CreateFile' or 'search'",
        )
        search_btn = st.button(
            "🔎 Run", type="primary",
            width="stretch", key="rea_search_btn",
        )

    if run_btn and target:
        with st.spinner(f"Running REA analysis on {target}…"):
            result = _run_analysis(mgr, target, analysis_type)
        _show_result(result)

    if search_btn and target and query:
        with st.spinner(f"Running REA search on {target}…"):
            if search_tab == "Search strings":
                result = mgr.search(target, query)
            else:
                result = mgr.trace(target, query)
        _show_result(result)

    # ---------------------------------------------------------------- #
    st.markdown("---")
    st.subheader("⚙️ Diagnostics")

    diag_col1, diag_col2 = st.columns(2)

    with diag_col1:
        if st.button("🩺 Doctor", width="stretch", key="rea_doctor_btn"):
            with st.spinner("Running REA doctor…"):
                result = mgr.doctor()
            _show_result(result)

    with diag_col2:
        if st.button("📋 Capabilities", width="stretch", key="rea_caps_btn"):
            with st.spinner("Listing capabilities…"):
                result = mgr.capabilities()
            _show_result(result)
        if st.button("🔌 Providers", width="stretch", key="rea_prov_btn"):
            with st.spinner("Listing providers…"):
                result = mgr.providers()
            _show_result(result)

    # ---------------------------------------------------------------- #
    st.markdown("---")
    st.subheader("🛠️ Advanced — Run any REA command")

    cmd = st.text_input(
        "REA command",
        key="rea_adv_cmd",
        placeholder="e.g. inspect-macho",
    )
    adv_args = st.text_input(
        "Arguments (space-separated)",
        key="rea_adv_args",
        placeholder="e.g. /path/to/file",
    )
    adv_flags = st.text_input(
        "Extra flags",
        key="rea_adv_flags",
        placeholder='e.g. --format json',
    )

    if st.button("▶️ Run", width="stretch", key="rea_adv_run_btn") and cmd:
        args = adv_args.split() if adv_args else None
        flags = adv_flags.split() if adv_flags else None
        with st.spinner(f"Running: rea {cmd}…"):
            result = mgr.run_command(cmd, args=args, extra_flags=flags)
        _show_result(result)


def _run_analysis(mgr: ReaManager, target: str, analysis_type: str):
    """Dispatch to the appropriate REA analysis method."""
    mapping = {
        "Auto-detect (analyze)": lambda: mgr.analyze(target),
        "Inspect artifact": lambda: mgr.inspect_artifact(target),
        "Binary layout": lambda: mgr.inspect_binary_layout(target),
        "Managed (.NET PE)": lambda: mgr.inspect_managed_artifact(target),
        "Go binary": lambda: mgr.inspect_go_binary(target),
        "Rust binary": lambda: mgr.inspect_rust_binary(target),
        "SQLite database": lambda: mgr.inspect_sqlite_database(target),
        "WASM artifact": lambda: mgr.inspect_wasm_artifact(target),
        "PE resources": lambda: mgr.inspect_pe_resources(target),
        "JavaScript/Electron app": lambda: mgr.analyze_javascript_application(target),
    }
    fn = mapping.get(analysis_type, lambda: mgr.analyze(target))
    return fn()
