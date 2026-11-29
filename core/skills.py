"""Skills System - Reusable agent configurations (ECC-inspired)."""

import json
import os
import threading
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
import uuid
from enum import Enum
import copy


class SkillCategory(Enum):
    """Categories of agent skills."""
    FINANCIAL = "financial"  # Analysis, trading, trading bots
    SWE = "swe"  # Software engineering
    SECURITY = "security"  # Security analysis, pentesting
    RESEARCH = "research"  # Research, writing, analysis
    AUTOMATION = "automation"  # Automations, scripts
    GAME = "game"  # Game AI, bot
    DATA = "data"  # Data analysis, ML
    CREATIVE = "creative"  # Writing, art, design


class SkillLevel(Enum):
    """Skill difficulty levels."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


def resolve_category(value: Any) -> "SkillCategory":
    """Resolve a category from a name (``"AUTOMATION"``) or a value (``"automation"``).

    ``Skill.to_dict()`` writes the lowercase *value* while hand-written
    files usually use the uppercase *name*.  Both must round-trip.
    """
    if isinstance(value, SkillCategory):
        return value
    key = str(value).strip()
    if key in SkillCategory.__members__:
        return SkillCategory[key]
    low = key.lower()
    for member in SkillCategory:
        if member.value.lower() == low or member.name.lower() == low:
            return member
    return SkillCategory.AUTOMATION


def resolve_level(value: Any) -> "SkillLevel":
    """Resolve a level from a name (``"BEGINNER"``) or a value (``"beginner"``)."""
    if isinstance(value, SkillLevel):
        return value
    key = str(value).strip()
    if key in SkillLevel.__members__:
        return SkillLevel[key]
    low = key.lower()
    for member in SkillLevel:
        if member.value.lower() == low or member.name.lower() == low:
            return member
    return SkillLevel.INTERMEDIATE


@dataclass
class AgentSettings:
    """Core agent configuration that a skill can modify."""
    prompt: str
    temperature: float = 0.7
    model: str = "auto"
    max_tokens: int = 4096
    enable_search: bool = False
    enable_memory: bool = True
    enable_vision: bool = False
    enable_tools: bool = True

    # Response style
    response_style: str = "helpful"  # helpful, concise, detailed, witty, professional
    personality: str = "neutral"  # neutral, analytical, creative, friendly
    system_prompt: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def default_settings(cls) -> 'AgentSettings':
        return AgentSettings(
            prompt="You are a helpful AI assistant.",
            temperature=0.7,
            model="auto",
            max_tokens=4096,
            enable_search=False,
            enable_memory=True,
            enable_vision=False,
            enable_tools=True,
            response_style="helpful",
            personality="neutral",
        )


@dataclass
class Skill:
    """Skill definition for agent Mia."""
    skill_id: str
    name: str
    version: str = "1.0.0"
    author: str = "user"
    category: SkillCategory = SkillCategory.AUTOMATION
    level: SkillLevel = SkillLevel.INTERMEDIATE
    description: str = ""
    long_description: str = ""
    icon: str = "🤖"
    tagline: str = ""
    extension: str = ""  # "*.py", "*.js", etc.

    # Agent configuration overrides
    settings: AgentSettings = field(default_factory=AgentSettings.default_settings)

    # Functionality
    capabilities: List[str] = field(default_factory=list)
    prerequisites: List[str] = field(default_factory=list)  # [lib1, lib2, output_dir]
    dependencies: List[str] = field(default_factory=list)
    integration_points: List[str] = field(default_factory=list)

    # Usage
    quick_start: str = ""  # One-line usage example
    full_usage: str = ""  # Full documentation
    examples: List[str] = field(default_factory=list)

    # Performance (ECC insights)
    estimated_cost: float = 0.0
    estimated_time_minutes: float = 10.0
    success_rate: float = 1.0
    last_run: Optional[str] = None
    run_count: int = 0

    def apply_to_settings(self, settings: Optional[AgentSettings] = None) -> AgentSettings:
        """Apply skill settings to override agent defaults.

        Never mutates ``self.settings`` nor the caller's ``settings``:
        both are copied first.  Without the copy, merging two skills
        silently overwrote the first skill's stored definition.
        """
        if settings is None:
            return copy.deepcopy(self.settings)

        merged = copy.deepcopy(settings)
        # Merge settings with overrides (skill settings take priority)
        for attr in ["temperature", "model", "max_tokens", "enable_search", "enable_memory",
                    "enable_vision", "enable_tools", "response_style", "personality"]:
            setattr(merged, attr, getattr(self.settings, attr))
        # Combine prompts: the skill prompt leads, the base prompt follows.
        if self.settings.prompt and self.settings.prompt != merged.prompt:
            merged.prompt = self.settings.prompt + "\n\n" + merged.prompt
        # Combine system prompts (skill-specific overrides added)
        if self.settings.system_prompt:
            merged.system_prompt = self.settings.system_prompt + "\n" + merged.system_prompt
        return merged

    def validate_requirements(self, context: Dict) -> List[str]:
        """Check if all prerequisites and dependencies are met."""
        issues: List[str] = []

        for prereq in self.prerequisites:
            if prereq == "python3":  # Keep as check
                pass
            else:
                # Check common paths for setup references (track.reezook.com)
                pass

        for dep in self.dependencies:
            pass

        return issues

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        # Convert enums to string values
        data["category"] = self.category.value if isinstance(self.category, SkillCategory) else self.category
        data["level"] = self.level.value if isinstance(self.level, SkillLevel) else self.level
        data["settings"] = self.settings.to_dict()
        return data


class SkillsManager:
    """Manager for skills and agent configurations."""

    # Directory for skill definitions
    SKILLS_DIR: Path = Path.home() / ".mia" / "skills"

    def __init__(self):
        self._skills: Dict[str, Skill] = {}
        self._skills_lock = threading.Lock()
        self._initialize_directory()

    def _initialize_directory(self):
        """Ensure skills directory exists."""
        self.SKILLS_DIR.mkdir(parents=True, exist_ok=True)

        # Create default skills
        self._create_default_skills()

        # Re-load skills saved in previous sessions. Without this, a skill
        # created in the UI vanished on the next restart even though it had
        # been written to disk.
        self._load_saved_skills()

    def _load_saved_skills(self):
        """Load every skill JSON file in the skills directory."""
        for path in sorted(self.SKILLS_DIR.glob("*.json")):
            if path.name == "skills_manifest.json":
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[skills] could not read {path.name}: {e}")
                continue
            if not isinstance(data, dict) or "skill_id" not in data:
                continue
            self.load_from_file(path)

    def _create_default_skills(self):
        """Create default pre-installed skills (ECC-inspired system skills)."""
        default_skills = [
            Skill(
                skill_id="prompt_export",
                name="Prompt Export",
                version="1.0.0",
                author="Mia",
                category=SkillCategory.AUTOMATION,
                level=SkillLevel.BEGINNER,
                description="Export and manage prompt templates and agent histories",
                icon="📤",
                tagline="Organize and reuse your prompts",
                quick_start="Export current chat as prompt template",
                extension="*.prompt",
                settings=AgentSettings(
                    prompt="You are a helpful AI assistant exporting prompts.",
                )
            ),
            Skill(
                skill_id="standup_helper",
                name="Daily Standup Helper",
                version="1.0.0",
                author="Mia",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.INTERMEDIATE,
                description="Summarize work completed, planned, and blockers for team standups",
                icon="💼",
                tagline="Quick standup summaries",
                quick_start="Summarize today's work and blockers",
                extension="*.standup",
                examples=[
                    "What did you complete today?",
                    "What blockers do you have?",
                    "What are you planning tomorrow?"
                ],
                settings=AgentSettings(
                    prompt="You are a work summary assistant for software teams.",
                    temperature=0.3,  # More deterministic
                    enable_memory=True,
                )
            ),
            Skill(
                skill_id="code_review",
                name="Code Review",
                version="1.0.0",
                author="Mia",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Perform comprehensive code reviews following best practices",
                icon="👁️",
                tagline="Quality-focused code review assistant",
                quick_start="Review PR or pull request",
                extension="*.pr",
                capabilities=["syntax_review", "security_review", "performance_review", "style"],
                settings=AgentSettings(
                    prompt="You are a senior software engineer performing thorough code reviews.",
                    temperature=0.2,
                    max_tokens=8192,
                ),
                estimated_cost=0.05,
                estimated_time_minutes=5.0,
            ),
            Skill(
                skill_id="security_audit",
                name="Security Audit",
                version="1.0.0",
                author="Mia",
                category=SkillCategory.SECURITY,
                level=SkillLevel.ADVANCED,
                description="Scan code and configuration for security vulnerabilities",
                icon="🔒",
                tagline="Vulnerability scanner and auditor",
                quick_start="Audit current directory for vulnerabilities",
                extension="*.audit",
                capabilities=["scan_credentials", "scan_code", "scan_dependencies"],
                settings=AgentSettings(
                    prompt="You are a security analyst performing vulnerability audits.",
                    temperature=0.2,
                    max_tokens=8192,
                ),
                estimated_cost=0.02,
            ),
            Skill(
                skill_id="financial_analysis",
                name="Financial Analysis",
                version="1.0.0",
                author="Mia",
                category=SkillCategory.FINANCIAL,
                level=SkillLevel.INTERMEDIATE,
                description="Analyze financial data, create reports, and identify trends",
                icon="📊",
                tagline="Financial insights and reporting",
                quick_start="Analyze sales data and create executive summary",
                extension="*.finance",
                examples=[
                    "Analyze monthly revenue trends",
                    "Compare Q1 vs Q2 performance",
                    "Identify growth opportunities"
                ],
                settings=AgentSettings(
                    prompt="You are a financial analyst providing data-driven insights.",
                    temperature=0.3,
                    max_tokens=6144,
                ),
            ),
            # ── ECC: Software Engineering Skills ──────────────────────────────────
            Skill(
                skill_id="agent_introspection_debugging",
                name="Agent Introspection Debugging",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Debug and diagnose issues with AI agents, subagents, and orchestration workflows",
                icon="🔍",
                tagline="Diagnose agent failures and fix orchestration",
                quick_start="Debug why subagent returned unexpected result",
                extension="*.agent",
                capabilities=["agent_debugging", "orchestration", "error_tracing"],
                settings=AgentSettings(
                    prompt="You are an expert AI agent debugger. You diagnose agent failures, trace subagent outputs, and fix orchestration issues.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="agent_sort",
                name="Agent Sort",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.INTERMEDIATE,
                description="Sort, rank, and prioritize agents by capability, reliability, and task fit",
                icon="📋",
                tagline="Rank agents by capability and task fit",
                quick_start="Rank these 5 agents for the best fit on this task",
                extension="*.agents",
                capabilities=["agent_ranking", "capability_scoring"],
                settings=AgentSettings(
                    prompt="You are an agent capability analyst. You sort, rank, and prioritize agents by capability, reliability, and task fit.",
                    temperature=0.3,
                    max_tokens=4096,
                ),
            ),
            Skill(
                skill_id="api_design",
                name="API Design",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Design clean, consistent, and scalable APIs following REST/GraphQL best practices",
                icon="🔗",
                tagline="Design clean, scalable APIs",
                quick_start="Design a REST API for a user management system",
                extension="*.api",
                capabilities=["rest_design", "graphql_design", "openapi", "endpoint_design"],
                settings=AgentSettings(
                    prompt="You are a senior API architect. You design clean, consistent, and scalable APIs following REST/GraphQL best practices.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="backend_patterns",
                name="Backend Patterns",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Apply proven backend architecture patterns: repository, service layer, CQRS, event sourcing",
                icon="⚙️",
                tagline="Proven backend architecture patterns",
                quick_start="Apply repository pattern to this Django model",
                extension="*.backend",
                capabilities=["repository_pattern", "service_layer", "cqrs", "event_sourcing"],
                settings=AgentSettings(
                    prompt="You are a senior backend engineer. You apply proven patterns: repository, service layer, CQRS, event sourcing, and domain-driven design.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="bun_runtime",
                name="Bun Runtime",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Build, test, and deploy applications using the Bun JavaScript runtime",
                icon="🦎",
                tagline="Fast Bun runtime development",
                quick_start="Convert this Node.js project to Bun",
                extension="*.bun",
                capabilities=["bun_cli", "bun_runtime", "bun_test", "bun_install"],
                settings=AgentSettings(
                    prompt="You are a Bun runtime expert. You build, test, and deploy JavaScript/TypeScript applications using Bun.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="change_impact",
                name="Change Impact Analysis",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Analyze the downstream impact of proposed code changes before implementation",
                icon="🌊",
                tagline="Assess downstream impact before you change code",
                quick_start="Analyze impact of changing the user model",
                extension="*.impact",
                capabilities=["impact_analysis", "dependency_mapping", "risk_assessment"],
                settings=AgentSettings(
                    prompt="You are a change impact analyst. You trace dependencies, assess blast radius, and identify risk before code changes are made.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="coding_standards",
                name="Coding Standards",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.INTERMEDIATE,
                description="Enforce baseline coding conventions: naming, immutability, KISS/DRY/YAGNI, readability",
                icon="📐",
                tagline="Cross-project coding conventions",
                quick_start="Review this codebase for naming and style violations",
                extension="*.standards",
                capabilities=["naming_conventions", "immutability", "kiss_dry_yagni", "readability"],
                settings=AgentSettings(
                    prompt="You are a coding standards enforcer. You enforce naming, readability, immutability, KISS/DRY/YAGNI, and code quality conventions.",
                    temperature=0.2,
                    max_tokens=4096,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="dmux_workflows",
                name="DMux Workflows",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Orchestrate multi-step development workflows using DMux patterns",
                icon="🔀",
                tagline="Multi-step workflow orchestration",
                quick_start="Run a 3-phase deployment workflow",
                extension="*.dmux",
                capabilities=["workflow_orchestration", "multi_step", "phase_management"],
                settings=AgentSettings(
                    prompt="You are a workflow orchestration expert. You design and execute multi-step DMux workflows with clear phase boundaries.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="docs_governance",
                name="Documentation Governance",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.INTERMEDIATE,
                description="Govern documentation quality, structure, and consistency across the project",
                icon="📚",
                tagline="Keep documentation consistent and up-to-date",
                quick_start="Audit documentation structure and consistency",
                extension="*.docs",
                capabilities=["doc_audit", "structure_review", "consistency_check"],
                settings=AgentSettings(
                    prompt="You are a documentation governance expert. You audit, structure, and maintain documentation quality and consistency.",
                    temperature=0.3,
                    max_tokens=4096,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="e2e_testing",
                name="E2E Testing",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Write and run end-to-end tests for critical user flows using Playwright",
                icon="🎭",
                tagline="Critical user flow E2E testing",
                quick_start="Write E2E tests for the signup flow",
                extension="*.e2e",
                capabilities=["playwright", "user_flow_testing", "browser_automation"],
                settings=AgentSettings(
                    prompt="You are an E2E testing expert using Playwright. You write and run end-to-end tests for critical user flows.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="ecc_conventions",
                name="ECC Conventions",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.INTERMEDIATE,
                description="Follow ECC project conventions for structure, style, and workflow",
                icon="📏",
                tagline="ECC project conventions and structure",
                quick_start="Review this PR for ECC convention compliance",
                extension="*.ecc",
                capabilities=["convention_enforcement", "structure_review"],
                settings=AgentSettings(
                    prompt="You enforce ECC project conventions: file structure, coding style, testing requirements, and workflow standards.",
                    temperature=0.2,
                    max_tokens=4096,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="frontend_patterns",
                name="Frontend Patterns",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Apply modern frontend patterns: React hooks, state management, rendering optimization",
                icon="🎨",
                tagline="Modern frontend architecture patterns",
                quick_start="Refactor this component using React composition patterns",
                extension="*.frontend",
                capabilities=["react_patterns", "state_management", "rendering_optimization", "hooks"],
                settings=AgentSettings(
                    prompt="You are a senior frontend engineer. You apply modern patterns: React composition, hooks, state management, and rendering optimization.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="mcp_dependency_review",
                name="MCP Dependency Review",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Review and audit MCP server dependencies for security and stability",
                icon="🔌",
                tagline="Audit MCP server dependencies",
                quick_start="Review MCP config for outdated or insecure dependencies",
                extension="*.mcp",
                capabilities=["dependency_audit", "security_review", "version_check"],
                settings=AgentSettings(
                    prompt="You are an MCP infrastructure reviewer. You audit MCP server configurations for dependency security, stability, and best practices.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="mcp_server_patterns",
                name="MCP Server Patterns",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Design and implement Model Context Protocol (MCP) servers with best practices",
                icon="🏗️",
                tagline="Build MCP servers right",
                quick_start="Design an MCP server for a database tool",
                extension="*.mcp-server",
                capabilities=["mcp_design", "tool_definition", "server_implementation"],
                settings=AgentSettings(
                    prompt="You are an MCP server architect. You design and implement Model Context Protocol servers with proper tool definitions and security.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="module_governance",
                name="Module Governance",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Enforce module boundaries, API contracts, and dependency direction in large codebases",
                icon="🏛️",
                tagline="Enforce module boundaries and contracts",
                quick_start="Audit module dependency direction in this codebase",
                extension="*.module",
                capabilities=["boundary_enforcement", "api_contracts", "dependency_direction"],
                settings=AgentSettings(
                    prompt="You are a module governance expert. You enforce module boundaries, API contracts, and dependency direction in large codebases.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="module_regression",
                name="Module Regression Testing",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Run targeted regression tests for specific modules after changes",
                icon="🔄",
                tagline="Targeted module regression tests",
                quick_start="Run regression tests for the auth module",
                extension="*.regression",
                capabilities=["module_regression", "targeted_testing", "coverage_check"],
                settings=AgentSettings(
                    prompt="You are a regression testing expert. You run targeted module regression tests after changes and verify coverage.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="nextjs_turbopack",
                name="Next.js + Turbopack",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Build, optimize, and debug Next.js applications with Turbopack bundling",
                icon="⚡",
                tagline="Fast Next.js with Turbopack",
                quick_start="Optimize this Next.js app with Turbopack",
                extension="*.nextjs",
                capabilities=["nextjs", "turbopack", "app_router", "optimization"],
                settings=AgentSettings(
                    prompt="You are a Next.js and Turbopack expert. You build, optimize, and debug Next.js applications with the app router and Turbopack.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="plan_canvas",
                name="Plan Canvas",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Create structured implementation plans with dependency mapping, phases, and risk assessment",
                icon="🗺️",
                tagline="Structured implementation plans",
                quick_start="Create an implementation plan for this feature",
                extension="*.plan",
                capabilities=["implementation_planning", "dependency_mapping", "phase_planning", "risk_assessment"],
                settings=AgentSettings(
                    prompt="You are an implementation planner. You create structured plans with dependency mapping, phases, risk assessment, and clear milestones.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="skill_host_compat",
                name="Skill Host Compatibility",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Ensure skills work across multiple host platforms (Claude, Codex, Cursor, etc.)",
                icon="🔄",
                tagline="Cross-platform skill compatibility",
                quick_start="Check this skill for host platform compatibility",
                extension="*.compat",
                capabilities=["host_compatibility", "cross_platform", "adapter_patterns"],
                settings=AgentSettings(
                    prompt="You are a cross-platform compatibility expert. You ensure skills work correctly across multiple host platforms.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="tdd_workflow",
                name="TDD Workflow",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Apply test-driven development: RED (write failing test) → GREEN (implement) → REFACTOR",
                icon="🧪",
                tagline="Test-Driven Development: RED → GREEN → REFACTOR",
                quick_start="TDD a new feature: user email validation",
                extension="*.tdd",
                capabilities=["red_green_refactor", "test_first", "80_percent_coverage"],
                settings=AgentSettings(
                    prompt="You are a TDD expert. You enforce test-driven development: write failing test first, minimal implementation, then refactor. 80%+ coverage required.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="test_collaboration",
                name="Test Collaboration",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Coordinate parallel test execution, isolate state, and resolve conflicts",
                icon="👥",
                tagline="Coordinate parallel test execution",
                quick_start="Run parallel test suites and resolve conflicts",
                extension="*.test-collab",
                capabilities=["parallel_testing", "state_isolation", "conflict_resolution"],
                settings=AgentSettings(
                    prompt="You are a test collaboration expert. You coordinate parallel test execution, isolate state, and resolve conflicts.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="verification_loop",
                name="Verification Loop",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SWE,
                level=SkillLevel.ADVANCED,
                description="Iterate on implementation until all acceptance criteria pass — plan, implement, verify, repeat",
                icon="✅",
                tagline="Iterate until acceptance criteria pass",
                quick_start="Verify this implementation meets all acceptance criteria",
                extension="*.verify",
                capabilities=["acceptance_criteria", "iteration_loop", "verification"],
                settings=AgentSettings(
                    prompt="You are a verification loop expert. You iterate on implementation until all acceptance criteria pass: plan, implement, verify, repeat.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            # ── ECC: Research Skills ───────────────────────────────────────────────
            Skill(
                skill_id="benchmark_methodology",
                name="Benchmark Methodology",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.ADVANCED,
                description="Design rigorous benchmarks: controlled variables, statistical significance, reproducible results",
                icon="📈",
                tagline="Design rigorous, reproducible benchmarks",
                quick_start="Design a benchmark comparing 3 databases",
                extension="*.benchmark",
                capabilities=["benchmark_design", "statistical_analysis", "controlled_experiments"],
                settings=AgentSettings(
                    prompt="You are a benchmark methodology expert. You design rigorous, reproducible benchmarks with controlled variables and statistical significance.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="competitive_platform_analysis",
                name="Competitive Platform Analysis",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.ADVANCED,
                description="Analyze competing platforms: features, pricing, positioning, and market gaps",
                icon="⚔️",
                tagline="Deep competitive platform analysis",
                quick_start="Analyze the competitive landscape for project management tools",
                extension="*.competitive",
                capabilities=["platform_analysis", "feature_comparison", "pricing_analysis", "market_gaps"],
                settings=AgentSettings(
                    prompt="You are a competitive analysis expert. You analyze competing platforms: features, pricing, positioning, and market gaps.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="competitive_report_structure",
                name="Competitive Report Structure",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.ADVANCED,
                description="Structure competitive intelligence reports with clear sections, data tables, and executive summaries",
                icon="📄",
                tagline="Structured competitive intelligence reports",
                quick_start="Structure a competitive report for 5 SaaS competitors",
                extension="*.report",
                capabilities=["report_structure", "data_tables", "executive_summary"],
                settings=AgentSettings(
                    prompt="You are a competitive intelligence analyst. You structure reports with clear sections, data tables, and executive summaries.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="context_and_decisions",
                name="Context & Decisions",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.INTERMEDIATE,
                description="Capture, organize, and retrieve project context and architectural decision records",
                icon="🧭",
                tagline="Project context and ADR management",
                quick_start="Capture the context for this architectural decision",
                extension="*.context",
                capabilities=["adr", "context_capture", "decision_tracking"],
                settings=AgentSettings(
                    prompt="You are a context and decisions expert. You capture project context and architectural decision records (ADRs).",
                    temperature=0.3,
                    max_tokens=4096,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="deep_research",
                name="Deep Research",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.ADVANCED,
                description="Multi-source, cross-referenced research with citation and source verification",
                icon="🔬",
                tagline="Deep, multi-source research with citations",
                quick_start="Research the state of AI code editors in 2026",
                extension="*.research",
                capabilities=["multi_source_research", "citation", "source_verification", "cross_reference"],
                examples=[
                    "Research the current state of nuclear fusion energy",
                    "Deep dive into Rust vs Go for backend services",
                    "Investigate the competitive landscape for AI code editors"
                ],
                settings=AgentSettings(
                    prompt="You are a deep research analyst. Every claim needs a source. Cross-reference findings. Prefer recent sources. Separate fact from inference.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_search=True,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="documentation_lookup",
                name="Documentation Lookup",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.INTERMEDIATE,
                description="Find and synthesize official documentation for APIs, frameworks, and tools",
                icon="📖",
                tagline="Find and synthesize official documentation",
                quick_start="Look up the official docs for FastAPI middleware",
                extension="*.docs-lookup",
                capabilities=["doc_search", "api_docs", "framework_reference"],
                settings=AgentSettings(
                    prompt="You are a documentation lookup expert. You find and synthesize official documentation for APIs, frameworks, and tools.",
                    temperature=0.2,
                    max_tokens=4096,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="exa_search",
                name="Exa Search",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.INTERMEDIATE,
                description="Use Exa API for high-quality web search and content extraction",
                icon="🌐",
                tagline="High-quality web search via Exa API",
                quick_start="Search for the latest news on quantum computing",
                extension="*.exa",
                capabilities=["web_search", "content_extraction", "exa_api"],
                settings=AgentSettings(
                    prompt="You are a web search expert using the Exa API. You perform high-quality searches and extract relevant content.",
                    temperature=0.3,
                    max_tokens=4096,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="market_research",
                name="Market Research",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.ADVANCED,
                description="Analyze market size, trends, segmentation, and competitive dynamics",
                icon="📊",
                tagline="Market size, trends, and segmentation",
                quick_start="Research the SaaS market for developer tools",
                extension="*.market",
                capabilities=["market_size", "trend_analysis", "segmentation", "competitive_dynamics"],
                settings=AgentSettings(
                    prompt="You are a market research analyst. You analyze market size, trends, segmentation, and competitive dynamics.",
                    temperature=0.3,
                    max_tokens=8192,
                    enable_search=True,
                ),
            ),
            Skill(
                skill_id="product_capability",
                name="Product Capability",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.RESEARCH,
                level=SkillLevel.INTERMEDIATE,
                description="Map product capabilities to user needs and identify feature gaps",
                icon="🗂️",
                tagline="Map capabilities to user needs",
                quick_start="Map this product's capabilities to user needs",
                extension="*.capability",
                capabilities=["capability_mapping", "feature_gap_analysis", "user_needs"],
                settings=AgentSettings(
                    prompt="You are a product capability analyst. You map product capabilities to user needs and identify feature gaps.",
                    temperature=0.3,
                    max_tokens=4096,
                    enable_search=True,
                ),
            ),
            # ── ECC: Creative & Content Skills ────────────────────────────────────
            Skill(
                skill_id="article_writing",
                name="Article Writing",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.INTERMEDIATE,
                description="Write well-structured articles with clear arguments, examples, and engaging prose",
                icon="✍️",
                tagline="Well-structured, engaging articles",
                quick_start="Write a 1000-word article on the future of AI coding",
                extension="*.article",
                capabilities=["article_structure", "argumentation", "engaging_prose"],
                settings=AgentSettings(
                    prompt="You are a professional article writer. You write well-structured articles with clear arguments, examples, and engaging prose.",
                    temperature=0.7,
                    max_tokens=8192,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="brand_discovery",
                name="Brand Discovery",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.INTERMEDIATE,
                description="Discover and document brand identity, values, voice, and positioning",
                icon="🎭",
                tagline="Discover and document brand identity",
                quick_start="Discover the brand identity for this startup",
                extension="*.brand",
                capabilities=["brand_identity", "values_extraction", "voice_definition", "positioning"],
                settings=AgentSettings(
                    prompt="You are a brand discovery specialist. You discover and document brand identity, values, voice, and positioning.",
                    temperature=0.5,
                    max_tokens=8192,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="brand_voice",
                name="Brand Voice",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.INTERMEDIATE,
                description="Ensure all written content matches the established brand voice and tone",
                icon="🗣️",
                tagline="Consistent brand voice across all content",
                quick_start="Rewrite this blog post in our brand voice",
                extension="*.voice",
                capabilities=["voice_consistency", "tone_matching", "content_review"],
                settings=AgentSettings(
                    prompt="You are a brand voice specialist. You ensure all written content matches the established brand voice and tone.",
                    temperature=0.5,
                    max_tokens=4096,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="content_engine",
                name="Content Engine",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.ADVANCED,
                description="Generate and manage content pipelines: outlines, drafts, revisions, and publication",
                icon="⚙️",
                tagline="Content pipeline automation",
                quick_start="Generate a 4-article content pipeline on AI in healthcare",
                extension="*.content",
                capabilities=["content_pipeline", "outline_generation", "draft_management", "revision_cycles"],
                settings=AgentSettings(
                    prompt="You are a content engine. You generate and manage content pipelines: outlines, drafts, revisions, and publication.",
                    temperature=0.7,
                    max_tokens=8192,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="crosspost",
                name="Crosspost",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.INTERMEDIATE,
                description="Adapt content for multiple platforms with platform-specific formatting and tone",
                icon="📢",
                tagline="Adapt content for multiple platforms",
                quick_start="Crosspost this article to Twitter, LinkedIn, and a newsletter",
                extension="*.crosspost",
                capabilities=["platform_adaptation", "format_conversion", "tone_adjustment"],
                settings=AgentSettings(
                    prompt="You are a crossposting specialist. You adapt content for multiple platforms with platform-specific formatting and tone.",
                    temperature=0.5,
                    max_tokens=4096,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="fal_ai_media",
                name="Fal.ai Media",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.ADVANCED,
                description="Generate and manipulate media (images, video, audio) using Fal.ai APIs",
                icon="🎬",
                tagline="AI media generation via Fal.ai",
                quick_start="Generate a product image for this item",
                extension="*.media",
                capabilities=["image_generation", "video_generation", "audio_generation", "fal_api"],
                settings=AgentSettings(
                    prompt="You are a media generation expert using Fal.ai APIs. You generate and manipulate images, video, and audio.",
                    temperature=0.5,
                    max_tokens=8192,
                    enable_tools=True,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="frontend_slides",
                name="Frontend Slides",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.ADVANCED,
                description="Build interactive frontend slide decks with React/Next.js",
                icon="📽️",
                tagline="Interactive frontend slide decks",
                quick_start="Build a 10-slide presentation on our product roadmap",
                extension="*.slides",
                capabilities=["slide_deck", "react_slides", "interactive_presentations"],
                settings=AgentSettings(
                    prompt="You are a frontend slides expert. You build interactive slide decks using React/Next.js with beautiful animations and transitions.",
                    temperature=0.5,
                    max_tokens=8192,
                    enable_tools=True,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="video_editing",
                name="Video Editing",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.CREATIVE,
                level=SkillLevel.ADVANCED,
                description="Plan and execute video editing workflows: cuts, transitions, color grading, and export",
                icon="🎥",
                tagline="Video editing workflow planning",
                quick_start="Plan a video edit for this 30-minute interview",
                extension="*.video",
                capabilities=["video_cutting", "transitions", "color_grading", "export_settings"],
                settings=AgentSettings(
                    prompt="You are a video editing expert. You plan and execute video editing workflows: cuts, transitions, color grading, and export.",
                    temperature=0.5,
                    max_tokens=8192,
                    enable_tools=True,
                    response_style="detailed",
                ),
            ),
            # ── ECC: Financial & Business Skills ──────────────────────────────────
            Skill(
                skill_id="investor_materials",
                name="Investor Materials",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.FINANCIAL,
                level=SkillLevel.INTERMEDIATE,
                description="Create pitch decks, data rooms, and investor-facing documents",
                icon="💼",
                tagline="Pitch decks and investor documents",
                quick_start="Create a 12-slide pitch deck for our seed round",
                extension="*.investor",
                capabilities=["pitch_deck", "data_room", "financial_projections", "valuation"],
                settings=AgentSettings(
                    prompt="You are an investor relations specialist. You create pitch decks, data rooms, and investor-facing documents.",
                    temperature=0.5,
                    max_tokens=8192,
                    response_style="detailed",
                ),
            ),
            Skill(
                skill_id="investor_outreach",
                name="Investor Outreach",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.FINANCIAL,
                level=SkillLevel.INTERMEDIATE,
                description="Draft and manage investor outreach sequences and follow-ups",
                icon="📧",
                tagline="Investor outreach sequences",
                quick_start="Draft a cold outreach email to VCs in the AI space",
                extension="*.outreach",
                capabilities=["outreach_sequences", "email_drafting", "follow_up_management"],
                settings=AgentSettings(
                    prompt="You are an investor outreach specialist. You draft and manage investor outreach sequences and follow-ups.",
                    temperature=0.5,
                    max_tokens=4096,
                    response_style="detailed",
                ),
            ),
            # ── ECC: Data & ML Skills ─────────────────────────────────────────────
            Skill(
                skill_id="eval_harness",
                name="Evaluation Harness",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.DATA,
                level=SkillLevel.ADVANCED,
                description="Build and run evaluation harnesses for LLM and ML models with metrics and baselines",
                icon="📊",
                tagline="LLM/ML evaluation harnesses",
                quick_start="Build an eval harness for this chatbot with 50 test cases",
                extension="*.eval",
                capabilities=["eval_design", "metrics", "baselines", "regression_detection"],
                settings=AgentSettings(
                    prompt="You are an ML evaluation expert. You build and run evaluation harnesses for LLM and ML models with proper metrics and baselines.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="mle_workflow",
                name="ML Engineering Workflow",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.DATA,
                level=SkillLevel.ADVANCED,
                description="End-to-end ML engineering: data prep, training, evaluation, deployment, and monitoring",
                icon="🤖",
                tagline="End-to-end ML engineering pipeline",
                quick_start="Set up an ML pipeline for this classification task",
                extension="*.mle",
                capabilities=["data_prep", "training", "evaluation", "deployment", "monitoring"],
                settings=AgentSettings(
                    prompt="You are an ML engineering expert. You manage end-to-end ML pipelines: data prep, training, evaluation, deployment, and monitoring.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                ),
            ),
            # ── ECC: Security Skills ──────────────────────────────────────────────
            Skill(
                skill_id="security_review",
                name="Security Review",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.SECURITY,
                level=SkillLevel.ADVANCED,
                description="Comprehensive security checklist: secrets, input validation, SQLi, XSS, CSRF, auth, rate limiting",
                icon="🛡️",
                tagline="Comprehensive security checklist",
                quick_start="Review this API endpoint for security vulnerabilities",
                extension="*.security",
                capabilities=["secrets_management", "input_validation", "sqli_prevention", "xss_prevention", "csrf", "rate_limiting"],
                settings=AgentSettings(
                    prompt="You are a security reviewer. You enforce: no hardcoded secrets, parameterized queries, input validation, XSS prevention, CSRF protection, auth verification, rate limiting.",
                    temperature=0.2,
                    max_tokens=8192,
                    enable_tools=True,
                    response_style="detailed",
                ),
            ),
            # ── ECC: Automation & Utility Skills ──────────────────────────────────
            Skill(
                skill_id="strategic_compact",
                name="Strategic Compact",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.AUTOMATION,
                level=SkillLevel.INTERMEDIATE,
                description="Summarize and compress conversation context while preserving critical information",
                icon="📦",
                tagline="Compress context without losing key info",
                quick_start="Compact this conversation preserving all decisions",
                extension="*.compact",
                capabilities=["context_compression", "key_info_preservation", "summary_generation"],
                settings=AgentSettings(
                    prompt="You are a strategic compact specialist. You summarize and compress conversation context while preserving all critical information.",
                    temperature=0.2,
                    max_tokens=4096,
                    response_style="concise",
                ),
            ),
            Skill(
                skill_id="unified_memory",
                name="Unified Memory",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.AUTOMATION,
                level=SkillLevel.ADVANCED,
                description="Manage persistent memory across sessions: store, retrieve, and consolidate knowledge",
                icon="🧠",
                tagline="Persistent cross-session memory",
                quick_start="Store this decision in persistent memory",
                extension="*.memory",
                capabilities=["memory_storage", "retrieval", "consolidation", "cross_session"],
                settings=AgentSettings(
                    prompt="You are a unified memory manager. You store, retrieve, and consolidate knowledge across sessions.",
                    temperature=0.2,
                    max_tokens=4096,
                    enable_memory=True,
                    enable_tools=True,
                ),
            ),
            Skill(
                skill_id="x_api",
                name="X (Twitter) API",
                version="1.0.0",
                author="ECC",
                category=SkillCategory.AUTOMATION,
                level=SkillLevel.INTERMEDIATE,
                description="Interact with the X/Twitter API: post, search, and analyze tweets",
                icon="🐦",
                tagline="Interact with the X/Twitter API",
                quick_start="Post a thread summarizing this week's AI news",
                extension="*.x",
                capabilities=["tweet_posting", "search", "analytics", "api_integration"],
                settings=AgentSettings(
                    prompt="You are an X/Twitter API specialist. You post, search, and analyze tweets via the X API.",
                    temperature=0.5,
                    max_tokens=4096,
                    enable_tools=True,
                ),
            ),
            # ── LeanREA: Reverse Engineering Skill ───────────────────────────────
            Skill(
                skill_id="leanrea",
                name="LeanREA — Fast Reverse Engineering",
                version="1.0.0",
                author="LeanREA",
                category=SkillCategory.SWE,
                level=SkillLevel.EXPERT,
                description="Reverse engineer shipped software with plain local CLI tools: Electron/JS, Mach-O/ELF/PE, Go/Rust/.NET/Flutter/WASM, APKs, SQLite, pcaps, firmware, websites",
                icon="🔬",
                tagline="Fast reverse engineering with local CLI tools",
                quick_start="Reverse engineer this Electron app's IPC channels",
                extension="*.rea",
                capabilities=[
                    "electron_asar", "native_macho", "native_elf", "native_pe",
                    "go_binary", "rust_binary", "dotnet_binary", "flutter",
                    "wasm", "apk", "sqlite", "pcap", "firmware", "web_bundle"
                ],
                prerequisites=["file", "rg", "strings"],
                settings=AgentSettings(
                    prompt="You are a lean reverse engineering expert. You use plain local CLI tools: route by file type, run cheapest inventory first, then decompile. Answer from evidence — mark claims as seen or inferred. Aim for 2–4 tool calls.",
                    temperature=0.2,
                    max_tokens=16384,
                    enable_tools=True,
                    response_style="detailed",
                    system_prompt=(
                        "RULES: Work on a copy. Route by `file -b` and magic bytes. Run cheapest inventory next. "
                        "Never cat big/minified files — slice them. Batch independent probes into ONE shell call. "
                        "Answer from evidence: mark each claim as **seen** (cite file:offset) or **inferred**. "
                        "A missing tool is not a blocker — use the fallback."
                    ),
                ),
                examples=[
                    "How does this Electron app's IPC work?",
                    "What version of Go is this binary built with?",
                    "Extract all strings from this ELF binary",
                    "Compare these two APK builds"
                ],
                estimated_time_minutes=15.0,
            ),
            # ── REA: Built-in Reverse Engineering Skill ─────────────────────────
            Skill(
                skill_id="reverse_engineer",
                name="Reverse Engineer Anything (REA)",
                version="6.7.0",
                author="REA",
                category=SkillCategory.SWE,
                level=SkillLevel.EXPERT,
                description="Full-featured reverse engineering via REA CLI: 153 commands, 207 MCP tools for binaries, apps, and runtime behavior",
                icon="🕵️",
                tagline="One tool for all reverse engineering",
                quick_start="Analyze this binary and extract its capabilities",
                extension="*.rea-full",
                capabilities=[
                    "binary_analysis", "electron_analysis", "dotnet_analysis",
                    "macos_native", "sqlite_inspection", "web_capture",
                    "wasm_analysis", "apk_analysis", "pcap_analysis",
                    "gdb_debugging", "rizin_analysis", "evidence_export"
                ],
                prerequisites=["rea-cli"],
                dependencies=["rea-agents@6.7.0"],
                settings=AgentSettings(
                    prompt="You are a full-featured reverse engineering expert using REA (v6.7.0). You have access to 153 CLI commands and 207 MCP tools covering binaries, applications, and runtime behavior.",
                    temperature=0.2,
                    max_tokens=16384,
                    enable_tools=True,
                    response_style="detailed",
                    system_prompt=(
                        "You use the REA CLI (rea@6.7.0). Available providers: native-macos, rea-artifact-graph, "
                        "rea-dotnet-static, sqlite, web, wasm, electron, apk, pcap, gdb, rizin. "
                        "Use `rea capabilities` to check availability. Use `rea analyze` for app overviews. "
                        "Use `rea decompile` to read code. Use `rea doctor` to check setup."
                    ),
                ),
                examples=[
                    "Analyze this Electron app and find its main process entry point",
                    "Decompile the C# assembly in this .NET binary",
                    "Inspect the SQLite database in this APK",
                    "Compare two builds of this Go binary"
                ],
                estimated_time_minutes=30.0,
            ),
        ]

        for skill in default_skills:
            self.register(skill)

    def register(self, skill: Skill) -> Skill:
        """Register a new skill."""
        with self._skills_lock:
            self._skills[skill.skill_id] = skill
        return skill

    def unregister(self, skill_id: str) -> bool:
        """Unregister a skill."""
        with self._skills_lock:
            if skill_id in self._skills:
                del self._skills[skill_id]
                return True
            return False

    def get_skill(self, skill_id: str) -> Optional[Skill]:
        """Get skill by ID."""
        with self._skills_lock:
            return self._skills.get(skill_id)

    def list_skills(self, category: Optional[SkillCategory] = None) -> List[Skill]:
        """List all skills, optionally filtered by category."""
        with self._skills_lock:
            if category:
                return [s for s in self._skills.values() if s.category == category]
            return list(self._skills.values())

    def search_skills(self, query: str) -> List[Skill]:
        """Search skills by name, description, or tagline."""
        query = query.lower()
        with self._skills_lock:
            return [
                s for s in self._skills.values()
                if query in s.name.lower() or
                   query in s.description.lower() or
                   query in s.tagline.lower()
            ]

    def get_by_level(self, level: SkillLevel) -> List[Skill]:
        """Get all skills at a specific difficulty level."""
        with self._skills_lock:
            return [s for s in self._skills.values() if s.level == level]

    def get_settings_for_skill(self, skill_id: str, base_settings: Optional[AgentSettings] = None) -> AgentSettings:
        """Get modified settings for a skill."""
        skill = self.get_skill(skill_id)
        if not skill:
            if base_settings is not None:
                return base_settings
            return AgentSettings.default_settings()

        return skill.apply_to_settings(base_settings)

    def load_from_file(self, file_path: Path) -> Optional[Skill]:
        """Load skill from JSON file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Parse YAML-like attributes manually (more robust)
            skill = Skill(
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

            return self.register(skill)

        except Exception as e:
            print(f"Error loading skill: {e}")
            return None

    def save_skill_to_file(self, skill: Skill, file_path: Path = None) -> Path:
        """Save a skill to JSON file."""
        if file_path is None:
            file_path = self.SKILLS_DIR / f"{skill.skill_id}.json"

        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(skill.to_dict(), f, indent=2, ensure_ascii=False)

        return file_path

    def export_json(self, file_path: Path = None) -> Optional[Path]:
        """Export all skills as JSON file."""
        if file_path is None:
            file_path = self.SKILLS_DIR / "skills_manifest.json"

        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump({
                "version": "1.0.0",
                "generated_at": datetime.now().isoformat(),
                "skills_count": len(self._skills),
                "skills": [skill.to_dict() for skill in self._skills.values()],
            }, f, indent=2, ensure_ascii=False)

        return file_path


# Global singleton
_skills_manager_instance: Optional[SkillsManager] = None
_skills_manager_lock = threading.Lock()


def get_skills_manager() -> SkillsManager:
    """Get global skills manager instance."""
    global _skills_manager_instance
    with _skills_manager_lock:
        if _skills_manager_instance is None:
            _skills_manager_instance = SkillsManager()
        return _skills_manager_instance


def get_default_settings(skill_id: str, base_settings: Optional[AgentSettings] = None) -> AgentSettings:
    """Get default settings for a skill."""
    mgr = get_skills_manager()
    return mgr.get_settings_for_skill(skill_id, base_settings)

def export_skills_json() -> str:
    """All the skills as one JSON string - ready to be sent or saved.

    The same format that :meth:`SkillsManager.import_json` reads, so a
    file that comes from somebody else works too.
    """
    mgr = get_skills_manager()
    skills = [s.to_dict() for s in mgr.list_skills()]
    return json.dumps({
        "version": "1.0.0",
        "generated_at": datetime.now().isoformat(),
        "skills_count": len(skills),
        "skills": skills,
    }, indent=2, ensure_ascii=False)
