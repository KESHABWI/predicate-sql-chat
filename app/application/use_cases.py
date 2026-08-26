"""
ChatUseCase — orchestrates the full NL → Predicate → Query → Answer pipeline.

This is the single entrypoint for both the FastAPI route and the terminal
chat loop.  It encapsulates the LangGraph workflow invocation, session
lifecycle management, and request context logging.

The use case:
  1. Binds structlog correlation IDs for the request.
  2. Invokes the compiled LangGraph workflow with the session via configurable.
  3. Returns a ChatUseCaseResult with the answer, predicate, and query result.
  4. Clears the structlog context in a finally block.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.query_executor import QueryExecutorService
from app.application.workflow.graph import build_chat_graph
from app.core.exceptions import RepositoryError
from app.core.logging import bind_request_context, clear_request_context, get_logger
from app.domain.predicates import PredicateExpression, QueryResult
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.chat_history_repository import (
    ChatHistoryRepository,
)
from app.infrastructure.repositories.eav_repository import EAVRepository

logger = get_logger(__name__)


@dataclass(frozen=True)
class ChatUseCaseResult:
    """Typed result returned by ChatUseCase.handle()."""

    answer: str
    predicate_used: PredicateExpression | None
    query_result: QueryResult | None
    error: str | None = None


class ChatUseCase:
    """
    Orchestrates the chat pipeline via the LangGraph workflow.

    Instantiate once (at startup) and call handle() per request.
    The graph is compiled once in __init__ and reused across requests.
    """

    def __init__(
        self,
        llm_provider: LLMProvider,
        eav_repo: EAVRepository,
        query_executor: QueryExecutorService,
    ) -> None:
        self._llm_provider = llm_provider
        self._eav_repo = eav_repo
        self._query_executor = query_executor
        self._chat_history_repo = ChatHistoryRepository()
        self._graph = build_chat_graph(llm_provider, eav_repo, query_executor)

    async def _persist_chat_history(
        self,
        session: AsyncSession,
        session_id: str,
        messages: list[tuple[str, str]],
    ) -> None:
        """Persist message pairs into chat history repository safely."""
        try:
            session_uuid = uuid.UUID(session_id)
            await self._chat_history_repo.create_messages(
                session,
                session_uuid,
                messages,
            )
        except (RepositoryError, ValueError, SQLAlchemyError) as exc:
            logger.warning("failed_to_persist_chat_history", error=str(exc))

    def _stream_chunks(
        self,
        question: str,
        predicate: PredicateExpression | None,
        query_result: QueryResult | None,
    ) -> AsyncIterator[str]:
        """Return the appropriate async stream based on predicate and query result."""
        if predicate is None or query_result is None:
            return self._llm_provider.chat_stream(question)

        if query_result.row_count == 0:
            async def _empty_result_stream() -> AsyncIterator[str]:
                yield "I could not find any data matching your question."

            return _empty_result_stream()

        return self._llm_provider.generate_response_stream(
            question=question,
            predicate=predicate,
            result=query_result,
        )

    async def handle(
        self,
        question: str,
        session: AsyncSession,
        session_id: str,
    ) -> ChatUseCaseResult:
        """
        Run the full pipeline for one user question.

        Parameters
        ----------
        question : str
            The user's natural language banking question.
        session : AsyncSession
            The database session for this request (managed by the caller).
        session_id : str
            UUID string for correlation logging.

        Returns
        -------
        ChatUseCaseResult
            Always returns a result — errors are surfaced via the error field,
            never raised to the caller.
        """
        bind_request_context(session_id=session_id, question_preview=question)

        try:
            logger.info("use_case_started")

            final_state = await self._graph.ainvoke(
                {
                    "question": question,
                    "session_id": session_id,
                },
                config={"configurable": {"session": session}},
            )

            if final_state.get("error"):
                logger.error(
                    "use_case_completed_with_error", error=final_state["error"]
                )
                return ChatUseCaseResult(
                    answer=(
                        "I'm sorry, I encountered an issue processing your request. "
                        "Please try again."
                    ),
                    predicate_used=final_state.get("predicate"),
                    query_result=final_state.get("query_result"),
                    error=final_state["error"],
                )

            query_result = final_state.get("query_result")
            answer = final_state.get("answer", "No answer generated.")

            # Save to chat history
            await self._persist_chat_history(
                session,
                session_id,
                [("user", question), ("assistant", answer)],
            )

            logger.info(
                "use_case_completed",
                has_predicate=final_state.get("predicate") is not None,
                row_count=query_result.row_count if query_result else 0,
            )

            return ChatUseCaseResult(
                answer=answer,
                predicate_used=final_state.get("predicate"),
                query_result=final_state.get("query_result"),
            )

        finally:
            clear_request_context()

    async def handle_stream(
        self,
        question: str,
        session: AsyncSession,
        session_id: str,
    ) -> tuple[PredicateExpression | None, QueryResult | None, AsyncIterator[str]]:
        """
        Run the pipeline up to query execution, and return an async token generator.
        Surfaces the predicate and query results immediately, while streaming
        the final answer response.
        """
        bind_request_context(session_id=session_id, question_preview=question)

        logger.info("use_case_stream_started")

        # Invoke the graph with stream=True so the response node is bypassed
        final_state = await self._graph.ainvoke(
            {
                "question": question,
                "session_id": session_id,
            },
            config={"configurable": {"session": session, "stream": True}},
        )

        if final_state.get("error"):
            async def error_stream() -> AsyncIterator[str]:
                yield f"Error: {final_state['error']}"

            return None, None, error_stream()

        predicate = final_state.get("predicate")
        query_result = final_state.get("query_result")

        # Generate stream
        async def response_stream_generator() -> AsyncIterator[str]:
            """Async generator that streams LLM response tokens and persists the full answer."""
            response_chunks: list[str] = []
            try:
                stream_iter = self._stream_chunks(question, predicate, query_result)
                async for chunk in stream_iter:
                    response_chunks.append(chunk)
                    yield chunk

                full_response = "".join(response_chunks)
                await self._persist_chat_history(
                    session,
                    session_id,
                    [("user", question), ("assistant", full_response)],
                )
            finally:
                clear_request_context()

        return predicate, query_result, response_stream_generator()

