"""Capability Selector - Intelligent tool/agent selection based on task requirements."""

import os
import re
from enum import Enum
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


class TaskType(Enum):
    """Task type classification for capability selection."""
    GENERAL = "general"  # General purpose / chat
    ANALYSIS = "analysis"  # Reverse engineering, static analysis
    EXECUTION = "execution"  # Code execution, script running
    DOCUMENTATION = "documentation"  # Documentation, explanation
    CODE_GENERATION = "code_generation"  # Generate code snippets
    SEARCH = "search"  # Information retrieval
    BUILD = "build"  # Build projects/dependencies
    TEST = "test"  # Running tests
    SECURITY = "security"  # Security scanning, vulnerability assessment
    OPTIMIZATION = "optimization"  # Performance/quality improvements
    IMAGE_GENERATION = "image_generation"  # Generate images
    SPEECH_SYNTHESIS = "speech_synthesis"  # Text-to-speech


@dataclass
class CapabilitySpec:
    """Specification of a capability with preferences."""
    name: str
    description: str
    supported: bool
    speed_rank: int  # 0 = slowest, higher = faster
    accuracy_rank: int  # 0 = least accurate, higher = more accurate
    cost_factor: float  # Per-operation cost (lower = cheaper)
    requires_api_key: bool = False
    requires_installation: bool = False
    supported_os: List[str] = None  # ["windows", "linux", "macos"]
    alternatives: List[str] = None  # Fallback options
    #: Environment variables that satisfy this capability's key
    #: requirement. Without them the selector could not tell that, say,
    #: Claude needs ANTHROPIC_API_KEY and not just *some* key.
    api_key_env: List[str] = None
    #: Broad family: "llm", "speech", "image", "security", "reverse".
    #: Used to keep a speech model from being picked for a code task.
    kind: str = "llm"


class CapabilitySelector:
    """Intelligent selector for tools, API providers, and agents."""

    #: "generate an image of …" style requests.
    _IMAGE_RE = re.compile(
        r"\b(generate|create|draw|paint|render|make)\b[^.]{0,30}"
        r"\b(image|picture|illustration|artwork|logo|poster|avatar)\b")
    #: "speak this aloud" style requests.
    _SPEECH_RE = re.compile(
        r"\b(speak|say|say it|read aloud|voice|narrat\w*|tts|text[- ]to[- ]speech)\b")

    # Default database of capabilities
    _CAPABILITIES: Dict[str, CapabilitySpec] = {
        # LLM Providers
        "gpt-4o": CapabilitySpec(
            name="GPT-4o", description="OpenAI flagship model (high quality, expensive)",
            supported=True, speed_rank=1, accuracy_rank=3,
            cost_factor=1.0, requires_api_key=True,
            api_key_env=["OPENAI_API_KEY"]
        ),
        "gpt-4o-mini": CapabilitySpec(
            name="GPT-4o Mini", description="Fast, cheap OpenAI model",
            supported=True, speed_rank=3, accuracy_rank=2,
            cost_factor=0.5, requires_api_key=True,
            api_key_env=["OPENAI_API_KEY"]
        ),
        "gemini-2.5-flash": CapabilitySpec(
            name="Gemini 2.5 Flash", description="Google Gemini long-context workhorse",
            supported=True, speed_rank=4, accuracy_rank=3,
            cost_factor=0.4, requires_api_key=True,
            api_key_env=["GEMINI_API_KEY", "GOOGLE_API_KEY"]
        ),
        "claude-3-5-sonnet-20240620": CapabilitySpec(
            name="Claude Sonnet", description="Anthropic balanced model (fast, accurate)",
            supported=True, speed_rank=4, accuracy_rank=3,
            cost_factor=0.6, requires_api_key=True,
            api_key_env=["ANTHROPIC_API_KEY"]
        ),
        "grok-2": CapabilitySpec(
            name="Grok-2", description="xAI fast model",
            supported=True, speed_rank=5, accuracy_rank=2,
            cost_factor=0.3, requires_api_key=True,
            api_key_env=["XAI_API_KEY"]
        ),
        "gpt-35-turbo": CapabilitySpec(
            name="GPT-3.5 Turbo", description="Fast cheap fallback",
            supported=True, speed_rank=6, accuracy_rank=1,
            cost_factor=0.1, requires_api_key=True,
            api_key_env=["OPENAI_API_KEY"]
        ),
        # Mia never uses a local/offline model: vision, speech and
        # transcription all go through a cloud API.

        # Text-to-Speech
        "edge-tts": CapabilitySpec(
            name="Edge-TTS", description="Browser-based TTS (free)",
            supported=True, speed_rank=4, accuracy_rank=3,
            cost_factor=0.0, requires_installation=False
        ,
            kind="speech"),
        "google-tts": CapabilitySpec(
            name="Google TTS", description="API-based TTS",
            supported=True, speed_rank=2, accuracy_rank=3,
            cost_factor=0.05, requires_api_key=True
        ,
            kind="speech"),

        # Image Generation
        "pollinations": CapabilitySpec(
            name="Pollinations", description="Free online image generator",
            supported=True, speed_rank=3, accuracy_rank=2,
            cost_factor=0.0, requires_installation=False,
            alternatives=["perchance", "huggingface"]
        ,
            kind="image"),
        "dall-e-3": CapabilitySpec(
            name="DALL-E 3", description="OpenAI image generation (high quality)",
            supported=True, speed_rank=1, accuracy_rank=3,
            cost_factor=0.3, requires_api_key=True
        ,
            kind="image"),
        "flux": CapabilitySpec(
            name="Flux", description="Fast stable diffusion (via Together API)",
            supported=True, speed_rank=2, accuracy_rank=3,
            cost_factor=0.15, requires_api_key=True
        ,
            kind="image"),

        # Reverse Engineering Tools
        "rea": CapabilitySpec(
            name="REA", description="Reverse Engineer Anything (CLI-based)",
            supported=True, speed_rank=0, accuracy_rank=3,
            cost_factor=0.05, requires_installation=True,
            supported_os=["windows", "linux", "macos"]
        ,
            kind="reverse"),
        "leanrea": CapabilitySpec(
            name="LeanREA", description="Ultra-lightweight REA (8KB, direct CLI)",
            supported=True, speed_rank=5, accuracy_rank=2,
            cost_factor=0.01, requires_installation=True,
            supported_os=["windows", "linux", "macos"]
        ,
            kind="reverse"),

        # Security
        "gptsecurity": CapabilitySpec(
            name="Security LLM", description="Specialized security model",
            supported=True, speed_rank=3, accuracy_rank=4,
            cost_factor=0.2, requires_api_key=True,
            api_key_env=["OPENAI_API_KEY"]
        ,
            kind="security"),
        "snyk-scan": CapabilitySpec(
            name="Snyk Scanner", description="Security vulnerability scanner",
            supported=True, speed_rank=1, accuracy_rank=3,
            cost_factor=0.0, requires_installation=True
        ,
            kind="security"),
        "bandit": CapabilitySpec(
            name="Bandit", description="Python security linter",
            supported=True, speed_rank=5, accuracy_rank=2,
            cost_factor=0.0, requires_installation=True,
            supported_os=["windows", "linux", "macos"]
        ,
            kind="security"),

        # Video/Transcription
        "groq-whisper": CapabilitySpec(
            name="Groq Whisper", description="Fast speech recognition via Groq API",
            supported=True, speed_rank=5, accuracy_rank=4,
            cost_factor=0.01, requires_api_key=True
        ,
            kind="speech"),
    }

    # Task-to-capability mappings (what to use for each task type)
    _TASK_CAPABILITIES: Dict[TaskType, List[Tuple[str, float]]] = {
        TaskType.GENERAL: [
            ("gpt-4o", 1.0),
            ("gemini-2.5-flash", 0.95),
            ("claude-3-5-sonnet-20240620", 0.9),
            ("grok-2", 0.8),
            ("gpt-35-turbo", 0.5),
        ],
        TaskType.ANALYSIS: [
            ("gemini-2.5-flash", 1.0),
            ("claude-3-5-sonnet-20240620", 0.9),
            ("gpt-4o", 0.85),
            ("rea", 0.7),
        ],
        TaskType.DOCUMENTATION: [
            ("claude-3-5-sonnet-20240620", 1.0),
            ("gemini-2.5-flash", 0.95),
            ("gpt-4o", 0.9),
            ("gpt-4o-mini", 0.7),
        ],
        TaskType.CODE_GENERATION: [
            ("claude-3-5-sonnet-20240620", 1.0),
            ("gemini-2.5-flash", 0.95),
            ("gpt-4o", 0.9),
            ("gpt-4o-mini", 0.7),
        ],
        TaskType.EXECUTION: [
            ("gpt-4o", 1.0),
            ("gemini-2.5-flash", 0.95),
            ("gpt-4o-mini", 0.9),
            ("grok-2", 0.8),
            ("gpt-35-turbo", 0.6),
        ],
        TaskType.SECURITY: [
            ("gptsecurity", 1.0),
            ("gemini-2.5-flash", 0.95),
            ("claude-3-5-sonnet-20240620", 0.9),
            ("gpt-4o-mini", 0.6),
        ],
        TaskType.IMAGE_GENERATION: [
            ("dall-e-3", 1.0),
            ("flux", 0.8),
            ("pollinations", 0.7),
        ],
        TaskType.SPEECH_SYNTHESIS: [
            ("google-tts", 1.0),
            ("edge-tts", 0.8),
        ],
    }

    #: Capability families that make sense per task type.
    _TASK_KINDS: Dict[TaskType, tuple] = {
        TaskType.GENERAL: ("llm",),
        TaskType.ANALYSIS: ("llm", "reverse", "vision"),
        TaskType.DOCUMENTATION: ("llm",),
        TaskType.CODE_GENERATION: ("llm",),
        TaskType.EXECUTION: ("llm",),
        TaskType.SEARCH: ("llm",),
        TaskType.BUILD: ("llm",),
        TaskType.TEST: ("llm",),
        TaskType.OPTIMIZATION: ("llm",),
        TaskType.SECURITY: ("llm", "security", "reverse"),
        TaskType.IMAGE_GENERATION: ("image",),
        TaskType.SPEECH_SYNTHESIS: ("speech",),
    }

    @classmethod
    def detect_task_type(cls, description: str) -> TaskType:
        """Detect task type from description string."""
        desc = description.lower()
        if any(k in desc for k in ["security", "vulnerability", "malware", "scan", "hacker"]):
            return TaskType.SECURITY
        if any(k in desc for k in ["analyze", "analyse", "reverse", "binary", "decompile",
                                   "disassemble", "ghidra", "ida"]):
            return TaskType.ANALYSIS
        if any(k in desc for k in ["build", "install", "setup", "package"]):
            return TaskType.BUILD
        if any(k in desc for k in ["test", "unittest", "pytest"]):
            return TaskType.TEST
        if any(k in desc for k in ["optimize", "improve", "refactor", "fast"]):
            return TaskType.OPTIMIZATION
        if any(k in desc for k in ["explain", "documentation", "docs", "readme"]):
            return TaskType.DOCUMENTATION
        if any(k in desc for k in ["generate image", "image generation", "illustration"]):
            return TaskType.IMAGE_GENERATION
        if cls._IMAGE_RE.search(desc):
            return TaskType.IMAGE_GENERATION
        if cls._SPEECH_RE.search(desc):
            return TaskType.SPEECH_SYNTHESIS
        if any(k in desc for k in ["search", "research", "find out", "look up"]):
            return TaskType.SEARCH
        if any(k in desc for k in ["code", "function", "script", "class"]):
            return TaskType.CODE_GENERATION
        return TaskType.GENERAL

    @classmethod
    def select_best_tool(
        cls,
        caps: Optional[List[str]] = None,
        task_type: Optional[TaskType] = None,
        description: Optional[str] = None,
        context: Optional[Dict] = None
    ) -> Optional[CapabilitySpec]:
        """
        Select best capability based on requirements.

        Args:
            caps: List of capability names to consider (None = all)
            task_type: Explicit task type for selection
            description: Natural language description (auto-detects task type)
            context: Additional context (budget, speed vs quality preferences)

        Returns: Best CapabilitySpec or None
        """
        # Filter by requested capabilities
        if caps:
            filtered = {k: v for k, v in cls._CAPABILITIES.items() if k in caps}
        else:
            filtered = cls._CAPABILITIES

        # Detect task type if not provided
        if task_type is None and description:
            task_type = cls.detect_task_type(description)
        if task_type is None:
            task_type = TaskType.GENERAL

        # Get preferred capabilities for this task type
        task_prefs = cls._TASK_CAPABILITIES.get(task_type, [])

        # Create a set of preferred capability keys for this task
        preferred_keys = {name.lower() for name, _ in task_prefs}

        # Which family of tools makes sense for this task? Without this
        # a speech model could win a "scan for malware" request simply
        # because it had the highest speed rank.
        wanted_kinds = cls._TASK_KINDS.get(task_type)
        if wanted_kinds:
            kind_filtered = {k: v for k, v in filtered.items()
                             if v.kind in wanted_kinds}
            # The filter is a hard one.  When nothing of the wanted
            # family is left - a code task on a machine without any
            # model key - the answer is "nothing fits", not a speech
            # engine that happens to be installed.
            filtered = kind_filtered

        # Score each capability
        scored: List[Tuple[CapabilitySpec, float]] = []
        budget_factor = context.get("budget", 1.0) if context else 1.0  # 1.0 = no budget constraint
        explicit = context.get("explicit", False) if context else False

        for cap_key, cap_spec in filtered.items():
            # Skip if not supported
            if not cap_spec.supported:
                continue

            # Skip if requires API key but none configured
            if cap_spec.requires_api_key:
                # Check the key this capability actually needs; using a
                # generic "any key present" test made unrelated LLM
                # capabilities look available.
                api_key_vars = cap_spec.api_key_env or [
                    "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GROQ_API_KEY",
                    "GEMINI_API_KEY", "GOOGLE_API_KEY", "XAI_API_KEY",
                ]
                if not any(os.environ.get(var, "").strip() for var in api_key_vars):
                    continue

            # Skip if requires installation but not found
            # NOTE: the budget used below is per capability. The old code
            # halved a *shared* accumulator inside the loop, so the
            # effective budget drifted with the iteration order.
            cap_budget = budget_factor
            if cap_spec.requires_installation:
                # Look for installation directory
                found = False
                # Check if rea is installed (common paths)
                if cap_spec.name.lower() in ["rea", "leanrea"]:
                    if any(p.exists() for p in [Path("/usr/local/bin/rea"), Path("/opt/rea"), Path.home() / ".rea"]):
                        found = True
                    # Check npm packages
                    try:
                        import subprocess
                        result = subprocess.run(["npm", "list", "-g", "rea-cli"], capture_output=True)
                        if result.returncode == 0:
                            found = True
                    except Exception:
                        pass
                # Check for bandit
                elif cap_spec.name.lower() == "bandit":
                    try:
                        import subprocess
                        result = subprocess.run(["bandit", "--version"], capture_output=True)
                        if result.returncode == 0:
                            found = True
                    except Exception:
                        pass
                if not found:
                    # Not installed — less attractive, without mutating
                    # the shared budget.
                    cap_budget = cap_budget * 0.5

            # Calculate score
            score = 0.0

            # Preference from task mapping - huge bonus for preferred capabilities
            is_preferred = cap_key in preferred_keys
            for cap_name, weight in task_prefs:
                if cap_key == cap_name.lower():
                    score += weight * 10.0  # +5 to 10.0 preference (massive boost)
                    break

            # Heavy penalty for non-preferred capabilities for specific tasks
            if task_prefs and not is_preferred:
                score -= 10.0  # Strongly prefer task-specific capabilities

            # Speed: faster is better. The old code added speed_rank/10
            # and subtracted speed_rank*0.1, which cancelled out exactly
            # and made the term a no-op.
            if cap_spec.speed_rank > -1:
                score += cap_spec.speed_rank * 0.1

            # Accuracy preference (higher values weights more)
            score += cap_spec.accuracy_rank * 0.15

            # Cost factor (cheaper = better)
            score -= cap_spec.cost_factor * 0.5

            # Budget constraint
            if cap_spec.cost_factor > cap_budget:
                score -= 2.0  # Penalty for too expensive

            scored.append((cap_spec, score))

        if not scored:
            return None

        # Sort by score descending
        scored.sort(key=lambda x: x[1], reverse=True)

        # Select based on context
        if context and context.get("force_first", False):
            # Return first match if quoting capability explicitly
            return scored[0][0]

        if context and context.get("budget_sensitive", False):
            # Pick cheapest from top candidates
            top = [s for s in scored[:3] if s[0].cost_factor <= budget_factor]
            if not top:
                top = scored[:3]
            return top[0][0]

        # Default: return highest scoring
        return scored[0][0]

    @classmethod
    def get_available_providers(cls) -> List[str]:
        """List all available capability names."""
        return list(cls._CAPABILITIES.keys())

    @classmethod
    def get_capability(cls, name: str) -> Optional[CapabilitySpec]:
        """Get capability spec by name."""
        for cap in cls._CAPABILITIES.values():
            if cap.name.lower() == name.lower():
                return cap
        return None

    @classmethod
    def list_suitable_for_task(cls, task_description: str) -> List[str]:
        """Get list of capability names suitable for task description."""
        cap = cls.select_best_tool(description=task_description, context={"budget_sensitive": True})
        if cap:
            return [cap.name, *(cap.alternatives or [])]
        return []

    @classmethod
    def get_benchmark_results(cls) -> Dict[str, dict]:
        """Get benchmark comparison data (from LeanREA inspiration)."""
        return {
            "rea": {
                "size_mb": 25,
                "tools_count": 207,
                "setup_kb": 23500,
                "tokens_400k": 400.7,
                "cost_400k": 1.60,
            },
            "leanrea": {
                "size_kb": 8,
                "tools_count": 0,  # Uses Bash directly
                "setup_kb": 8000,
                "tokens_400k": 34.5,
                "cost_400k": 0.09,
                "speed_benefit": "+38%",
                "cost_benefit": "-35%",
            }
        }


def get_capability_selector() -> CapabilitySelector:
    """Get global capability selector instance (singleton)."""
    return CapabilitySelector()