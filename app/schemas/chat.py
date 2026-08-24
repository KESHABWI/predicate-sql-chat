"""Pydantic schemas for chat API request and response."""

from pydantic import BaseModel, Field, field_validator

from app.domain.predicates import PredicateExpression, QueryResult


class ChatRequest(BaseModel):
    """Request schema for a natural language banking question."""

    question: str = Field(min_length=1, max_length=1000)
    session_id: str | None = None

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, v: str) -> str:
        """Strip whitespace and reject blank-only input."""
        stripped = v.strip()
        if not stripped:
            raise ValueError("Question cannot be blank.")
        return stripped


class ChatResponse(BaseModel):
    """Response schema returned by the /chat endpoint."""

    answer: str
    predicate_used: PredicateExpression | None
    query_result: QueryResult | None
    session_id: str
    processing_time_ms: float
