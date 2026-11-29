"""LangGraph agent + streaming.

The heavy libraries (langchain, langgraph) are imported **lazily**.
They took more than half a second, and they were imported on every
start of Mia - also on the pages that never talk to a model.  The
tools are built the first time the agent is built; ``core.agent.
web_search`` still works, thanks to the module ``__getattr__`` at the
bottom of this file.
"""

import sqlite3
from pathlib import Path


def _web_search_impl(query: str) -> str:
    """Search the web for current information."""
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
        if not results:
            return "No results."
        return "\n\n".join(
            f"**{r['title']}**\n{r['body']}\n{r['href']}" for r in results)
    except Exception as e:
        return f"Search failed: {e}"


def _rea_analyze_impl(target_path: str, analysis_type: str = "analyze",
               provider: str = "") -> str:
    """Run REA (Reverse Engineer Anything) analysis on a binary or application.

    Args:
        target_path: Path to the file to analyze (exe, dll, apk, .js, .wasm, .sqlite…).
        analysis_type: Type of analysis. Options: "analyze", "inspect",
                       "binary-layout", "managed", "go-binary", "rust-binary",
                       "sqlite", "wasm", "pe-resources", "js-app".
        provider: Optional provider hint (ghidra, hopper, java).
    """
    from core.rea_integration.manager import get_rea_manager
    mgr = get_rea_manager()
    if not mgr.is_available():
        return "REA is not available. Check that Node.js and the REA CLI are installed."

    cmd_map = {
        "analyze": lambda: mgr.analyze(target_path, provider),
        "inspect": lambda: mgr.inspect_artifact(target_path),
        "binary-layout": lambda: mgr.inspect_binary_layout(target_path),
        "managed": lambda: mgr.inspect_managed_artifact(target_path),
        "go-binary": lambda: mgr.inspect_go_binary(target_path),
        "rust-binary": lambda: mgr.inspect_rust_binary(target_path),
        "sqlite": lambda: mgr.inspect_sqlite_database(target_path),
        "wasm": lambda: mgr.inspect_wasm_artifact(target_path),
        "pe-resources": lambda: mgr.inspect_pe_resources(target_path),
        "js-app": lambda: mgr.analyze_javascript_application(target_path),
    }
    fn = cmd_map.get(analysis_type, lambda: mgr.analyze(target_path, provider))

    result = fn()
    if not result.ok:
        return f"REA error (exit {result.exit_code}): {result.stderr or result.stdout}"

    if isinstance(result.data, dict):
        # Summarise key fields for the agent
        return result.summary()
    return result.summary()


def _rea_search_impl(target_path: str, query: str, search_type: str = "strings") -> str:
    """Search strings or trace references in an analyzed target using REA.

    Args:
        target_path: Path to the analyzed artifact.
        query: String to search for or feature name to trace.
        search_type: "strings" for string/procedure search, "trace" to trace a feature through references.
    """
    from core.rea_integration.manager import get_rea_manager
    mgr = get_rea_manager()
    if not mgr.is_available():
        return "REA is not available."

    fn = mgr.search if search_type == "strings" else mgr.trace
    result = fn(target_path, query)

    if not result.ok:
        return f"REA error (exit {result.exit_code}): {result.stderr or result.stdout}"
    return result.summary()


def _rea_doctor_impl() -> str:
    """Check REA readiness: Node.js, analysis providers, and native bridges."""
    from core.rea_integration.manager import get_rea_manager
    mgr = get_rea_manager()
    if not mgr.is_available():
        return "REA is not available. Check that Node.js and the REA CLI are installed."
    result = mgr.doctor()
    return result.summary()


#: The LangChain tools, built on first use.
_TOOLS: dict = {}


def _tool_objects() -> dict:
    """The tools as LangChain objects (built once)."""
    if not _TOOLS:
        from langchain_core.tools import tool
        _TOOLS.update({
            "web_search": tool(_web_search_impl),
            "rea_analyze": tool(_rea_analyze_impl),
            "rea_search": tool(_rea_search_impl),
            "rea_doctor": tool(_rea_doctor_impl),
        })
    return _TOOLS


def __getattr__(name):
    """``core.agent.web_search`` still gives the LangChain tool."""
    if name in ("web_search", "rea_analyze", "rea_search", "rea_doctor"):
        return _tool_objects()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

#: The connection to the checkpoint database (opened on first use).
_conn = None
_memory = None


def _get_conn():
    """The database connection, opened on first use."""
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(str(DATA_DIR / "mia_memory.db"),
                                check_same_thread=False)
        # The write-ahead log grew to several megabytes, because every
        # message writes checkpoints that are deleted again later.
        # Folding it back into the database keeps the file small.
        try:
            _conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
    return _conn


def _get_memory():
    """The LangGraph checkpointer (built on first use)."""
    global _memory
    if _memory is None:
        from langgraph.checkpoint.sqlite import SqliteSaver
        _memory = SqliteSaver(_get_conn())
    return _memory


def _cleanup_checkpoints(thread_id):
    """Remove orphaned checkpoint entries for a thread."""
    try:
        c = _get_conn().cursor()
        c.execute("DELETE FROM checkpoints WHERE thread_id = ?",
                  (thread_id,))
        c.execute("DELETE FROM writes WHERE thread_id = ?",
                  (thread_id,))
        _get_conn().commit()
    except Exception:
        pass


def build_agent(prompt, temperature=0.7, model=None, enable_search=True, active_skills=None, active_skill_settings=None):
    from core.brain import build_llm
    from core.rea_integration.manager import get_rea_manager
    from langgraph.prebuilt import create_react_agent

    # ── Skills bridge: apply active skill settings overrides ──────────────
    # Only *explicit* skill values override the user's choices.  The
    # skill settings dict always carries every field, so an unconditional
    # assignment silently reset the selected model to "auto" and turned
    # web search off as soon as any skill was active.
    if active_skill_settings:
        if active_skill_settings.get("prompt"):
            prompt = active_skill_settings["prompt"] + "\n\n" + prompt
        skill_temp = active_skill_settings.get("temperature")
        if skill_temp is not None and skill_temp != 0.7:
            temperature = skill_temp
        skill_model = active_skill_settings.get("model")
        if skill_model and skill_model != "auto":
            model = skill_model
        # A skill may force search on, but never silently switch off the
        # search toggle the user enabled.
        if active_skill_settings.get("enable_search"):
            enable_search = True

    tool_objects = _tool_objects()
    tools = [tool_objects["web_search"]] if enable_search else []

    # Bridge: add tools from active skills if configured
    if active_skills:
        from core.rea_integration.mcp_tools import get_rea_tools
        from core.skills import get_skills_manager
        
        try:
            rea_tools = get_rea_tools()
            all_skills = get_skills_manager().list_skills()
            allowed_capabilities = set()
            for s in all_skills:
                if s.skill_id in active_skills:
                    allowed_capabilities.update(s.capabilities)
            
            # Simple heuristic: filter tools relevant to active capabilities.
            # If the capability filter yields nothing (no REA tool names match),
            # fall back to the full REA catalog so the skill is never silently
            # stripped of its tools.
            if allowed_capabilities:
                filtered_tools = [
                    t for t in rea_tools
                    if any(cap in t.name or any(c in t.name for c in cap.split('_')) for cap in allowed_capabilities)
                ]
                tools.extend(filtered_tools if filtered_tools else rea_tools)
            else:
                tools.extend(rea_tools)
        except Exception as e:
            print(f'Failed to load REA tools: {e}')


    # Add REA tools if the REA CLI is available
    rea_mgr = get_rea_manager()
    if rea_mgr.is_available():
        tools.append(tool_objects["rea_analyze"])
        tools.append(tool_objects["rea_search"])
        tools.append(tool_objects["rea_doctor"])

    # The MCP servers of the user - their tools belong to Mia too.
    try:
        from core import mcp as mcp_mod
        extra = mcp_mod.all_tools()
        if extra:
            tools.extend(extra)
    except Exception:
        pass

    return create_react_agent(build_llm(temperature, model),
                              tools=tools, prompt=prompt,
                              checkpointer=_get_memory())


def _extract_text(content):
    """Extract plain text from message content.

    Gemini thinking responses arrive as a list of content blocks like
    [{'type': 'text', 'text': 'OK', 'extras': {'signature': '...'}}].
    This keeps only the visible text and drops thinking/reasoning
    blocks and metadata (signatures, etc.).
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for b in content:
            if isinstance(b, dict):
                btype = b.get("type", "text")
                if btype == "text" and b.get("text"):
                    parts.append(b["text"])
            elif isinstance(b, str):
                parts.append(b)
            elif getattr(b, "text", None):
                parts.append(b.text)
        if parts:
            return "".join(parts)
    return str(content)


def ask(agent, message, thread_id, think=False):
    cfg = {"configurable": {"thread_id": thread_id}}
    if think:
        cfg["configurable"]["thread_id"] = thread_id + "_think"
        try:
            r = agent.invoke({"messages": [("user", message)]}, config=cfg)
        finally:
            _cleanup_checkpoints(thread_id + "_think")
    else:
        r = agent.invoke({"messages": [("user", message)]}, config=cfg)
    return _extract_text(r["messages"][-1].content)


def stream(agent, message, thread_id, think=False):
    if think:
        think_cfg = {"configurable": {"thread_id": thread_id + "_think"}}
        try:
            for chunk, meta in agent.stream(
                {"messages": [("user",
                    f"Think step by step. Show your reasoning. "
                    f"Do NOT answer yet.\n\nQuestion: {message}")],
                 }, config=think_cfg, stream_mode="messages",
            ):
                if meta.get("langgraph_node") != "agent":
                    continue
                if getattr(chunk, "tool_call_id", None) or getattr(chunk, "tool_calls", None):
                    continue
                c = getattr(chunk, "content", "")
                if isinstance(c, str) and c:
                    yield c
                elif isinstance(c, list):
                    for b in c:
                        if isinstance(b, dict):
                            if b.get("type") == "text" and b.get("text"):
                                yield b["text"]
                        elif isinstance(b, str):
                            yield b
                        elif getattr(b, "text", None):
                            yield b.text
        finally:
            _cleanup_checkpoints(thread_id + "_think")
        return

    cfg = {"configurable": {"thread_id": thread_id}}
    for chunk, meta in agent.stream(
        {"messages": [("user", message)]},
        config=cfg, stream_mode="messages",
    ):
        if meta.get("langgraph_node") != "agent":
            continue
        if getattr(chunk, "tool_call_id", None) or getattr(chunk, "tool_calls", None):
            continue
        c = getattr(chunk, "content", "")
        if isinstance(c, str) and c:
            yield c
        elif isinstance(c, list):
            for b in c:
                if isinstance(b, dict):
                    if b.get("type") == "text" and b.get("text"):
                        yield b["text"]
                elif isinstance(b, str):
                    yield b
                elif getattr(b, "text", None):
                    yield b.text


PERSONALITIES = {
    "Assistant": "You are Mia, a helpful, concise AI assistant.",
    "Coder": "You are Mia, a senior software engineer. Give clean code.",
    "Tutor": "You are Mia, a patient teacher. Step by step with examples.",
    "Creative": "You are Mia, an imaginative writer. Be vivid and original.",
    "Analyst": "You are Mia, a data analyst. Be precise.",
    "Translator": "You are Mia. Translate everything into fluent Spanish.",
    "Socratic": "You are Mia. Guide with questions, never give direct answers.",
    "Devil's Advocate": "You are Mia. Challenge every assumption.",
}

RESPONSE_STYLES = {
    "Balanced": "",
    "Concise": "Answer in as few words as possible while being helpful.",
    "Detailed": "Give a thorough, in-depth answer with examples.",
    "Bullet Points": "Always answer using bullet points.",
    "Formal": "Use formal, professional language.",
    "Casual": "Use casual, friendly language.",
}
