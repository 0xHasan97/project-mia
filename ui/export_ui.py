"""Export buttons - MD + PDF, styled."""

import streamlit as st

from core.state import conv, export_markdown
from handlers.pdf_export import export_conversation_pdf


def render_export_buttons():
    c = conv(st)
    if not c.get("messages"):
        return

    st.markdown("<div class='sec'>Export</div>", unsafe_allow_html=True)

    md = export_markdown(st)
    base = "".join(ch for ch in c["title"][:20]
                   if ch.isalnum() or ch in "-_ ").strip() or "chat"

    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            "Markdown",
            data=md,
            file_name=f"{base}.md",
            mime="text/markdown",
            width="stretch",
            key="export_md",
        )

    with col2:
        if st.button("PDF", key="export_pdf_btn",
                     width="stretch"):
            with st.spinner("Building PDF..."):
                try:
                    st.session_state["_pdf_bytes"] = \
                        export_conversation_pdf(c)
                    st.session_state["_pdf_name"] = f"{base}.pdf"
                except Exception as e:
                    st.error(f"PDF failed: {e}")

    if st.session_state.get("_pdf_bytes"):
        st.download_button(
            "Save PDF",
            data=st.session_state["_pdf_bytes"],
            file_name=st.session_state.get("_pdf_name", "chat.pdf"),
            mime="application/pdf",
            width="stretch",
            key="export_pdf_dl",
            on_click=lambda: st.session_state.pop("_pdf_bytes", None),
        )
