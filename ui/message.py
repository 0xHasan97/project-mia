"""Message rendering with actions."""

import base64
import html as html_lib
import re

import streamlit as st
from core import state as state_mod

#: A fenced block that Mia wrote for the viewer:
#: ```` ```artifact ... ``` ````
_ARTIFACT_RE = re.compile(r"```artifact[^\n]*\n(.*?)```", re.S)


def escape(text: str) -> str:
    """Make a text safe for a block of HTML.

    What Mia writes is put into the page as HTML (the think panel).
    An answer that contains a tag would otherwise be able to run
    code in the browser of the user.
    """
    return html_lib.escape(text or "", quote=True)


def artifacts_of(text: str) -> list:
    """The artifacts of an answer."""
    return [m.group(1) for m in _ARTIFACT_RE.finditer(text or "")]


def copy_html(text: str, token: str) -> str:
    """The HTML for the copy button (a button + its own click handler).

    The copy has to happen *inside* the click handler in the browser:
    the Clipboard API needs a user gesture, and a Streamlit button
    click spends that gesture on the rerun.  So the button itself is
    plain HTML with its own ``onclick`` handler; the payload is base64
    encoded because Streamlit drops a ``<script>`` whose body contains
    an HTML-like ``<tag`` sequence.

    Note: the JavaScript must not contain ``<`` at all - Streamlit's
    sanitizer removes any script that looks like it opens a tag.
    """
    b64 = base64.b64encode((text or "").encode("utf-8")).decode("ascii")
    return (
        f'<button id="mia-copy-btn-{token}" title="Copy" '
        'class="mia-mini-btn" data-testid="stIconMaterial" '
        'aria-label="Copy">content_copy</button>'
        '<script>'
        '(function(){'
        'var id="mia-copy-btn-' + token + '";'
        'var data="' + b64 + '";'
        'function bind(){'
        'var b=document.getElementById(id);'
        'if(!b){setTimeout(bind,50);return;}'
        'b.onclick=function(ev){'
        'if(ev){ev.preventDefault();ev.stopPropagation();}'
        'try{'
        'var bytes=Uint8Array.from(atob(data),function(c){return c.charCodeAt(0);});'
        'var txt=new TextDecoder().decode(bytes);'
        'var ta=document.createElement("textarea");'
        'ta.value=txt;ta.setAttribute("readonly","");'
        'ta.style.position="fixed";ta.style.top="0";ta.style.left="0";'
        'ta.style.opacity="0";'
        'document.body.appendChild(ta);ta.focus();ta.select();'
        'try{document.execCommand("copy");}catch(e){}'
        'document.body.removeChild(ta);'
        'if(navigator.clipboard&&navigator.clipboard.writeText){'
        'try{navigator.clipboard.writeText(txt);}catch(e){}'
        '}'
        'var old=b.getAttribute("title");'
        'b.setAttribute("title","Copied");'
        'setTimeout(function(){b.setAttribute("title",old||"Copy");},1200);'
        '}catch(e){}'
        '};'
        '}'
        'bind();'
        '})();'
        '</script>')


def copy_to_clipboard(text: str, token: str) -> None:
    """Put ``text`` on the browser clipboard."""
    st.html(copy_html(text, token), unsafe_allow_javascript=True)


def render_all(agent):
    c = state_mod.conv(st)
    for i, m in enumerate(c["messages"]):
        _render_one(agent, i, m)


#: The small icon buttons under a message.  ``Material Symbols`` is the
#: font that Mia already ships, so the icons work without a network.
#: (``st.button(icon=...)`` renders a ``stIconMaterial`` span - the
#: local font draws the ligature.)
def _icon_button(icon: str, key: str, help_text: str, active=False):
    """A tiny icon-only button."""
    return st.button("", icon=f":material/{icon}:", key=key,
                     help=help_text, width="content",
                     type="primary" if active else "secondary")


def _actions_row(agent, index, m):
    """The row of small icons under a message.

    An answer of Mia gets: read aloud, copy, like, dislike, share and
    regenerate - the same set and the same look as the chat of Kimi.
    A message of the user keeps the edit and the delete.
    """
    role = m["role"]
    vote = m.get("vote", "")

    if role == "assistant":
        if _icon_button("volume_up", f"sp_{index}", "Read this aloud"):
            _speak(m["text"])
            st.rerun()
        copy_to_clipboard(m["text"], f"msg{index}")
        if _icon_button("thumb_up", f"up_{index}", "Good answer",
                        active=vote == "up"):
            _vote(index, "up" if vote != "up" else "")
            st.rerun()
        if _icon_button("thumb_down", f"dn_{index}", "Bad answer",
                        active=vote == "down"):
            _vote(index, "down" if vote != "down" else "")
            st.rerun()
        if _icon_button("share", f"sh_{index}", "Share the answer"):
            _share(m["text"])
            st.rerun()
        if agent is not None and _icon_button("refresh", f"rt_{index}",
                                              "Answer again"):
            _regen(agent, index)
            st.rerun()
    else:
        if _icon_button("edit", f"ed_{index}", "Edit"):
            st.session_state[f"_editing_{index}"] = True
            st.rerun()
        if _icon_button("delete", f"dl_{index}", "Delete"):
            state_mod.delete_msg(st, index)
            st.rerun()


def _vote(index: int, vote: str):
    """Remember whether the answer was good or bad."""
    try:
        c = state_mod.conv(st)
        msgs = c["messages"]
        if 0 <= index < len(msgs):
            msgs[index]["vote"] = vote
            state_mod.save_all(st)
    except Exception:
        pass


def _share(text: str):
    """Put the answer on the clipboard, so it can be pasted anywhere."""
    try:
        copy_to_clipboard(text, f"share{abs(hash(text)) % 100000}")
        st.toast("The answer is on the clipboard - paste it anywhere.")
    except Exception:
        pass


def _render_one(agent, index, m):
    role = m["role"]
    if role == "think":
        with st.expander("🧠 Thinking", expanded=False):
            st.markdown(f'<div class="think-panel">{escape(m["text"])}</div>',
                        unsafe_allow_html=True)
        return
    avatar = "🧑" if role == "user" else "🤖"
    with st.chat_message(role, avatar=avatar):
        st.markdown(m["text"])
        # Which model answered, and how long it took.  The router picks
        # the model, so it should be visible.
        meta = m.get("meta") or {}
        if role == "assistant" and meta:
            bits = []
            if meta.get("model"):
                bits.append(str(meta["model"]))
            try:
                if meta.get("seconds"):
                    bits.append(f"{float(meta['seconds']):.1f} s")
            except (TypeError, ValueError):
                pass
            if bits:
                st.markdown(
                    '<div class="mia-answer-meta">'
                    + " &middot; ".join(bits) + "</div>",
                    unsafe_allow_html=True)
        # Where the answer came from - the files and the old chats
        # that Mia used.
        srcs = (m.get("meta") or {}).get("sources") or []
        if srcs:
            lines = []
            for s in srcs:
                title = str(s.get("title") or s.get("source") or "")
                kind = "chat" if s.get("kind") == "chat" else "file"
                icon = "💬" if kind == "chat" else "📄"
                lines.append(
                    f'<li><span class="mia-src-n">[{s.get("n", "?")}]</span> '
                    f'{icon} {title}</li>')
            st.markdown('<ul class="mia-sources">' + "".join(lines) + "</ul>",
                        unsafe_allow_html=True)
        # An artifact - a little program or a page that Mia wrote.  It
        # runs right here, in a box under the answer.
        for i, art in enumerate(artifacts_of(m["text"])):
            with st.expander(f"🧩 Artifact {i + 1} — open it",
                             expanded=False):
                st.caption("The artifact runs in its own box. The code is "
                           "in the answer above.")
                st.components.html(art, height=420, scrolling=True)
    if role in ("user", "assistant"):
        # The row of small icons sits right under the message.  The key
        # has to carry the index - every message needs its own.
        with st.container(key=f"mia_actions_{role}_{index}"):
            _actions_row(agent, index, m)
        if st.session_state.get(f"_editing_{index}"):
            new_text = st.text_area("Edit", value=m["text"], key=f"_ea_{index}")
            c1, c2 = st.columns([1, 5])
            with c1:
                if st.button("Send", key=f"_es_{index}", type="primary"):
                    msgs = state_mod.conv(st)["messages"]
                    del msgs[index:]
                    st.session_state[f"_editing_{index}"] = False
                    from ui import chat as chat_mod
                    chat_mod.stream_reply(agent, new_text,
                                          think=st.session_state
                                          .get("toggle_think", False))
                    st.rerun()
            with c2:
                if st.button("Cancel", key=f"_ec_{index}"):
                    st.session_state[f"_editing_{index}"] = False
                    st.rerun()


def _speak(text: str):
    """Say an answer out loud (the Gemini voice of the settings)."""
    text = (text or "").strip()
    if not text:
        return
    try:
        from core.handlers import speak_text
        wav = speak_text(text)
    except Exception as e:  # noqa: BLE001
        st.error(f"Could not speak: {e}")
        return
    try:
        # The audio is played by the browser through a small player.
        import base64
        b64 = base64.b64encode(wav).decode("ascii")
        st.html(
            f'<audio id="mia-speak" controls autoplay '
            f'style="width:100%;margin:0.4rem 0;">'
            f'<source src="data:audio/wav;base64,{b64}" type="audio/wav">'
            f'</audio>', unsafe_allow_html=True)
    except Exception as e:  # noqa: BLE001
        st.error(f"Could not play the audio: {e}")


def _regen(agent, index):
    msgs = state_mod.conv(st)["messages"]
    user_msg = None
    for j in range(index - 1, -1, -1):
        if msgs[j]["role"] == "user":
            user_msg = msgs[j]["text"]; break
    del msgs[index:]
    if user_msg:
        from ui import chat as chat_mod
        chat_mod.stream_reply(agent, user_msg, skip_add_user=True)
