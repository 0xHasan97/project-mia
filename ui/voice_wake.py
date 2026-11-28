"""Wake word controls - clear status feedback."""

import streamlit as st

from voice import wake_word


def render_controls():
    st.markdown("<div class='sec'>Wake Word</div>", unsafe_allow_html=True)

    if not wake_word.is_available():
        with st.expander("Not installed (optional)", expanded=False):
            st.caption(
                "Mia runs on cloud models only, so the wake-word "
                "detector is **not** installed by default. It needs a "
                "local model, so only add it if you want it:"
            )
            st.code(
                "pip install openwakeword sounddevice numpy",
                language="bash",
            )
            st.caption("Default wake word: **hey jarvis**")
        return

    s = wake_word.status()
    state = s["state"]

    if state == "running":
        st.success("Listening for 'hey jarvis'")
        if st.button("Stop listening", key="wake_stop",
                     width="stretch"):
            wake_word.stop()
            st.rerun()

    elif state == "starting":
        st.info("Starting (the first run loads the local model)...")
        if st.button("Cancel", key="wake_cancel",
                     width="stretch"):
            wake_word.stop()
            st.rerun()

    elif state == "error":
        st.error(f"Error: {s.get('error', 'unknown')}")
        if st.button("Retry", key="wake_retry",
                     width="stretch"):
            wake_word.start()
            st.rerun()

    else:
        if st.button("Enable wake word", key="wake_start",
                     width="stretch"):
            ok = wake_word.start()
            if ok:
                st.rerun()
            else:
                st.error("Could not start")
