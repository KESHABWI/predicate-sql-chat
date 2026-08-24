"""
Groq LLM provider adapter.

Implements the LLMProvider Protocol using langchain-groq.
Raises ProviderUnavailableError on any Groq-side failure so the FallbackChain
can transparently route to the next provider.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.core.config import get_settings
from app.core.exceptions import ProviderUnavailableError
from app.core.logging import get_logger
from app.domain.predicates import PredicateExpression, QueryResult
from app.infrastructure.llm.prompts import (
    CHAT_SYSTEM_PROMPT,
    PREDICATE_SYSTEM_PROMPT,
    RESPONSE_SYSTEM_PROMPT,
)
from app.infrastructure.llm.structured_output import PredicateExpressionStructured

logger = get_logger(__name__)
_PROVIDER_NAME = "groq"


class GroqProvider:
    """Groq (llama-3.3-70b-versatile) LLM provider adapter."""

    def __init__(self) -> None:
        settings = get_settings()
        api_key = settings.groq_api_key or None
        self._predicate_chain = ChatGroq(
            model=settings.groq_model,
            api_key=api_key,  # type: ignore[arg-type]
            temperature=0,
        ).with_structured_output(PredicateExpressionStructured)

        self._chat_llm = ChatGroq(
            model=settings.groq_model,
            api_key=api_key,  # type: ignore[arg-type]
            temperature=0.3,
        )

    async def generate_predicate(
        self,
        question: str,
        schema: str,
    ) -> PredicateExpression | None:
        """Convert question + schema into a PredicateExpression via Groq."""
        messages = [
            SystemMessage(content=PREDICATE_SYSTEM_PROMPT),
            HumanMessage(content=_build_predicate_prompt(question, schema)),
        ]
        try:
            raw_output = await self._predicate_chain.ainvoke(messages)
            if isinstance(raw_output, dict):
                structured = PredicateExpressionStructured(**raw_output)
            elif isinstance(raw_output, PredicateExpressionStructured):
                structured = raw_output
            else:
                return None

            if structured.cannot_answer:
                logger.warning(
                    "groq_cannot_answer",
                    reason=structured.cannot_answer_reason,
                )
                return None
            return structured.to_predicate_expression()
        except Exception as exc:
            raise ProviderUnavailableError(_PROVIDER_NAME, exc) from exc

    async def generate_response(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> str:
        """Generate a natural language answer from query results via Groq."""
        messages = [
            SystemMessage(content=RESPONSE_SYSTEM_PROMPT),
            HumanMessage(content=_build_response_prompt(question, predicate, result)),
        ]
        try:
            response = await self._chat_llm.ainvoke(messages)
            return str(response.content).strip()
        except Exception as exc:
            raise ProviderUnavailableError(_PROVIDER_NAME, exc) from exc

    async def generate_response_stream(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> AsyncIterator[str]:
        """Stream a natural language answer from query results via Groq."""
        messages = [
            SystemMessage(content=RESPONSE_SYSTEM_PROMPT),
            HumanMessage(content=_build_response_prompt(question, predicate, result)),
        ]
        try:
            async for chunk in self._chat_llm.astream(messages):
                yield str(chunk.content)
        except Exception as exc:
            raise ProviderUnavailableError(_PROVIDER_NAME, exc) from exc

    async def chat(self, question: str) -> str:
        """General conversational response via Groq."""
        messages = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT),
            HumanMessage(content=question),
        ]
        try:
            response = await self._chat_llm.ainvoke(messages)
            return str(response.content).strip()
        except Exception as exc:
            raise ProviderUnavailableError(_PROVIDER_NAME, exc) from exc

    async def chat_stream(self, question: str) -> AsyncIterator[str]:
        """Stream conversational response via Groq."""
        messages = [
            SystemMessage(content=CHAT_SYSTEM_PROMPT),
            HumanMessage(content=question),
        ]
        try:
            async for chunk in self._chat_llm.astream(messages):
                yield str(chunk.content)
        except Exception as exc:
            raise ProviderUnavailableError(_PROVIDER_NAME, exc) from exc


# ── Prompt builders ────────────────────────────────────────────────────────


def _build_predicate_prompt(question: str, schema: str) -> str:
    return (
        f"SCHEMA:\n{schema}\n\n"
        f"QUESTION:\n{question}\n\n"
        "Fill the predicate using only this schema."
    )


def _build_response_prompt(
    question: str,
    predicate: PredicateExpression,
    result: QueryResult,
) -> str:
    return (
        f"CUSTOMER QUESTION:\n{question}\n\n"
        f"DATA RETRIEVED ({result.row_count} rows from {predicate.table} table):\n"
        f"{json.dumps(result.rows, indent=2)}\n\n"
        "Answer the customer's question using only this data."
    )
