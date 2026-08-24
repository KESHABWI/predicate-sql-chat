"""Integration tests for the full natural language to SQL/EAV chat pipeline."""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.query_executor import QueryExecutorService
from app.application.use_cases import ChatUseCase
from app.db.base import Base
from app.db.seed import seed_database
from app.domain.predicates import (
    ComparisonOperator,
    FilterCondition,
    PredicateExpression,
    QueryResult,
)
from app.infrastructure.llm.base import LLMProvider
from app.infrastructure.repositories.eav_repository import EAVRepository


class MockLLMProvider(LLMProvider):
    """Mock LLM provider for testing conversational and structured predicate flows."""

    def __init__(self) -> None:
        self.predicate_to_return: PredicateExpression | None = None
        self.chat_response_to_return: str = "Mock conversation response"
        self.response_to_return: str = "Mock structured response"
        self.last_result: QueryResult | None = None

    async def generate_predicate(
        self, question: str, schema: str
    ) -> PredicateExpression | None:
        return self.predicate_to_return

    async def generate_response(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> str:
        self.last_result = result
        return self.response_to_return

    async def chat(self, question: str) -> str:
        return self.chat_response_to_return

    async def generate_response_stream(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> AsyncIterator[str]:
        response = await self.generate_response(question, predicate, result)
        for word in response.split(" "):
            yield word + " "

    async def chat_stream(self, question: str) -> AsyncIterator[str]:
        response = await self.chat(question)
        for word in response.split(" "):
            yield word + " "


@pytest_asyncio.fixture
async def test_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an in-memory SQLite session pre-seeded with EAV schema and data."""
    # Setup in-memory sqlite db
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    async with session_factory() as session:
        await seed_database(session)
        yield session

    await engine.dispose()


@pytest.mark.asyncio
async def test_chat_pipeline_conversational(test_session: AsyncSession) -> None:
    """Test out-of-scope conversation routing in chat pipeline."""
    llm_provider = MockLLMProvider()
    eav_repo = EAVRepository()
    query_executor = QueryExecutorService()

    use_case = ChatUseCase(
        llm_provider=llm_provider,
        eav_repo=eav_repo,
        query_executor=query_executor,
    )

    llm_provider.predicate_to_return = None
    llm_provider.chat_response_to_return = "Hello! How can I help you today?"

    result = await use_case.handle(
        question="hello",
        session=test_session,
        session_id="test-session-id",
    )

    assert result.error is None
    assert result.predicate_used is None
    assert result.query_result is None
    assert result.answer == "Hello! How can I help you today?"


@pytest.mark.asyncio
async def test_chat_pipeline_query_database(test_session: AsyncSession) -> None:
    """Test full query database execution flow via predicate expression."""
    llm_provider = MockLLMProvider()
    eav_repo = EAVRepository()
    query_executor = QueryExecutorService()

    use_case = ChatUseCase(
        llm_provider=llm_provider,
        eav_repo=eav_repo,
        query_executor=query_executor,
    )

    # Question maps to a query for accounts
    llm_provider.predicate_to_return = PredicateExpression(
        table="accounts",
        conditions=[
            FilterCondition(
                field="belongs_to_customer",
                operator=ComparisonOperator.EQ,
                value="Aarav Sharma",
            )
        ],
    )
    llm_provider.response_to_return = (
        "Aarav Sharma has multiple accounts. Savings: $12,450.00, Checking: $3,200.00."
    )

    result = await use_case.handle(
        question="What is Aarav Sharma's account balance?",
        session=test_session,
        session_id="test-session-id",
    )

    assert result.error is None
    assert result.predicate_used is not None
    assert result.predicate_used.table == "accounts"
    assert result.query_result is not None
    assert result.query_result.row_count == 2
    assert any(row["entity_name"] == "ACC-0001001" for row in result.query_result.rows)
    assert (
        result.answer
        == "Aarav Sharma has multiple accounts. Savings: $12,450.00, Checking: $3,200.00."
    )
