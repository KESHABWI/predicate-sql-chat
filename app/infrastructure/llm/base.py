"""
LLMProvider Protocol — the interface all provider adapters must implement.

Design
------
Providers are Strategy objects behind a common interface. The FallbackChain
(Chain of Responsibility) holds a sequence of providers and delegates to the
next whenever a provider raises ProviderUnavailableError.

Adding a new provider
---------------------
1. Create a new module (e.g. anthropic_provider.py) implementing LLMProvider.
2. Add it to the FallbackChain factory in fallback_chain.py.
3. No changes required to callers (use_cases.py, workflow nodes, etc.).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

from app.domain.predicates import PredicateExpression, QueryResult


@runtime_checkable
class LLMProvider(Protocol):
    """
    Common interface for all LLM provider adapters.

    Every method must raise ProviderUnavailableError (from app.core.exceptions)
    on any provider-side failure (rate limit, connection error, auth error).
    The FallbackChain catches only ProviderUnavailableError — all other
    exceptions propagate upward as bugs.
    """

    async def generate_predicate(
        self,
        question: str,
        schema: str,
    ) -> PredicateExpression | None:
        """
        Convert a natural language question + DB schema into a PredicateExpression.

        Returns None if the question is outside banking scope (cannot_answer flag).
        Raises ProviderUnavailableError on any provider-side failure.
        """
        ...

    async def generate_response(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> str:
        """
        Generate a natural language answer from structured query results.

        Raises ProviderUnavailableError on any provider-side failure.
        """
        ...

    def generate_response_stream(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> AsyncIterator[str]:
        """
        Stream a natural language answer from structured query results token-by-token.

        Raises ProviderUnavailableError on any provider-side failure.
        """
        ...

    async def chat(self, question: str) -> str:
        """
        General conversational fallback (no DB query involved).

        Used when generate_predicate returns None (out-of-scope questions,
        greetings, general banking concepts).
        Raises ProviderUnavailableError on any provider-side failure.
        """
        ...

    def chat_stream(self, question: str) -> AsyncIterator[str]:
        """
        Stream a general conversational response token-by-token.

        Raises ProviderUnavailableError on any provider-side failure.
        """
        ...
