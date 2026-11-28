"""Integrations mode — YouTube, Web, Email."""

import streamlit as st


def render(agent):
    st.markdown("### Integrations")
    st.caption("External services you can use with Mia.")

    tab_yt, tab_web, tab_mail = st.tabs(
        ["YouTube", "Web Scrape", "Email"])

    with tab_yt:
        _youtube(agent)
    with tab_web:
        _web(agent)
    with tab_mail:
        _email()


def _youtube(agent):
    from integrations.youtube import get_transcript
    from ui.chat import stream_reply

    st.caption("Paste a YouTube URL — Mia fetches the transcript.")

    url = st.text_input("YouTube URL or video ID", key="yt_url",
                        placeholder="https://www.youtube.com/watch?v=...")
    if st.button("Fetch transcript", type="primary",
                 key="yt_fetch") and url.strip():
        with st.spinner("Fetching..."):
            try:
                text, vid = get_transcript(url.strip())
                st.session_state["yt_text"] = text
                st.session_state["yt_vid"] = vid
                st.success(f"Got transcript ({len(text)} chars)")
            except Exception as e:
                st.error(str(e))

    if st.session_state.get("yt_text"):
        with st.expander("Preview transcript", expanded=False):
            st.text(st.session_state["yt_text"][:2000])

        q = st.text_input("Ask Mia about this video:",
                          "Summarize with key points.", key="yt_q")
        if st.button("Ask", key="yt_ask", type="primary"):
            ctx = (f"[YOUTUBE {st.session_state.get('yt_vid')}]\n"
                   f"{st.session_state['yt_text'][:12000]}")
            stream_reply(agent, q, extra_context=ctx)


def _web(agent):
    from integrations.web_scrape import fetch_page_text
    from ui.chat import stream_reply

    st.caption("Fetch a web page and ask Mia about it.")

    url = st.text_input("Web page URL", key="web_url",
                        placeholder="https://example.com/article")
    if st.button("Fetch page", type="primary",
                 key="web_fetch") and url.strip():
        with st.spinner("Fetching..."):
            try:
                text = fetch_page_text(url.strip())
                st.session_state["web_text"] = text
                st.session_state["web_src"] = url
                st.success(f"Fetched ({len(text)} chars)")
            except Exception as e:
                st.error(str(e))

    if st.session_state.get("web_text"):
        with st.expander("Preview", expanded=False):
            st.text(st.session_state["web_text"][:2000])

        q = st.text_input("Ask Mia about this page:",
                          "Summarize the main points.", key="web_q")
        if st.button("Ask", key="web_ask", type="primary"):
            ctx = (f"[PAGE {st.session_state.get('web_src')}]\n"
                   f"{st.session_state['web_text'][:12000]}")
            stream_reply(agent, q, extra_context=ctx)


def _email():
    from integrations.email_send import send_email

    st.caption("Send an email via SMTP. Configure in .env.")

    with st.form("email_form"):
        to = st.text_input("To", placeholder="someone@example.com")
        subject = st.text_input("Subject")
        body = st.text_area("Body", height=180)

        if st.form_submit_button("Send", type="primary"):
            if not to or not subject:
                st.error("To and Subject are required.")
            else:
                with st.spinner("Sending..."):
                    ok, msg = send_email(to, subject, body)
                (st.success if ok else st.error)(msg)
