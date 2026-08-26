"""
FallbackChain — Chain of Responsibility for LLM providers.

How it works
------------
Providers are tried left-to-right in the configured order.  Each link
catches ONLY ProviderUnavailableError — all other exceptions are bugs
and propagate upward untouched.

If every provider fails with ProviderUnavailableError, NoValidProviderError
is raised so the caller can return a graceful "service unavailable" response.

Configuration
-------------
Provider order is driven by Settings.llm_fallback_order, an env var:

    LLM_FALLBACK_ORDER=groq,gemini,ollama

Unknown provider names in the list are silently skipped with a warning.
This means removing a provider from the list at runtime requires only an
env var change — no code changes.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.core.config import get_settings
from app.core.exceptions import NoValidProviderError, ProviderUnavailableError
from app.core.logging import get_logger
from app.domain.predicates import PredicateExpression, QueryResult
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.llm.gemini_provider import GeminiProvider
from app.infrastructure.llm.groq_provider import GroqProvider
from app.infrastructure.llm.ollama_provider import OllamaProvider
from app.infrastructure.llm.simulated_provider import SimulatedProvider

logger = get_logger(__name__)

# Registry: name → constructor.  Adding a provider requires one entry here.
_PROVIDER_REGISTRY: dict[str, type] = {
    "groq": GroqProvider,
    "gemini": GeminiProvider,
    "ollama": OllamaProvider,
    "simulated": SimulatedProvider,
}


class FallbackChain:
    """
    Implements the LLMProvider interface by delegating to an ordered list of
    providers, falling back to the next whenever one raises ProviderUnavailableError.
    """

    def __init__(self, providers: list[LLMProvider]) -> None:
        if not providers:
            raise ValueError("FallbackChain requires at least one provider.")
        self._providers = providers

    async def generate_predicate(
        self,
        question: str,
        schema: str,
    ) -> PredicateExpression | None:
        return await self._try_all(
            "generate_predicate", question=question, schema=schema
        )

    async def generate_response(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> str:
        return await self._try_all(
            "generate_response",
            question=question,
            predicate=predicate,
            result=result,
        )

    async def chat(self, question: str) -> str:
        return await self._try_all("chat", question=question)

    async def generate_response_stream(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> AsyncIterator[str]:
        async for chunk in self._try_all_stream(
            "generate_response_stream",
            question=question,
            predicate=predicate,
            result=result,
        ):
            yield chunk

    async def chat_stream(self, question: str) -> AsyncIterator[str]:
        async for chunk in self._try_all_stream(
            "chat_stream",
            question=question,
        ):
            yield chunk

    async def _try_all(self, method_name: str, **kwargs: Any) -> Any:
        """
        Iterate through providers, catch ProviderUnavailableError, and
        delegate to the next.  Raise NoValidProviderError if all fail.
        """
        last_error: ProviderUnavailableError | None = None

        for provider in self._providers:
            provider_name = type(provider).__name__
            try:
                result = await getattr(provider, method_name)(**kwargs)
                logger.debug(
                    "provider_succeeded",
                    provider=provider_name,
                    method=method_name,
                )
                return result
            except ProviderUnavailableError as exc:
                logger.warning(
                    "provider_unavailable_falling_back",
                    provider=provider_name,
                    method=method_name,
                    reason=str(exc),
                )
                last_error = exc
                continue

        logger.error(
            "all_providers_exhausted",
            method=method_name,
            last_error=str(last_error),
        )
        raise NoValidProviderError()

    async def _try_all_stream(
        self, method_name: str, **kwargs: Any
    ) -> AsyncIterator[str]:
        """
        Iterate through providers for a streaming method, catching ProviderUnavailableError
        and falling back to the next provider.
        """
        last_error: ProviderUnavailableError | None = None

        for provider in self._providers:
            provider_name = type(provider).__name__
            try:
                # We consume from the provider's async generator
                async for chunk in getattr(provider, method_name)(**kwargs):
                    yield chunk
                logger.debug(
                    "provider_stream_succeeded",
                    provider=provider_name,
                    method=method_name,
                )
                return
            except ProviderUnavailableError as exc:
                logger.warning(
                    "provider_stream_unavailable_falling_back",
                    provider=provider_name,
                    method=method_name,
                    reason=str(exc),
                )
                last_error = exc
                continue

        logger.error(
            "all_providers_stream_exhausted",
            method=method_name,
            last_error=str(last_error),
        )
        raise NoValidProviderError()


def _init_provider(name: str) -> LLMProvider | None:
    """Instantiate a provider by name from the registry, returning None on failure."""
    cls = _PROVIDER_REGISTRY.get(name.lower().strip())
    if cls is None:
        logger.warning("unknown_provider_in_fallback_order", name=name)
        return None
    try:
        provider = cls()
        logger.info("provider_registered", name=name)
        return provider
    except (RuntimeError, ValueError, TypeError, KeyError, OSError) as exc:
        logger.warning(
            "provider_init_failed_skipping",
            name=name,
            reason=str(exc),
        )
        return None


def _append_simulated_fallback(
    providers: list[LLMProvider],
    app_env: str,
) -> None:
    """Ensure SimulatedProvider is present in dev mode or as a last-resort fallback."""
    has_simulated = any(isinstance(p, SimulatedProvider) for p in providers)
    if not has_simulated and (app_env == "development" or not providers):
        providers.append(SimulatedProvider())
        logger.info("provider_registered_fallback", name="simulated")


def build_fallback_chain() -> FallbackChain:
    """
    Factory that reads Settings.llm_fallback_order and instantiates providers
    in that order. Unknown names are skipped with a warning.
    """
    settings = get_settings()
    providers: list[LLMProvider] = []

    for name in settings.llm_fallback_order:
        provider = _init_provider(name)
        if provider is not None:
            providers.append(provider)

    _append_simulated_fallback(providers, settings.app_env)

    if not providers:
        raise RuntimeError(
            "No LLM providers could be initialised. "
            "Check LLM_FALLBACK_ORDER and provider credentials."
        )

    return FallbackChain(providers)
