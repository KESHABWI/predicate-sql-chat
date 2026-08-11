"""
LangGraph workflow node functions.

Each node has ONE responsibility and reads/writes ONLY its declared state keys.
Nodes receive dependencies (LLM provider, repositories, executor) via closures
from the graph builder — not via global singletons.

Node responsibilities:
  load_schema_node      → reads question; writes schema_description
  parse_predicate_node  → reads question, schema_description; writes predicate
  validate_predicate_node → reads predicate; writes predicate (validated) or error
  execute_query_node    → reads predicate; writes query_result or error
  generate_response_node → reads question, predicate, query_result; writes answer
"""

from __future__ import annotations

from typing import Callable, Awaitable

from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.query_executor import QueryExecutorService
from app.application.workflow.state import ChatState
from app.core.exceptions import (
    NoValidProviderError,
    QueryExecutionError,
)
from app.core.logging import get_logger
from app.domain.specifications import PREDICATE_VALID_SPEC
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.eav_repository import EAVRepository

logger = get_logger(__name__)


def _get_session(config: RunnableConfig) -> AsyncSession:
    """Extract the AsyncSession injected via RunnableConfig.configurable."""
    session = (config.get("configurable") or {}).get("session")
    if session is None:
        raise RuntimeError(
            "No AsyncSession found in RunnableConfig['configurable']['session']. "
            "Ensure the graph is invoked with config={'configurable': {'session': session}}."
        )
    return session


# ── Node factory functions ─────────────────────────────────────────────────
# Each factory captures dependencies via closure and returns the node callable.


def make_load_schema_node(
    eav_repo: EAVRepository,
) -> Callable[[ChatState, RunnableConfig], Awaitable[dict]]:
    """Returns a node that loads the EAV schema description and Knowledge Graph schema."""

    async def load_schema_node(state: ChatState, config: RunnableConfig) -> dict:
        session = _get_session(config)
        try:
            schema = await eav_repo.get_schema_description(session)
            kg_schema = await eav_repo.get_knowledge_graph_schema(session)
            return {"schema_description": schema, "kg_schema": kg_schema}
        except Exception as exc:
            logger.error("load_schema_node_failed", error=str(exc))
            return {"error": f"Failed to load schema: {exc}"}

    return load_schema_node


def make_parse_predicate_node(
    llm_provider: LLMProvider,
) -> Callable[[ChatState, RunnableConfig], Awaitable[dict]]:
    """Returns a node that converts a natural language question into a PredicateExpression."""

    async def parse_predicate_node(state: ChatState, config: RunnableConfig) -> dict:
        question = state.get("question", "")
        schema = state.get("schema_description", "")
        last_error = state.get("last_error")

        if not schema:
            return {"error": "Schema description is empty — cannot parse predicate."}

        # Inject error feedback if retrying
        prompt_schema = schema
        if last_error:
            prompt_schema += f"\n\n[SELF-CORRECTION FEEDBACK]: Previous predicate failed with error: '{last_error}'. Please adjust field names, table, or conditions to be compatible with the schema."

        try:
            predicate = await llm_provider.generate_predicate(question, prompt_schema)
            logger.info(
                "parse_predicate_node_complete",
                has_predicate=predicate is not None,
                is_retry=bool(last_error),
            )
            return {"predicate": predicate}
        except NoValidProviderError as exc:
            logger.error("parse_predicate_node_no_provider", error=str(exc))
            return {"error": str(exc)}

    return parse_predicate_node


def make_validate_predicate_node() -> Callable[
    [ChatState, RunnableConfig], Awaitable[dict]
]:
    """Returns a node that validates the predicate via Specification pattern."""

    async def validate_predicate_node(
        state: ChatState,
        config: RunnableConfig,  # noqa: ARG001
    ) -> dict:
        predicate = state.get("predicate")

        if predicate is None:
            # None is valid — means the question was out of scope
            return {}

        if not PREDICATE_VALID_SPEC.is_satisfied_by(predicate):
            reason = PREDICATE_VALID_SPEC.reason(predicate)
            logger.warning("validate_predicate_node_failed", reason=reason)
            return {
                "last_error": f"Predicate validation failed: {reason}",
                "predicate": None,
            }

        return {}

    return validate_predicate_node


def make_execute_query_node(
    query_executor: QueryExecutorService,
) -> Callable[[ChatState, RunnableConfig], Awaitable[dict]]:
    """Returns a node that executes the validated predicate against the database."""

    async def execute_query_node(state: ChatState, config: RunnableConfig) -> dict:
        predicate = state.get("predicate")
        if predicate is None:
            # No predicate — out-of-scope question, skip DB query
            return {"query_result": None}

        session = _get_session(config)

        try:
            query_result = await query_executor.execute(predicate, session)
            logger.info(
                "execute_query_node_complete",
                row_count=query_result.row_count,
            )
            return {"query_result": query_result, "last_error": None}
        except QueryExecutionError as exc:
            logger.error("execute_query_node_failed", error=str(exc))
            return {"last_error": str(exc), "query_result": None}

    return execute_query_node


def make_reflect_and_retry_node() -> Callable[
    [ChatState, RunnableConfig], Awaitable[dict]
]:
    """Returns a node that increments retry count and prepares self-correction state."""

    async def reflect_and_retry_node(
        state: ChatState,
        config: RunnableConfig,  # noqa: ARG001
    ) -> dict:
        current_retries = state.get("retry_count", 0)
        logger.info("reflect_and_retry_triggered", retry_count=current_retries + 1)
        return {"retry_count": current_retries + 1}

    return reflect_and_retry_node


def make_generate_response_node(
    llm_provider: LLMProvider,
) -> Callable[[ChatState, RunnableConfig], Awaitable[dict]]:
    """
    Returns a node that generates a natural language answer.

    Handles three cases:
      - query_result is None → out-of-scope; use conversational chat()
      - query_result.row_count == 0 → found nothing; return static message
      - query_result has rows → call generate_response()
    """

    async def generate_response_node(state: ChatState, config: RunnableConfig) -> dict:
        # If stream=True config is passed, bypass response generation (handled by Use Case handle_stream)
        configurable = config.get("configurable") or {}
        if configurable.get("stream"):
            return {"answer": ""}

        question = state.get("question", "")
        predicate = state.get("predicate")
        query_result = state.get("query_result")

        try:
            if predicate is None or query_result is None:
                answer = await llm_provider.chat(question)
            elif query_result.row_count == 0:
                answer = "I could not find any data matching your question."
            else:
                answer = await llm_provider.generate_response(
                    question=question,
                    predicate=predicate,
                    result=query_result,
                )
            return {"answer": answer}
        except NoValidProviderError as exc:
            logger.error("generate_response_node_no_provider", error=str(exc))
            return {"answer": "I'm sorry, I'm unable to generate a response right now."}

    return generate_response_node
