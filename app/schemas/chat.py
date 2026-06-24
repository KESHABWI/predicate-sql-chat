"""Pydantic schemas for chat API request and response."""

from pydantic import BaseModel, Field
from app.schemas.predicate import PredicateExpression, QueryResult


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    predicate_used: PredicateExpression | None
    query_result: QueryResult | None
    session_id: str
    processing_time_ms: float
