"""Runtime provider + model configuration."""

import json
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
DATA.mkdir(exist_ok=True)
CONFIG = DATA / "providers.json"

PROVIDERS = {
    "freellmapi": {
        "label": "FreeLLMAPI (router)",
        "type": "openai_compat",
        "default_url": "http://127.0.0.1:31415/v1",
        "default_models": ["auto"],
        "needs_url": False,
        "help": "Local router. Model 'auto' picks the best.",
    },
    "groq": {
        "label": "Groq",
        "type": "groq",
        "default_url": "https://api.groq.com/openai/v1",
        "default_models": [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "openai/gpt-oss-safeguard-20b",
            "allam-2-7b",
            "meta-llama/llama-prompt-guard-2-22m",
            "meta-llama/llama-prompt-guard-2-86m",
            "qwen/qwen3.8-27b",
        ],
        "needs_url": False,
        "help": "console.groq.com — fast, free tier generous.",
    },
    "gemini": {
        "label": "Google Gemini",
        "type": "gemini",
        "default_url": "https://generativelanguage.googleapis.com",
        "default_models": [
            # Verified against the live API: gemini-2.0-flash and
            # gemma-4-26b-it have been retired by Google, and the
            # "*-latest" / "-preview" aliases are listed by the API but
            # answer with 404 - they are left out on purpose.
            "gemini-3.8-flash",
            "gemini-3.7-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemma-4-31b-it",
        ],
        "needs_url": False,
        "help": "aistudio.google.com — vision + long context.",
    },
    "openai": {
        "label": "OpenAI",
        "type": "openai_compat",
        "default_url": "https://api.openai.com/v1",
        "default_models": [
            # GPT-4o Models
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-4-turbo",
            "gpt-4",
            # GPT-5 Models
            "gpt-5",
            "gpt-5-mini",
            # o3/o4 Models
            "o3-mini",
            "o3",
            "o4-mini",
            # Old Models
            "gpt-3.5-turbo",
        ],
        "needs_url": False,
        "help": "platform.openai.com",
    },
    "deepseek": {
        "label": "DeepSeek",
        "type": "openai_compat",
        "default_url": "https://api.deepseek.com/v1",
        "default_models": [
            "deepseek-chat",
            "deepseek-reasoner",
            "deepseek-v3",
            "deepseek-r1",
            "deepseek-v2",
            "deepseek-coder",
        ],
        "needs_url": False,
        "help": "platform.deepseek.com",
    },
    "openrouter": {
        "label": "OpenRouter",
        "type": "openai_compat",
        "default_url": "https://openrouter.ai/api/v1",
        "default_models": [
            # Free Models
            "meta-llama/llama-3.3-70b-instruct:free",
            "google/gemini-flash-1.5:free",
            "google/gemma-3-4b-it:free",
            "meta-llama/llama-3.1-8b-instruct:free",
            # Paid Models
            "anthropic/claude-3.5-sonnet",
            "anthropic/claude-3-opus",
            "openai/gpt-4o",
            "openai/gpt-4-turbo",
            "deepseek/deepseek-chat",
            "deepseek/deepseek-r1",
        ],
        "needs_url": False,
        "help": "openrouter.ai — one key, many models.",
    },
    "cerebras": {
        "label": "Cerebras",
        "type": "openai_compat",
        "default_url": "https://api.cerebras.ai/v1",
        "default_models": [
            "llama3.1-70b",
            "llama3.1-8b",
            "llama3.3-70b",
        ],
        "needs_url": False,
        "help": "cloud.cerebras.ai — fastest inference.",
    },
    "mistral": {
        "label": "Mistral",
        "type": "openai_compat",
        "default_url": "https://api.mistral.ai/v1",
        "default_models": [
            "mistral-large-latest",
            "mistral-small-latest",
            "mistral-nemo",
            "mistral-7b-instruct",
            "codestral",
        ],
        "needs_url": False,
        "help": "console.mistral.ai",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "type": "anthropic",
        "default_url": "https://api.anthropic.com",
        "default_models": [
            "claude-3-5-sonnet-latest",
            "claude-3-5-haiku-latest",
            "claude-3-opus-latest",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307",
        ],
        "needs_url": False,
        "help": "console.anthropic.com (needs langchain-anthropic)",
    },
    "together": {
        "label": "Together AI",
        "type": "openai_compat",
        "default_url": "https://api.together.xyz/v1",
        "default_models": [
            "meta-llama/Llama-3.3-70B-Instruct-Turbo",
            "meta-llama/Llama-3.1-8B-Instruct-Turbo",
            "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
            "mistralai/Mixtral-8x7B-Instruct-v0.1",
            "deepseek-ai/DeepSeek-R1-Distill-Llama-70B",
            "deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        ],
        "needs_url": False,
        "help": "together.ai — open-source models.",
    },
    "cohere": {
        "label": "Cohere",
        "type": "openai_compat",
        "default_url": "https://api.cohere.ai/v1",
        "default_models": [
            "command-r7b-12-2024",
            "command-r-plus-04-2024",
            "command",
            "command-light",
        ],
        "needs_url": False,
        "help": "cohere.com",
    },
    "nvidia": {
        "label": "NVIDIA NIM",
        "type": "openai_compat",
        "default_url": "https://integrate.api.nvidia.com/v1",
        "default_models": [
            "meta/llama-3.1-70b-instruct",
            "meta/llama-3.1-8b-instruct",
            "meta/llama-3.3-70b-instruct",
            "mistralai/mistral-large-2-instruct",
            "deepseek-ai/deepseek-r1",
            "deepseek-ai/deepseek-r1-distill-llama-70b",
        ],
        "needs_url": False,
        "help": "build.nvidia.com",
    },
    "azure": {
        "label": "Azure OpenAI",
        "type": "openai_compat",
        "default_url": "",
        "default_models": [
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4",
            "gpt-35-turbo",
        ],
        "needs_url": True,
        "help": "Azure OpenAI Service",
    },
    "custom": {
        "label": "Custom (OpenAI-compatible)",
        "type": "openai_compat",
        "default_url": "",
        "default_models": [],
        "needs_url": True,
        "help": "Any OpenAI-compatible endpoint.",
    },
    "puter": {
        "label": "Puter",
        "type": "openai_compat",
        # Puter speaks the OpenAI protocol - the same shape as
        # "custom", but with a known place to go.
        "default_url": "https://api.puter.com/puterai/openai/v1",
        "default_models": [
            "gpt-5.4-nano",
            "gpt-5.5",
            "gpt-6-luna",
            "claude-opus-4-8",
            "claude-sonnet-4-6",
            "claude-haiku-4-5",
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "deepseek-chat",
            "grok-4",
        ],
        "needs_url": False,
        "help": "puter.com — 590 models, the user's account pays.",
    },
}

#: Which environment variable holds the key of which provider.  A key
#: in ``.env`` has to work - the install guide sends the user there
#: first, and before this the key was only read from
#: ``data/providers.json``.
ENV_KEYS = {
    "freellmapi": ["FREELMAPI_KEY"],
    "groq": ["GROQ_API_KEY"],
    "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "openai": ["OPENAI_API_KEY"],
    "deepseek": ["DEEPSEEK_API_KEY"],
    "openrouter": ["OPENROUTER_API_KEY"],
    "cerebras": ["CEREBRAS_API_KEY"],
    "mistral": ["MISTRAL_API_KEY"],
    "anthropic": ["ANTHROPIC_API_KEY"],
    "together": ["TOGETHER_API_KEY"],
    "cohere": ["COHERE_API_KEY"],
    "nvidia": ["NVIDIA_API_KEY"],
    "azure": ["AZURE_API_KEY"],
    # Puter needs a token, not an API key, but it is the same kind of
    # secret: it is read from the environment and kept out of
    # ``data/providers.json`` when it comes from there.
    "puter": ["PUTER_TOKEN"],
}


def _env_providers() -> dict:
    """The providers whose key is in the environment.

    Only the ones that are not already set up in
    ``data/providers.json`` - the file wins, because the user can
    change it in the Settings page.
    """
    import os

    out = {}
    for name, envs in ENV_KEYS.items():
        key = ""
        for env in envs:
            key = (os.environ.get(env) or "").strip()
            if key:
                break
        if not key:
            continue
        meta = PROVIDERS.get(name, {})
        out[name] = {
            "key": key,
            "url": meta.get("default_url", ""),
            "models": list(meta.get("default_models", [])),
            "enabled": True,
            "from_env": True,
        }
    return out


def _with_env(cfg: dict) -> dict:
    """Add the providers of the environment to a loaded config."""
    env = _env_providers()
    if not env:
        return cfg
    providers = cfg.setdefault("providers", {})
    order = cfg.setdefault("order", [])
    for name, info in env.items():
        if name in providers:
            # The file wins - but a provider that was only disabled in
            # the file still counts as "not set up".
            if providers[name].get("key"):
                continue
        providers[name] = info
        if name not in order:
            order.append(name)
    return cfg


#: The parsed config is cached and only re-read when the file on disk
#: changes.  ``load()`` is called on nearly every page and on every
#: model call, and reading and parsing the file each time showed up in
#: the profile.  The cache is dropped by ``save()`` and by any write
#: from another process (the mtime changes).
_CACHE: dict = {"key": None, "value": None}


def _stamp() -> int | None:
    """The mtime of the config file (None when it does not exist)."""
    try:
        return CONFIG.stat().st_mtime_ns
    except OSError:
        return None


def load() -> dict:
    stamp = _stamp()
    if _CACHE["value"] is not None and _CACHE["key"] == stamp:
        return _CACHE["value"]
    if not CONFIG.exists():
        cfg = {"providers": {}, "order": [], "active_model": "auto"}
        save(cfg)
        cfg = _with_env(cfg)
        _CACHE["key"] = _stamp()
        _CACHE["value"] = cfg
        return cfg
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        # Do not silently discard a corrupt config: keep a backup copy so
        # the user can recover their API keys, then start fresh.
        try:
            CONFIG.replace(CONFIG.with_suffix(".corrupt.json"))
        except Exception:
            pass
        cfg = {"providers": {}, "order": [], "active_model": "auto"}
    cfg = _with_env(cfg)
    _CACHE["key"] = _stamp()
    _CACHE["value"] = cfg
    return cfg


def save(cfg: dict):
    """Write the config atomically so a crash cannot truncate it."""
    import os
    cfg = dict(cfg)
    providers = dict(cfg.get("providers") or {})
    # A provider that came from the environment stays in the
    # environment - its key is not copied into the file.
    for name, info in list(providers.items()):
        if isinstance(info, dict) and info.get("from_env"):
            on_disk = _providers_on_disk()
            if name not in on_disk:
                providers.pop(name, None)
                order = [n for n in cfg.get("order", []) if n != name]
                cfg["order"] = order
    cfg["providers"] = providers
    tmp = CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    os.replace(tmp, CONFIG)
    _CACHE["key"] = None
    _CACHE["value"] = None


def _providers_on_disk() -> dict:
    """The providers that are really in the file (without the env)."""
    try:
        if not CONFIG.exists():
            return {}
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        return data.get("providers") or {}
    except Exception:
        return {}


def add_provider(name, key, url="", models=None):
    cfg = load()
    info = PROVIDERS.get(name, {})
    cfg["providers"][name] = {
        "key": key,
        "url": url or info.get("default_url", ""),
        "models": models or info.get("default_models", []),
        "enabled": True,
    }
    if name not in cfg["order"]:
        cfg["order"].append(name)
    save(cfg)


def remove_provider(name):
    cfg = load()
    cfg["providers"].pop(name, None)
    if name in cfg["order"]:
        cfg["order"].remove(name)
    save(cfg)


def set_enabled(name, enabled):
    cfg = load()
    if name in cfg["providers"]:
        cfg["providers"][name]["enabled"] = enabled
        save(cfg)


def set_order(order):
    cfg = load()
    cfg["order"] = [n for n in order if n in cfg["providers"]]
    save(cfg)


def set_active_model(model):
    """Store the active model.

    Accepts ``"auto"``, a bare model name, or ``"provider::model"``.
    The scoped form is what the Settings page produces; it keeps the
    model attached to the provider that actually offers it.
    """
    cfg = load()
    cfg["active_model"] = (model or "auto").strip() or "auto"
    save(cfg)


def active_providers():
    cfg = load()
    return [(n, cfg["providers"][n]) for n in cfg.get("order", [])
            if n in cfg["providers"] and cfg["providers"][n].get("enabled")
            and cfg["providers"][n].get("key")]


def list_all_models():
    out = []
    for name, info in active_providers():
        meta = PROVIDERS.get(name, {})
        for m in info.get("models", []) or meta.get("default_models", []):
            out.append((name, m))
    return out


def get_provider_models(name):
    """Get all available models for a provider.

    Includes the models the user picked in the UI, not only the
    built-in defaults.
    """
    cfg = load()
    info = cfg.get("providers", {}).get(name, {})
    models = info.get("models") or []
    meta = PROVIDERS.get(name, {})
    defaults = meta.get("default_models", [])
    if models:
        return list(dict.fromkeys(list(models) + list(defaults)))
    return list(defaults)


def config_hash():
    import hashlib
    return hashlib.md5(
        json.dumps(load(), sort_keys=True).encode()).hexdigest()[:10]
