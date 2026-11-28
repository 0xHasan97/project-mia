"""Chat list with search, rename, pin, delete. Compact icon buttons."""

import streamlit as st

from core.state import (
    delete_conv, search_convs, rename_conv, toggle_pin, new_conv,
)


def render_chat_list():
    if not st.session_state.get("conversations"):
        return

    st.markdown("<div class='sec'>Chats</div>", unsafe_allow_html=True)

    query = st.text_input(
        "Search chats",
        value=st.session_state.get("conv_search", ""),
        placeholder="Search chats...",
        label_visibility="collapsed",
        key="conv_search_input",
    )
    st.session_state.conv_search = query

    conversations = search_convs(st, query)

    if not conversations:
        st.caption("No matches.")
        return

    # The chats are saved on the disk, so they are still there after a
    # restart.  A way to get rid of all of them at once.
    total = len(st.session_state.get("conversations", {}))
    if total > 3:
        with st.expander(f"🗂️ {total} saved chats", expanded=False):
            st.caption("Your chats are saved in `data/conversations.json`.")
            if st.button("🧹 Delete all chats", width="stretch",
                         key="delete_all_chats"):
                for cid in list(st.session_state.get("conversations", {})):
                    delete_conv(st, cid)
                st.rerun()

    for cid, c in conversations:
        _render_row(cid, c)


def _render_row(cid, c):
    is_active = cid == st.session_state.current_conv
    is_pinned = c.get("pinned", False)
    is_renaming = st.session_state.get("renaming_cid") == cid

    if is_renaming:
        new_name = st.text_input(
            "Rename",
            value=c["title"],
            key=f"rename_{cid}",
            label_visibility="collapsed",
        )
        r1, r2 = st.columns(2)
        with r1:
            if st.button("Save", key=f"rsave_{cid}",
                         type="primary", width="stretch"):
                rename_conv(st, cid, new_name)
                st.session_state.renaming_cid = None
                st.rerun()
        with r2:
            if st.button("Cancel", key=f"rcancel_{cid}",
                         width="stretch"):
                st.session_state.renaming_cid = None
                st.rerun()
        return

    # Row: [title button] [pin] [rename] [delete]
    marker = "*  " if is_active else "   "
    pin_mark = "\U0001F4CC " if is_pinned else ""
    title = c["title"][:20] + ("..." if len(c["title"]) > 20 else "")
    display = f"{marker}{pin_mark}{title}"

    c1, c2, c3, c4 = st.columns([8, 1, 1, 1])

    with c1:
        if st.button(display, key=f"cv_{cid}", width="stretch"):
            if not is_active:
                st.session_state.current_conv = cid
                st.rerun()

    with c2:
        if st.button("\U0001F4CC" if not is_pinned else "\U0001F4CD",
                     key=f"pin_{cid}",
                     width="stretch",
                     help="Unpin" if is_pinned else "Pin to the top"):
            toggle_pin(st, cid)
            st.rerun()

    with c3:
        if st.button("✏️", key=f"ren_{cid}",
                     width="stretch",
                     help="Rename"):
            st.session_state.renaming_cid = cid
            st.rerun()

    with c4:
        if st.button("\U0001F5D1️", key=f"del_{cid}",
                     width="stretch",
                     help="Delete"):
            delete_conv(st, cid)
            st.rerun()
