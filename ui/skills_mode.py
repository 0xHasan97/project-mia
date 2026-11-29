"""Skills mode — manage agent skills (ECC-inspired)."""

import streamlit as st
from pathlib import Path
import json

from core.skills import (
    get_skills_manager, Skill, SkillCategory, SkillLevel, AgentSettings,
    get_default_settings, resolve_category, resolve_level,
)


SKILLS_DIR = Path.home() / ".mia" / "skills"


def _dirs():
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)


def _skill_to_json(skill: Skill) -> str:
    """Convert skill to JSON string for editing."""
    return json.dumps(skill.to_dict(), indent=2, ensure_ascii=False)


def _create_skill_template() -> Skill:
    """Create a blank skill template."""
    return Skill(
        skill_id="new_skill",
        name="New Skill",
        version="1.0.0",
        author="user",
        category=SkillCategory.AUTOMATION,
        level=SkillLevel.BEGINNER,
        description="Custom skill description",
        icon="🤖",
        tagline="Custom skill",
        quick_start="Run this skill",
        extension="*.custom",
        settings=AgentSettings.default_settings(),
    )


def render_skills_mode(agent=None):
    """Render the skills management UI."""
    st.header("🧠 Skills")
    _dirs()

    mgr = get_skills_manager()

    # The activation dialog used to be reachable only through the
    # \skills command in the chat - offer it here as well.
    if st.button("🧰 Activate skills for this chat", width="stretch",
                 key="open_skills_dialog",
                 help="Pick the skills that should shape Mia's answers"):
        st.session_state["_open_skills_dialog"] = True
        st.rerun()

    with st.expander("➕ Create New Skill", expanded=False):
        with st.form("new_skill", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                name = st.text_input("Name", placeholder="My Custom Skill")
            with c2:
                icon = st.text_input("Icon", value="🤖", max_chars=4)

            c3, c4 = st.columns(2)
            with c3:
                category = st.selectbox(
                    "Category",
                    [c.value for c in SkillCategory],
                    format_func=lambda x: x.title(),
                )
            with c4:
                level = st.selectbox(
                    "Level",
                    [l.value for l in SkillLevel],
                    format_func=lambda x: x.title(),
                )

            desc = st.text_area("Description", placeholder="What does this skill do?")
            quick_start = st.text_input("Quick start", placeholder="One-line usage example")
            tagline = st.text_input("Tagline", placeholder="Short catchy description")
            extension = st.text_input("File extension", value="*.custom")

            if st.form_submit_button("Create", type="primary") and name.strip():
                skill = Skill(
                    skill_id=name.strip().lower().replace(" ", "_"),
                    name=name.strip(),
                    version="1.0.0",
                    author="user",
                    category=SkillCategory(category),
                    level=SkillLevel(level),
                    description=desc.strip() or "Custom skill",
                    icon=icon.strip() or "🤖",
                    tagline=tagline.strip() or "Custom skill",
                    quick_start=quick_start.strip() or "Run this skill",
                    extension=extension.strip() or "*.custom",
                    settings=AgentSettings.default_settings(),
                )
                mgr.register(skill)
                mgr.save_skill_to_file(skill)
                st.success(f"Created skill: {skill.name}")
                st.rerun()

    st.divider()

    # List all skills
    skills = mgr.list_skills()
    if not skills:
        st.info("No skills found. Create one above!")
        return

    # ---- find a skill ------------------------------------------------
    # Every skill used to get an expander with three buttons - 160
    # widgets for one page, and the slowest page in Mia.  Now the list
    # is plain text and only the skill that is picked gets widgets.
    query = st.text_input("🔎 Look for a skill",
                           placeholder="name, id, what it does…",
                           key="skills_find").strip().lower()

    def _hay(skill):
        return " ".join([skill.name or "", skill.skill_id or "",
                         skill.description or "", skill.tagline or "",
                         skill.category.value if skill.category else ""]).lower()

    shown = [s for s in skills if not query or query in _hay(s)]
    st.caption(f"{len(shown)} of {len(skills)} skills")

    if shown:
        rows = ["| Skill | ID | Group | What it does |",
                "|---|---|---|---|"]
        for skill in sorted(shown,
                            key=lambda s: (s.category.value, s.name.lower())):
            desc = (skill.description or "").replace("|", "/")[:90]
            rows.append(f"| {skill.icon} {skill.name} | `{skill.skill_id}` | "
                        f"{skill.category.value.title()} | {desc} |")
        st.markdown("\n".join(rows))

    if not shown:
        st.info("No skill matches that.")
        return

    by_id = {s.skill_id: s for s in shown}
    picked = st.selectbox(
        "🛠️  Work on a skill", list(by_id),
        format_func=lambda sid: f"{by_id[sid].icon}  {by_id[sid].name}",
        key="skills_pick")

    # Group by category for display
    from collections import defaultdict
    by_category = defaultdict(list)
    for skill in skills:
        by_category[skill.category].append(skill)

    for category, cat_skills in sorted(by_category.items(), key=lambda x: x[0].value):
        st.subheader(f"{category.value.title()} ({len(cat_skills)})")
        for skill in cat_skills:
            if skill.skill_id != picked:
                # only the chosen skill gets its buttons and its editor
                continue
            with st.expander(f"{skill.icon}  {skill.name}  (`{skill.skill_id}`)"):
                # Skill info
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.caption(f"**ID:** `{skill.skill_id}` | **Version:** {skill.version} | **Level:** {skill.level.value}")
                    st.caption(f"**Author:** {skill.author}")
                    st.write(skill.description)
                    if skill.tagline:
                        st.caption(f"*{skill.tagline}*")
                    if skill.capabilities:
                        st.caption(f"**Capabilities:** {', '.join(skill.capabilities)}")
                    if skill.prerequisites:
                        st.caption(f"**Prerequisites:** {', '.join(skill.prerequisites)}")
                    if skill.dependencies:
                        st.caption(f"**Dependencies:** {', '.join(skill.dependencies)}")
                    if skill.integration_points:
                        st.caption(f"**Integrations:** {', '.join(skill.integration_points)}")
                    st.caption(f"**Quick start:** {skill.quick_start}")
                    if skill.examples:
                        st.caption("**Examples:**")
                        for ex in skill.examples:
                            st.caption(f"  • {ex}")

                with col2:
                    # Quick action buttons
                    if st.button("✏️ Edit JSON", key=f"edit_{skill.skill_id}", width="stretch"):
                        st.session_state[f"editing_{skill.skill_id}"] = True
                        st.rerun()

                    if st.button("📋 Copy Settings", key=f"copy_{skill.skill_id}", width="stretch"):
                        st.session_state[f"copied_settings_{skill.skill_id}"] = skill.settings.to_dict()
                        st.success("Settings copied!")

                    if st.button("🗑️ Delete", key=f"del_{skill.skill_id}", width="stretch", type="secondary"):
                        if skill.author == "Mia":
                            st.warning("System skills cannot be deleted.")
                        else:
                            mgr.unregister(skill.skill_id)
                            # Also remove file
                            skill_file = SKILLS_DIR / f"{skill.skill_id}.json"
                            if skill_file.exists():
                                skill_file.unlink()
                            st.success(f"Deleted {skill.name}")
                            st.rerun()

                # Edit mode
                if st.session_state.get(f"editing_{skill.skill_id}", False):
                    st.divider()
                    st.caption("Editing JSON (advanced)")
                    json_text = st.text_area(
                        "Skill JSON",
                        value=_skill_to_json(skill),
                        height=400,
                        key=f"json_{skill.skill_id}",
                        label_visibility="collapsed"
                    )
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("💾 Save", key=f"save_{skill.skill_id}", type="primary"):
                            try:
                                data = json.loads(json_text)
                                # Reconstruct skill from JSON
                                new_skill = Skill(
                                    skill_id=data["skill_id"],
                                    name=data["name"],
                                    version=data.get("version", "1.0.0"),
                                    author=data.get("author", "user"),
                                    category=resolve_category(data.get("category", "AUTOMATION")),
                                    level=resolve_level(data.get("level", "INTERMEDIATE")),
                                    description=data.get("description", ""),
                                    long_description=data.get("long_description", ""),
                                    icon=data.get("icon", "🤖"),
                                    tagline=data.get("tagline", ""),
                                    extension=data.get("extension", ""),
                                    settings=AgentSettings(
                                        prompt=data.get("settings", {}).get("prompt", "You are a helpful assistant."),
                                        temperature=data.get("settings", {}).get("temperature", 0.7),
                                        model=data.get("settings", {}).get("model", "auto"),
                                        max_tokens=data.get("settings", {}).get("max_tokens", 4096),
                                        enable_search=data.get("settings", {}).get("enable_search", False),
                                        enable_memory=data.get("settings", {}).get("enable_memory", True),
                                        enable_vision=data.get("settings", {}).get("enable_vision", False),
                                        enable_tools=data.get("settings", {}).get("enable_tools", True),
                                        response_style=data.get("settings", {}).get("response_style", "helpful"),
                                        personality=data.get("settings", {}).get("personality", "neutral"),
                                    ),
                                    capabilities=data.get("capabilities", []),
                                    prerequisites=data.get("prerequisites", []),
                                    dependencies=data.get("dependencies", []),
                                    integration_points=data.get("integration_points", []),
                                    quick_start=data.get("quick_start", ""),
                                    full_usage=data.get("full_usage", ""),
                                    examples=data.get("examples", []),
                                    estimated_cost=data.get("estimated_cost", 0.0),
                                    estimated_time_minutes=data.get("estimated_time_minutes", 10.0),
                                    success_rate=data.get("success_rate", 1.0),
                                )
                                mgr.unregister(skill.skill_id)
                                mgr.register(new_skill)
                                mgr.save_skill_to_file(new_skill)
                                st.session_state.pop(f"editing_{skill.skill_id}", None)
                                st.success("Skill updated!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Invalid JSON: {e}")
                    with c2:
                        if st.button("❌ Cancel", key=f"cancel_{skill.skill_id}"):
                            st.session_state.pop(f"editing_{skill.skill_id}", None)
                            st.rerun()

                # Show settings
                with st.expander("🎛️ Agent Settings Override"):
                    settings_dict = skill.settings.to_dict()
                    for k, v in settings_dict.items():
                        st.caption(f"**{k}:** {v}")

    # Export/Import
    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        if st.button("📤 Export All Skills", width="stretch"):
            export_path = mgr.export_json()
            st.success(f"Exported to: {export_path}")
        # The same skills as a file that can be sent to somebody else.
        try:
            from core.skills import export_skills_json
            st.download_button("⬇️ Download the skills",
                               export_skills_json(),
                               file_name="mia-skills.json",
                               mime="application/json",
                               key="dl_skills")
        except Exception:
            pass
    with c2:
        uploaded = st.file_uploader("📥 Import Skills JSON", type=["json"], key="import_skills")
        if uploaded:
            try:
                data = json.load(uploaded)
                if "skills" in data:
                    imported = 0
                    for skill_data in data["skills"]:
                        try:
                            skill = Skill(
                                skill_id=skill_data["skill_id"],
                                name=skill_data["name"],
                                version=skill_data.get("version", "1.0.0"),
                                author=skill_data.get("author", "user"),
                                category=resolve_category(skill_data.get("category", "AUTOMATION")),
                                level=resolve_level(skill_data.get("level", "INTERMEDIATE")),
                                description=skill_data.get("description", ""),
                                long_description=skill_data.get("long_description", ""),
                                icon=skill_data.get("icon", "🤖"),
                                tagline=skill_data.get("tagline", ""),
                                extension=skill_data.get("extension", ""),
                                settings=AgentSettings(
                                    prompt=skill_data.get("settings", {}).get("prompt", "You are a helpful assistant."),
                                    temperature=skill_data.get("settings", {}).get("temperature", 0.7),
                                    model=skill_data.get("settings", {}).get("model", "auto"),
                                    max_tokens=skill_data.get("settings", {}).get("max_tokens", 4096),
                                    enable_search=skill_data.get("settings", {}).get("enable_search", False),
                                    enable_memory=skill_data.get("settings", {}).get("enable_memory", True),
                                    enable_vision=skill_data.get("settings", {}).get("enable_vision", False),
                                    enable_tools=skill_data.get("settings", {}).get("enable_tools", True),
                                    response_style=skill_data.get("settings", {}).get("response_style", "helpful"),
                                    personality=skill_data.get("settings", {}).get("personality", "neutral"),
                                ),
                                capabilities=skill_data.get("capabilities", []),
                                prerequisites=skill_data.get("prerequisites", []),
                                dependencies=skill_data.get("dependencies", []),
                                integration_points=skill_data.get("integration_points", []),
                                quick_start=skill_data.get("quick_start", ""),
                                full_usage=skill_data.get("full_usage", ""),
                                examples=skill_data.get("examples", []),
                                estimated_cost=skill_data.get("estimated_cost", 0.0),
                                estimated_time_minutes=skill_data.get("estimated_time_minutes", 10.0),
                                success_rate=skill_data.get("success_rate", 1.0),
                            )
                            mgr.register(skill)
                            mgr.save_skill_to_file(skill)
                            imported += 1
                        except Exception as e:
                            st.warning(f"Failed to import {skill_data.get('skill_id', '?')}: {e}")
                    st.success(f"Imported {imported} skills!")
                    st.rerun()
            except Exception as e:
                st.error(f"Invalid file: {e}")