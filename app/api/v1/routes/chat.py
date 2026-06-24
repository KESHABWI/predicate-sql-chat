"""Chat endpoint: accepts natural language questions and returns answers."""

import time
import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.base import get_async_session
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.eav_reader import EAVReader
from app.services.nlp_parser import NLPParser
from app.services.query_executor import QueryExecutor
from app.services.response_generator import ResponseGenerator

logger = get_logger(__name__)
router = APIRouter()

# Singleton service instances
eav_reader    = EAVReader()
nlp_parser    = NLPParser()
query_executor = QueryExecutor()
response_generator = ResponseGenerator()


@router.post("/chat", response_model=ChatResponse)
async def handle_chat_question(
    chat_request: ChatRequest,
    session: AsyncSession = Depends(get_async_session),
) -> ChatResponse:
    """
    Accept a natural language banking question and return an answer.

    Pipeline:
    1. Get schema description from EAV
    2. Parse question into predicate
    3. Execute predicate against database
    4. Generate natural language answer
    """
    start_time = time.perf_counter()
    session_id = chat_request.session_id or str(uuid.uuid4())

    logger.info(
        "chat_request_received",
        question_preview=chat_request.question[:80],
        session_id=session_id,
    )

    # Step 1: Get schema
    schema_description = await eav_reader.get_schema_description(session)
    print("Schema description:", schema_description)  # Debugging output

    # Step 2: Parse question into predicate
    predicate = await nlp_parser.parse(
        question=chat_request.question,
        schema_description=schema_description,
    )

    print("Parsed predicate:", predicate)  # Debugging output

    if predicate is None:
        processing_time_ms = (time.perf_counter() - start_time) * 1000
        return ChatResponse(
            answer="I'm sorry, I cannot answer that question from the available banking data.",
            predicate_used=None,
            query_result=None,
            session_id=session_id,
            processing_time_ms=round(processing_time_ms, 2),
        )

    # Step 3: Execute query
    query_result = await query_executor.execute(predicate, session)

    # Step 4: Generate answer
    answer = await response_generator.generate(
        question=chat_request.question,
        query_result=query_result,
        predicate=predicate,
    )

    processing_time_ms = (time.perf_counter() - start_time) * 1000

    logger.info(
        "chat_request_completed",
        session_id=session_id,
        rows_returned=query_result.row_count,
        processing_time_ms=round(processing_time_ms, 2),
    )

    return ChatResponse(
        answer=answer,
        predicate_used=predicate,
        query_result=query_result,
        session_id=session_id,
        processing_time_ms=round(processing_time_ms, 2),
    )
