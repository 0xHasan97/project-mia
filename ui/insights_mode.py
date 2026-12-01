"""📊 Insights - the numbers of what Mia really did.

Every reply is measured (see :mod:`core.insights`).  This page shows
what came out of it: how long the answers took, which model answered,
how much was written and where the time went.
"""

import streamlit as st

from core import insights as insights_mod


def _fmt(seconds: float) -> str:
    if seconds < 1:
        return f"{seconds * 1000:.0f} ms"
    if seconds < 60:
        return f"{seconds:.1f} s"
    return f"{seconds / 60:.1f} min"


def _bars(recent) -> str:
    """The reply times as bars of HTML.

    ``st.bar_chart`` builds a whole data frame for it - that took
    longer than everything else on the page.  The bars are drawn with
    plain HTML, which is instant.
    """
    times = [float(r.get("seconds") or 0.0) for r in recent]
    longest = max(times) or 1.0
    rows = []
    for r, secs in zip(recent, times):
        width = max(2, int(secs / longest * 100))
        label = (r.get("t", "") or "")[-8:].replace("T", " ")
        # The label comes from a file - it must not be able to bring
        # HTML into the page.
        label = (label.replace("&", "&amp;").replace("<", "&lt;")
                 .replace(">", "&gt;"))
        color = "#f87171" if r.get("error") else "#60a5fa"
        rows.append(
            f'<div style="display:flex;align-items:center;gap:8px;'
            f'margin:2px 0;font-size:0.72rem;color:var(--muted-fg,'
            f'#9ca3af);">'
            f'<span style="width:74px;text-align:right;">{label}</span>'
            f'<span style="flex:1;background:rgba(255,255,255,0.06);'
            f'border-radius:4px;height:14px;">'
            f'<span style="display:block;width:{width}%;height:14px;'
            f'background:{color};border-radius:4px;"></span></span>'
            f'<span style="width:62px;">{_fmt(secs)}</span>'
            f'</div>')
    return ('<div style="margin:6px 0 12px 0;">' + "".join(rows) + "</div>")


def render():
    st.markdown("### 📊 Insights")
    st.caption("What Mia did, measured. The history is saved in "
               "`data/insights.jsonl` and survives a restart.")

    data = insights_mod.summary(limit=1000)

    if not data["total"]:
        st.info("No replies yet. Ask Mia something and come back - every "
                "answer is measured.")
        _side_stats()
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Replies", f"{data['total']:,}")
    c2.metric("Average", _fmt(data["avg"]))
    c3.metric("Fastest", _fmt(data["fastest"]))
    c4.metric("Slowest", _fmt(data["slowest"]))

    if data["errors"]:
        st.warning(f"⚠️ {data['errors']} of {data['total']} replies failed.")

    st.divider()

    # ---- the times of the last replies ------------------------------
    st.markdown("#### ⏱️ The last replies")
    recent = [r for r in data["recent"]][::-1]
    if recent:
        st.markdown(_bars(recent), unsafe_allow_html=True)
    else:
        st.caption("No replies to show yet.")

    # ---- the models --------------------------------------------------
    if data["models"]:
        st.markdown("#### 🤖 The models")
        rows = []
        for name, info in sorted(data["models"].items(),
                                 key=lambda kv: -kv[1]["seconds"]):
            rows.append({
                "Model": name,
                "Replies": info["count"],
                "Total": _fmt(info["seconds"]),
                "Average": _fmt(info["avg"]),
            })
        st.dataframe(rows, width="stretch", hide_index=True)

    # ---- the last replies in detail ----------------------------------
    st.markdown("#### 🧾 The last answers")
    for r in recent[:12]:
        secs = float(r.get("seconds") or 0.0)
        model = r.get("model") or "?"
        chars = int(r.get("chars") or 0)
        if r.get("error"):
            # A model that did not answer is a normal thing - it is
            # shown as a line, not as a red alarm in the face of the
            # user.
            st.caption(f"↩️ {_fmt(secs)} · {model} · did not answer "
                       f"({str(r.get('error'))[:90]})")
        else:
            st.caption(f"✅ {_fmt(secs)} · {model} · {chars:,} characters "
                       f"· {r.get('t', '')}")

    st.divider()
    _side_stats()

    c1, c2 = st.columns(2)
    with c2:
        if st.button("🧹 Clear the history", width="stretch"):
            insights_mod.clear()
            st.rerun()


def _side_stats():
    """The other things Mia keeps."""
    st.markdown("#### 🗂️ What Mia knows")
    from core import memory as memory_mod
    from core import state as state_mod
    from core import config as config_mod

    mem = memory_mod.load()
    facts = mem.get("facts", [])
    chats = state_mod._get(state_mod._ss(st), "conversations", {})
    messages = sum(len(c.get("messages", [])) for c in chats.values()
                   if isinstance(c, dict))
    providers = config_mod.active_providers()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Facts remembered", len(facts))
    c2.metric("Chats", len(chats))
    c3.metric("Messages", messages)
    c4.metric("Providers", len(providers))

    if facts:
        st.caption("Remembered: " + " · ".join(
            (f.get("text", "") if isinstance(f, dict) else str(f))[:60]
            for f in facts[:8]))
