"""Message rendering with actions."""

import base64
import json

import streamlit as st
from core import state as state_mod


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
        'style="background:transparent;border:1px solid rgba(128,128,128,.35);'
        'border-radius:0.5rem;cursor:pointer;font-size:0.95rem;'
        'padding:0.15rem 0.5rem;color:inherit;line-height:1.2;">📋</button>'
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


def _render_one(agent, index, m):
    role = m["role"]
    if role == "think":
        with st.expander("🧠 Thinking", expanded=False):
            st.markdown(f'<div class="think-panel">{m["text"]}</div>',
                        unsafe_allow_html=True)
        return
    avatar = "🧑" if role == "user" else "🤖"
    with st.chat_message(role, avatar=avatar):
        st.markdown(m["text"])
    if role in ("user", "assistant"):
        cols = st.columns([1, 1, 1, 1, 8])
        with cols[0]:
            copy_to_clipboard(m["text"], f"msg{index}")
        with cols[1]:
            if role == "user":
                if st.button("✏️", key=f"ed_{index}", help="Edit"):
                    st.session_state[f"_editing_{index}"] = True
                    st.rerun()
            else:
                if agent is not None and st.button("🔄", key=f"rt_{index}",
                                                   help="Regenerate"):
                    _regen(agent, index); st.rerun()
        with cols[2]:
            if st.button("🗑️", key=f"dl_{index}", help="Delete"):
                state_mod.delete_msg(st, index); st.rerun()
        with cols[3]:
            if role == "assistant" and st.button("🔊", key=f"sp_{index}",
                                                  help="Read this aloud"):
                _speak(m["text"])
                st.rerun()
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
        # Gemini's free tier speaks only a few times a day.  Puter has
        # a voice as well - it runs in the browser, so it needs the
        # page that is open.
        url = _speak_with_puter(text)
        if url:
            st.html(
                f'<audio id="mia-speak" controls autoplay '
                f'style="width:100%;margin:0.4rem 0;" '
                f'src="{url}"></audio>', unsafe_allow_html=True)
            st.caption("The voice of Puter (Gemini could not: "
                       f"{str(e)[:80]}).")
            return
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


def _speak_with_puter(text: str, timeout: int = 45) -> str:
    """The voice of Puter, as a fallback - empty when it does not work."""
    try:
        from core import puter
        data = puter.browser_call("txt2speech",
                                   {"text": text[:2900]}, timeout=timeout)
        url = (data or {}).get("dataUrl") or ""
        return url if url.startswith("data:audio") else ""
    except Exception:
        return ""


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
