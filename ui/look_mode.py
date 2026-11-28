"""Mia's look - the page where the 3D models live.

Every model is a folder in ``models/avatars`` with the model and the
textures it needs.  The page shows a big preview of the selected model
(the user can turn it with the mouse), lists every model in the library
and can add a model from the computer.
"""

from __future__ import annotations

import hashlib

import streamlit as st

from ui import avatar as avatar_mod
from ui import model_library


def _canvas_id(model_id: str) -> str:
    """A canvas id that changes with the model.

    A new id makes a new canvas, so the scene really loads the model
    that was chosen instead of the one before it.
    """
    digest = hashlib.md5((model_id or "none").encode("utf-8")).hexdigest()[:8]
    return f"mia-look-canvas-{digest}"


def _selected(models: list[dict]) -> dict | None:
    """The model the preview shows."""
    wanted = st.session_state.get("look_preview_id", "")
    if wanted:
        for entry in models:
            if entry["id"] == wanted:
                return entry
    current = avatar_mod.current_model()
    return current or (models[0] if models else None)


def _gallery(models: list[dict], current_id: str) -> None:
    """The list of every model in the library."""
    st.markdown("### The library")
    st.caption(
        "Every model is a folder in `models/avatars` that carries the "
        "model and its textures. **Preview** shows it, **Wear** lets "
        "Mia use it.")

    if not models:
        st.info("No models yet - upload one below.")
        return

    columns = st.columns(4)
    for index, entry in enumerate(models):
        with columns[index % 4]:
            with st.container(border=True):
                worn = entry["id"] == current_id
                title = f"{'✅ ' if worn else ''}{entry['label']}"
                st.markdown(f"**{title}**")
                st.caption(f"{entry['kind'].upper()} · {entry['id']}")
                left, right = st.columns(2)
                with left:
                    if st.button("👁 Preview", key=f"look_prev_{entry['id']}",
                                 width="stretch",
                                 help="Show this model in the preview"):
                        st.session_state["look_preview_id"] = entry["id"]
                        st.rerun()
                with right:
                    if st.button("👗 Wear", key=f"look_wear_{entry['id']}",
                                 width="stretch", disabled=worn,
                                 help="Let Mia wear this model"):
                        model_library.set_avatar_model(entry["id"])
                        st.session_state["look_preview_id"] = entry["id"]
                        st.rerun()


def _upload(models: list[dict]) -> None:
    """Add a model from the computer and remove the ones you added."""
    with st.expander("📤 Add a 3D model from your PC", expanded=False):
        st.caption(
            "An MMD model (.pmx) needs its textures as well - select the "
            ".pmx **and** the texture files together. A .vrm or .glb file "
            "contains everything.")
        # The key of the uploader changes after every upload - the files
        # of a widget cannot be cleared from the session state.
        upload_round = st.session_state.get("look_upload_round", 0)
        files = st.file_uploader(
            "Model files", type=model_library.ACCEPT,
            accept_multiple_files=True, key=f"look_upload_{upload_round}")
        label = st.text_input("Name for the model (optional)", "",
                              key="look_upload_name",
                              placeholder="e.g. My Avatar")
        if st.button("⬆️ Upload and wear it", type="primary",
                     disabled=not files, key="look_upload_go"):
            payload = [(f.name, f.getvalue()) for f in files]
            entry, detail = model_library.save_upload(payload, label)
            if entry is None:
                st.error(detail)
            else:
                model_library.set_avatar_model(entry["id"])
                st.session_state["look_preview_id"] = entry["id"]
                st.session_state["look_notice"] = (
                    f"Mia now looks like: {entry['label']}"
                    + (f" ({detail})" if detail else ""))
                # an empty uploader, so a second click cannot store a
                # second copy of the same model
                st.session_state["look_upload_round"] = upload_round + 1
                st.rerun()

    custom = [m for m in models if m.get("uploaded")]
    if custom:
        st.markdown("---")
        st.caption("Models you added:")
        for entry in custom:
            left, right = st.columns([4, 1])
            with left:
                st.write(f"🧸 {entry['label']}")
            with right:
                if st.button("Remove", key=f"look_del_{entry['id']}",
                             help="Remove this model"):
                    model_library.delete_model(entry["id"])
                    st.session_state["look_notice"] = (
                        f"Removed: {entry['label']}")
                    st.rerun()


def render() -> None:
    """Render the "Mia's look" page."""
    st.subheader("👤 Mia's look")
    models = avatar_mod.list_models()
    current = avatar_mod.current_model()
    current_id = current["id"] if current else ""

    notice = st.session_state.pop("look_notice", None)
    if notice:
        st.success(notice)

    entry = _selected(models)
    if entry:
        st.markdown("### Preview")
        st.html(
            avatar_mod.preview_payload(
                entry.get("url", ""), entry.get("kind", ""),
                _canvas_id(entry["id"]), entry.get("label", "Mia")),
            unsafe_allow_javascript=True)
        st.caption(
            "Drag the model to turn her, scroll to zoom in and out.")
        if current_id != entry["id"]:
            if st.button("👗 Let Mia wear this model", type="primary",
                         key="look_wear_selected"):
                model_library.set_avatar_model(entry["id"])
                st.session_state["look_notice"] = (
                    f"Mia now looks like: {entry['label']}")
                st.rerun()
        else:
            st.success(f"Mia is wearing **{entry['label']}** right now.")
    else:
        st.info("No model is loaded - the built-in character is shown.")

    _gallery(models, current_id)
    _upload(models)
