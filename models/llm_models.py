"""
LLM Models Configuration

Provides language model instances and tools with lazy initialization
and configurable parameters.

Optimized for low-resource servers with:
- Lazy initialization of model instances
- Configurable model parameters
- Connection pooling and reuse
- Comprehensive error handling

Usage:
    >>> from models.llm_models import get_llm, llm
    >>> response = llm.invoke("Hello")
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from langchain_core.caches import InMemoryCache
from langchain_core.language_models import BaseChatModel

from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from models.inference_engine import local_inference_engine
from models.local_rag_policy import bounded_local_rag, control_kwargs
from models.scheduled_chat_model import ScheduledChatOpenAI as ChatOpenAI
from utils.env_utils import (
    LLM_API_DIALECT,
    LLM_MAX_RETRIES,
    LLM_MAX_TOKENS,
    LLM_MODEL,
    LLM_REASONING_EFFORT,
    LLM_TEMPERATURE,
    LLM_TIMEOUT,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
)

# LLM response cache — avoids re-calling the API for identical prompts
_llm_cache = InMemoryCache()
from utils.log_utils import log

__all__ = [
    "LLMConfig",
    "get_llm",
    "get_web_search_tool",
]


# =============================================================================
# Configuration
# =============================================================================


@dataclass
class LLMConfig:
    """
    Configuration for language models.

    Optimized for low-resource servers with conservative defaults.
    """

    # Model settings
    model_name: str = field(default_factory=lambda: LLM_MODEL)
    temperature: float = LLM_TEMPERATURE
    max_tokens: int = LLM_MAX_TOKENS
    timeout: float = LLM_TIMEOUT
    max_retries: int = LLM_MAX_RETRIES
    ollama_token_limit_compat: bool | None = None

    # API settings
    api_key: str | None = None
    base_url: str | None = None
    reasoning_effort: str | None = field(default_factory=lambda: LLM_REASONING_EFFORT)
    api_dialect: str = field(default_factory=lambda: LLM_API_DIALECT)

    def __post_init__(self):
        if self.api_dialect not in ("openai", "ollama"):
            raise ValueError("LLM_API_DIALECT must be openai or ollama")
        if self.api_key is None:
            self.api_key = OPENAI_API_KEY or "ollama"
        if self.base_url is None:
            self.base_url = OPENAI_BASE_URL or "http://localhost:11434/v1"
        if self.ollama_token_limit_compat is None:
            self.ollama_token_limit_compat = rag_enabled(
                "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", endpoint=self.base_url, model=self.model_name
            )


@dataclass
class WebSearchConfig:
    """Configuration for web search tool."""

    max_results: int = 2
    api_key: str | None = None

    def __post_init__(self):
        if self.api_key is None:
            self.api_key = os.environ.get("TAVILY_API_KEY")


# =============================================================================
# Model Factories
# =============================================================================


class _OllamaChatOpenAI(ChatOpenAI):
    """Serialize the provider's max_tokens key after invocation options merge."""

    def _get_request_payload(self, input_, *, stop=None, **kwargs):
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        if "max_completion_tokens" in payload:
            payload["max_tokens"] = payload.pop("max_completion_tokens")
        return payload


def _model_class(config: LLMConfig):
    engine = local_inference_engine(config.base_url)
    if config.api_dialect == "ollama" or (engine == "ollama" and config.ollama_token_limit_compat):
        return _OllamaChatOpenAI
    return ChatOpenAI


def llm_reasoning_kwargs(effort: str | None) -> dict[str, str]:
    """Omit unset or unsupported provider reasoning options."""
    if effort is None:
        return {}
    if effort in ("none", "low", "medium", "high"):
        return {"reasoning_effort": effort}
    log.warning("Invalid LLM_REASONING_EFFORT; provider option omitted")
    return {}


# Global instances (lazy loaded)
_llm_instance: BaseChatModel | None = None
_web_search_instance = None


def get_llm(config: LLMConfig | None = None) -> BaseChatModel:
    """
    Get or create the LLM instance.

    Uses singleton pattern for efficiency - same instance is reused.

    Args:
        config: Optional configuration (uses defaults if not provided)

    Returns:
        ChatOpenAI instance

    Example:
        >>> llm = get_llm()
        >>> response = llm.invoke("Hello")
    """
    global _llm_instance

    if _llm_instance is None or config is not None:
        cfg = config or LLMConfig()

        log.info(f"Creating LLM instance: model={cfg.model_name}")

        _llm_instance = _model_class(cfg)(
            model=cfg.model_name,
            temperature=cfg.temperature,
            max_tokens=cfg.max_tokens,
            timeout=cfg.timeout,
            max_retries=0 if bounded_local_rag(cfg) else cfg.max_retries,
            api_key=cfg.api_key,
            base_url=cfg.base_url,
            cache=_llm_cache,
            **llm_reasoning_kwargs(cfg.reasoning_effort),
        )

        log.debug("LLM instance created successfully")

    return _llm_instance


def bind_task_policy(runnable, purpose: str, *, source, no_think: bool | None = None):
    """Apply opt-in local model options after structured-output construction."""
    if purpose in {"intent", "planning", "agent", "grade", "rewrite"}:
        policy = control_kwargs(source)
        if policy:
            return runnable.bind(**policy)
    identity = model_identity(source)
    if purpose in {"agent", "rewrite"}:
        from core.prompts.domain_profile import personal_rag_enabled

        if not personal_rag_enabled("PERSONAL_RAG_CONTROL_ENABLED", **identity):
            return runnable
    if purpose not in {"intent", "grade", "fast", "judge", "generate", "agent", "rewrite"}:
        return runnable
    flag = {
        "agent": "PERSONAL_RAG_CONTROL_ENABLED",
        "rewrite": "PERSONAL_RAG_CONTROL_ENABLED",
        "fast": "FAST_LLM_NO_THINK_ENABLED",
        "generate": "DEEP_EVIDENCE_LED_GENERATION_ENABLED",
        "judge": "JUDGE_LLM_NO_THINK_ENABLED",
    }.get(purpose, "CONTROL_LLM_NO_THINK_ENABLED")
    if no_think is None:
        no_think = rag_enabled(flag, **identity)
    token_compat = rag_enabled("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", **identity)
    if not (no_think or token_compat):
        return runnable
    try:
        engine = local_inference_engine(getattr(source, "openai_api_base", ""))
        if engine is None:
            return runnable
        from langchain_core.runnables import RunnableLambda
        from openai import BadRequestError

        from core import request_budget as work

        options = {"reasoning_effort": "none"} if no_think else {}
        limit = getattr(source, "max_tokens", None)
        if (
            engine == "ollama"
            and token_compat
            and purpose != "judge"
            and not isinstance(source, _OllamaChatOpenAI)
            and type(limit) is int
            and limit > 0
        ):
            body = dict(getattr(source, "extra_body", None) or {})
            body.setdefault("max_tokens", limit)
            options["extra_body"] = body
        if not options:
            return runnable
        if purpose == "judge":
            return runnable.bind(**options)

        def active_input(value):
            work.check_active()
            return value

        legacy = RunnableLambda(active_input) | runnable
        return runnable.bind(**options).with_fallbacks(
            [legacy], exceptions_to_handle=(BadRequestError,)
        )
    except Exception as exc:
        log.warning("Task model policy unavailable: {}", type(exc).__name__)
        return runnable


def get_web_search_tool(config: WebSearchConfig | None = None):
    """
    Get or create the web search tool instance.

    Args:
        config: Optional configuration (uses defaults if not provided)

    Returns:
        TavilySearch instance
    """
    global _web_search_instance

    if _web_search_instance is None or config is not None:
        try:
            from langchain_tavily import TavilySearch

            cfg = config or WebSearchConfig()

            log.info(f"Creating web search tool: max_results={cfg.max_results}")

            _web_search_instance = TavilySearch(
                max_results=cfg.max_results,
                tavily_api_key=cfg.api_key,
            )

            log.debug("Web search tool created successfully")

        except ImportError:
            log.warning("langchain_tavily not installed, web search unavailable")
            return None

    return _web_search_instance


def reset_llm():
    """Reset the LLM instance (useful for testing or reconfiguration)."""
    global _llm_instance
    _llm_instance = None
    log.debug("LLM instance reset")


def reset_web_search():
    """Reset the web search instance."""
    global _web_search_instance
    _web_search_instance = None
    log.debug("Web search instance reset")


# =============================================================================
# Convenience functions
# =============================================================================


def create_custom_llm(
    model_name: str = LLM_MODEL, temperature: float = LLM_TEMPERATURE, **kwargs
) -> BaseChatModel:
    """
    Create a custom LLM instance with specified parameters.

    This always creates a new instance, unlike get_llm which reuses.

    Args:
        model_name: Model to use
        temperature: Sampling temperature
        **kwargs: Additional ChatOpenAI parameters

    Returns:
        New ChatOpenAI instance
    """
    config = LLMConfig(model_name=model_name, temperature=temperature, **kwargs)

    return _model_class(config)(
        model=config.model_name,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        timeout=config.timeout,
        max_retries=0 if bounded_local_rag(config) else config.max_retries,
        api_key=config.api_key,
        base_url=config.base_url,
        **llm_reasoning_kwargs(config.reasoning_effort),
    )


# =============================================================================
# CLI for testing
# =============================================================================

if __name__ == "__main__":
    print("Testing LLM connection...")

    try:
        # Test basic invocation
        response = get_llm().invoke("Say 'Hello' in one word.")
        print(f"Response: {response.content}")
        print("\nLLM connection successful!")

    except Exception as e:
        print(f"LLM connection failed: {e}")
