"""Multi-provider LLM chain — reads runtime config, fallbacks in order."""

import os
import time
from typing import Any, List

from dotenv import load_dotenv
load_dotenv()

from langchain_core.runnables import RunnableSerializable

from core import config

#: Models that failed recently are skipped for a while, so one busy or
#: retired model does not add its timeout to *every* request.
_COOLING: dict = {}
_COOL_SECONDS = 120.0


def _model_key(model: Any) -> str:
    """A stable identity for a chat model (usually its model name)."""
    for attr in ("model_name", "model", "model_id"):
        value = getattr(model, attr, None)
        if isinstance(value, str) and value:
            return value
    return str(id(model))


def _is_cooling(key: str) -> bool:
    until = _COOLING.get(key)
    if not until:
        return False
    if time.time() > until:
        _COOLING.pop(key, None)
        return False
    return True


def _mark_cooling(key: str) -> None:
    _COOLING[key] = time.time() + _COOL_SECONDS


def _provider_models(name, info):
    """Models configured for a provider, falling back to its defaults."""
    meta = config.PROVIDERS.get(name, {})
    return info.get("models", []) or meta.get("default_models", []) or []


def model_for_provider(name, info, model):
    """Pick the model to use for one provider.

    ``model`` may be:

    * ``None`` / ``"auto"`` — use the provider's first configured model.
      (``auto`` is only a literal model name for the FreeLLMAPI router;
      sending it to Gemini/OpenAI produced "model not found" errors.)
    * ``"provider::model"`` — apply to that provider only; the other
      providers in the fallback chain keep their own first model.
    * ``"model"`` — apply to every provider (legacy behaviour).
    """
    models = _provider_models(name, info)
    default = models[0] if models else "auto"

    if model and "::" in model:
        provider, chosen = model.split("::", 1)
        return chosen if provider == name else default

    if not model or model == "auto":
        return "auto" if name == "freellmapi" else default

    return model


def _model_fallbacks(name, info, temperature, chosen, limit=3):
    """Other models of the same provider to try when ``chosen`` fails.

    Providers retire models without warning (Gemini already removed
    ``gemini-2.0-flash``), and a 404 from the primary model used to kill
    the whole request. These fallbacks keep the chain alive.
    """
    out = []
    if not chosen or chosen == "auto":
        return out
    for m in _provider_models(name, info):
        if m == chosen:
            continue
        try:
            out.append(_build_one(name, info, temperature, m))
        except Exception:
            continue
        if len(out) >= limit:
            break
    return out


def _build_one(name, info, temperature, model):
    meta = config.PROVIDERS.get(name, {})
    kind = meta.get("type", "openai_compat")
    key = info.get("key", "")
    url = info.get("url", "") or meta.get("default_url", "")
    models = info.get("models", []) or meta.get("default_models", [])
    chosen = model or (models[0] if models else "auto")

    if kind == "groq":
        # Groq now supports OpenAI-compatible endpoint
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=chosen,
            base_url=url or "https://api.groq.com/openai/v1",
            api_key=key,
            temperature=temperature,
            timeout=90,
            max_retries=3,
        )
    if kind == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        # Fail fast: the chain-level fallback moves on to the next model
        # instead of retrying a 503/404 for minutes.
        return ChatGoogleGenerativeAI(
            model=chosen, google_api_key=key,
            temperature=temperature, timeout=25,
            max_retries=0)
    if kind == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError:
            raise RuntimeError("pip install langchain-anthropic")
        return ChatAnthropic(model=chosen, api_key=key,
                             temperature=temperature, timeout=60)

    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=chosen, base_url=url or None, api_key=key,
                      temperature=temperature, timeout=90, max_retries=0)


def _last_text(inp) -> str:
    """The text of the last message of the user.

    The router needs to know what the question is about.  The input of
    a LangChain run is either a list of messages or a state with a
    ``messages`` key.
    """
    msgs = []
    if isinstance(inp, dict):
        msgs = inp.get("messages") or []
    elif isinstance(inp, (list, tuple)):
        msgs = list(inp)
    for m in reversed(msgs):
        role = getattr(m, "type", "") or getattr(m, "role", "")
        if role not in ("human", "user"):
            continue
        content = getattr(m, "content", m)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for b in content:
                if isinstance(b, dict) and b.get("type") == "text":
                    parts.append(str(b.get("text") or ""))
                elif isinstance(b, str):
                    parts.append(b)
            if parts:
                return " ".join(parts)
        return str(content)
    return ""


class _TaskRouter(RunnableSerializable):
    """Picks the model that fits the question.

    The user can pin a model in the settings - then Mia uses exactly
    that one.  Without a pinned model this router looks at the message,
    works out what kind of work it is (see :mod:`core.router`) and
    uses the model that fits: a fast one for a chat, a strong one for
    code, a model that can see when a picture is attached.

    It is a real LangChain Runnable, so LangGraph treats it like any
    other model - and the failover still works: if the chosen model
    fails, the next one answers.
    """

    models: List[Any] = []
    tools: List[Any] = []

    def __init__(self, models, tools=None):
        super().__init__(models=list(models or []),
                         tools=list(tools or []))

    # -- the helpers ------------------------------------------------------
    def _ranked(self, text):
        """The candidates, best first, for this text.

        A model that failed a moment ago is put at the back - it is
        still allowed to answer, but it does not cost another timeout.
        """
        from core import router as router_mod
        measured = router_mod.stats()
        task = router_mod.classify(text)
        scored = []
        for llm, cand in self.models:
            s = router_mod.score(cand, task, measured)
            hot = 0 if _is_cooling(_model_key(llm)) else 1
            scored.append((hot, s, cand, llm))
        scored.sort(key=lambda t: (-t[0], -t[1], t[2].name))
        return [(s, c, l) for _hot, s, c, l in scored], task

    def _failed(self, cand, llm, error):
        """Write the failure down - the router learns from it."""
        _mark_cooling(_model_key(llm))
        try:
            from core import insights
            insights.record(kind="model_fail", seconds=0.0,
                            model=cand.name, error=str(error)[:200])
        except Exception:
            pass

    def _bound(self, llm):
        """The model with the tools attached."""
        if not self.tools:
            return llm
        try:
            return llm.bind_tools(self.tools)
        except Exception:
            return llm

    # -- the Runnable interface -------------------------------------------
    def bind_tools(self, tools, **kw):
        return _TaskRouter(self.models, tools)

    def invoke(self, input, config=None, **kwargs):
        last = None
        ranked, _task = self._ranked(_last_text(input))
        for _s, cand, llm in ranked:
            try:
                out = self._bound(llm).invoke(input, config=config, **kwargs)
                _remember(cand)
                return out
            except Exception as e:  # noqa: BLE001
                self._failed(cand, llm, e)
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    async def ainvoke(self, input, config=None, **kwargs):
        last = None
        ranked, _task = self._ranked(_last_text(input))
        for _s, cand, llm in ranked:
            try:
                out = await self._bound(llm).ainvoke(input, config=config,
                                                    **kwargs)
                _remember(cand)
                return out
            except Exception as e:  # noqa: BLE001
                self._failed(cand, llm, e)
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    def stream(self, input, config=None, **kwargs):
        last = None
        ranked, _task = self._ranked(_last_text(input))
        for _s, cand, llm in ranked:
            spoken = False
            try:
                for chunk in self._bound(llm).stream(input, config=config,
                                                     **kwargs):
                    spoken = True
                    yield chunk
                _remember(cand)
                return
            except Exception as e:  # noqa: BLE001
                self._failed(cand, llm, e)
                last = e
                if spoken:
                    # Half an answer is already on the screen - a
                    # second model would only add a second answer.
                    raise
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    async def astream(self, input, config=None, **kwargs):
        last = None
        ranked, _task = self._ranked(_last_text(input))
        for _s, cand, llm in ranked:
            spoken = False
            try:
                async for chunk in self._bound(llm).astream(
                        input, config=config, **kwargs):
                    spoken = True
                    yield chunk
                _remember(cand)
                return
            except Exception as e:  # noqa: BLE001
                self._failed(cand, llm, e)
                last = e
                if spoken:
                    raise
        if last is not None:
            raise last
        raise RuntimeError("No models available")


#: The model of the last answer - the interface shows it under the
#: answer, and the insights remember it.
LAST_MODEL: dict = {"name": "", "provider": "", "task": "", "reason": ""}


def _remember(cand) -> None:
    try:
        LAST_MODEL["name"] = cand.model
        LAST_MODEL["provider"] = cand.provider
        LAST_MODEL["reason"] = cand.reason
    except Exception:
        pass


class _Fallback(RunnableSerializable):
    """A real LangChain Runnable that chains fallback chat models + retries.

    Inherits from RunnableSerializable so LangChain / LangGraph
    recognises it as a proper Runnable in every code path.
    """

    primary: Any = None
    fallbacks: List[Any] = []

    def __init__(self, primary, fallbacks):
        super().__init__(primary=primary, fallbacks=list(fallbacks or []))

    def _ordered(self, models=None):
        """Chain members, working models first.

        A model that failed recently is moved to the back so the request
        does not pay its timeout again on every call.
        """
        if models is None:
            models = [self.primary] + list(self.fallbacks)
        hot = [m for m in models if not _is_cooling(_model_key(m))]
        cold = [m for m in models if _is_cooling(_model_key(m))]
        return hot + cold

    def _chain(self, models=None):
        if models is None:
            models = [self.primary] + list(self.fallbacks)
        if not models:
            raise RuntimeError("No models available")
        p, *rest = models
        # Fail over to the next model/provider instead of retrying the
        # same one: retried models that are busy (503) or retired (404)
        # otherwise burned the whole time budget before the request had
        # a chance to succeed.
        if rest:
            return p.with_fallbacks(rest, exceptions_to_handle=(Exception,))
        return p.with_retry(stop_after_attempt=2,
                            wait_exponential_jitter=True)

    def bind_tools(self, tools, **kw):
        def _safe_bind(llm):
            try:
                return llm.bind_tools(tools, **kw)
            except Exception:
                return llm
        bound = [_safe_bind(self.primary)]
        bound += [_safe_bind(f) for f in self.fallbacks]
        return self._chain(bound)

    def invoke(self, input, config=None, **kwargs):
        last = None
        for model in self._ordered():
            try:
                return model.invoke(input, config=config, **kwargs)
            except Exception as e:  # noqa: BLE001
                _mark_cooling(_model_key(model))
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    async def ainvoke(self, input, config=None, **kwargs):
        last = None
        for model in self._ordered():
            try:
                return await model.ainvoke(input, config=config, **kwargs)
            except Exception as e:  # noqa: BLE001
                _mark_cooling(_model_key(model))
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    def stream(self, input, config=None, **kwargs):
        last = None
        for model in self._ordered():
            try:
                yield from model.stream(input, config=config, **kwargs)
                return
            except Exception as e:  # noqa: BLE001
                _mark_cooling(_model_key(model))
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")

    async def astream(self, input, config=None, **kwargs):
        last = None
        for model in self._ordered():
            try:
                async for chunk in model.astream(input, config=config, **kwargs):
                    yield chunk
                return
            except Exception as e:  # noqa: BLE001
                _mark_cooling(_model_key(model))
                last = e
        if last is not None:
            raise last
        raise RuntimeError("No models available")


def _router_models(cfg, temperature, limit=24):
    """Build the models of the task router.

    Every model of every provider that is switched on gets a LangChain
    object.  Building one costs nothing (the network is only used when
    the model answers), and it lets the router switch between them
    without building anything in the middle of a request.
    """
    from core import router as router_mod
    out = []
    infos = dict(cfg.get("providers") or {})
    for cand in router_mod.candidates(cfg):
        info = infos.get(cand.provider) or {}
        if cand.tier == "special":
            # A speech or image model cannot answer a chat.
            continue
        try:
            llm = _build_one(cand.provider, info, temperature, cand.model)
        except Exception:
            continue
        out.append((llm, cand))
        if len(out) >= limit:
            break
    return out


def build_llm(temperature=0.7, model=None):
    cfg = config.load()
    model = model or cfg.get("active_model", "auto")
    active = config.active_providers()

    if not active:
        url = os.getenv("FREELMAPI_URL", "http://127.0.0.1:31415")
        key = os.getenv("FREELMAPI_KEY", "")
        if not key:
            raise RuntimeError(
                "No providers. Open Settings to add one.")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model or "auto", base_url=f"{url}/v1",
                          api_key=key, temperature=temperature,
                          timeout=90, max_retries=0)

    # No model was pinned: Mia picks the one that fits the question.
    if not model or model == "auto":
        routed = _router_models(cfg, temperature)
        if routed:
            return _TaskRouter(routed)

    llms, errors = [], []
    for name, info in active:
        try:
            m = model_for_provider(name, info, model)
            llms.append(_build_one(name, info, temperature, m))
            # Same-provider fallbacks (retired models, 404s, …).
            llms.extend(_model_fallbacks(name, info, temperature, m))
        except Exception as e:
            errors.append(f"{name}: {e}")

    if not llms:
        raise RuntimeError("All providers failed: " + "; ".join(errors))
    return llms[0] if len(llms) == 1 else _Fallback(llms[0], llms[1:])


def router_online(ttl=30):
    """Check if FreeLLMAPI router is online, cached for ttl seconds."""
    import time
    cfg = config.load()
    fp = cfg["providers"].get("freellmapi")
    if not fp or not fp.get("key"):
        return False
    now = time.time()
    last = router_online._t
    if last and (now - last) < ttl:
        return router_online._result
    try:
        import requests
        url = fp.get("url", "http://127.0.0.1:31415/v1").rstrip("/")
        r = requests.get(f"{url}/models",
                         headers={"Authorization": f"Bearer {fp['key']}"},
                         timeout=3)
        router_online._result = r.status_code == 200
    except Exception:
        router_online._result = False
    router_online._t = now
    return router_online._result

router_online._t = 0
router_online._result = False