from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache
import json
import time
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.query_executor import QueryExecutorService
from app.application.use_cases import ChatUseCase
from app.core.logging import get_logger
from app.core.security import verify_api_key
from app.db.base import get_async_session
from app.infrastructure.llm.fallback_chain import build_fallback_chain
from app.infrastructure.repositories.eav_repository import EAVRepository
from app.schemas.chat import ChatRequest, ChatResponse

logger = get_logger(__name__)
router = APIRouter()


@lru_cache
def get_chat_use_case() -> ChatUseCase:
    """Dependency provider for ChatUseCase singleton."""
    llm_provider = build_fallback_chain()
    eav_repo = EAVRepository()
    query_executor = QueryExecutorService()
    return ChatUseCase(
        llm_provider=llm_provider,
        eav_repo=eav_repo,
        query_executor=query_executor,
    )


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(verify_api_key)],
)
async def handle_chat_question(
    chat_request: ChatRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    chat_use_case: Annotated[ChatUseCase, Depends(get_chat_use_case)],
) -> ChatResponse:
    """
    Accept a natural language banking question and return an answer using ChatUseCase.
    """
    start_time = time.perf_counter()
    session_id = chat_request.session_id or str(uuid.uuid4())

    logger.info(
        "chat_request_received",
        question_preview=chat_request.question[:80],
        session_id=session_id,
    )

    result = await chat_use_case.handle(
        question=chat_request.question,
        session=session,
        session_id=session_id,
    )

    processing_time_ms = (time.perf_counter() - start_time) * 1000

    logger.info(
        "chat_request_completed",
        session_id=session_id,
        rows_returned=result.query_result.row_count if result.query_result else 0,
        processing_time_ms=round(processing_time_ms, 2),
    )

    return ChatResponse(
        answer=result.answer,
        predicate_used=result.predicate_used,
        query_result=result.query_result,
        session_id=session_id,
        processing_time_ms=round(processing_time_ms, 2),
    )


@router.post(
    "/chat/stream",
    dependencies=[Depends(verify_api_key)],
)
async def handle_chat_question_stream(
    chat_request: ChatRequest,
    session: Annotated[AsyncSession, Depends(get_async_session)],
    chat_use_case: Annotated[ChatUseCase, Depends(get_chat_use_case)],
) -> StreamingResponse:
    """
    Stream the natural language answer token-by-token.
    First yields metadata (predicate_used, query_result) as a JSON chunk,
    followed by token updates.
    """
    session_id = chat_request.session_id or str(uuid.uuid4())

    logger.info(
        "chat_stream_request_received",
        question_preview=chat_request.question[:80],
        session_id=session_id,
    )

    predicate, query_result, token_generator = await chat_use_case.handle_stream(
        question=chat_request.question,
        session=session,
        session_id=session_id,
    )

    async def sse_generator() -> AsyncIterator[str]:
        # 1. Yield metadata chunk first — use mode='json' so enums become their string values
        metadata = {
            "type": "metadata",
            "session_id": session_id,
            "predicate": predicate.model_dump(mode="json") if predicate else None,
            "query_result": query_result.model_dump(mode="json")
            if query_result
            else None,
        }
        yield f"data: {json.dumps(metadata)}\n\n"

        # 2. Yield token chunks
        async for token in token_generator:
            chunk = {
                "type": "token",
                "token": token,
            }
            yield f"data: {json.dumps(chunk)}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")

