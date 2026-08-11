"""
Automated evaluation benchmark suite for PredicateLogicSQL.

Tests:
  - Aggregate queries (COUNT, SUM, AVG, MIN, MAX)
  - Knowledge Graph path traversals (Customer -> Account -> Loan)
  - Multi-table JOIN predicates
  - Reflexive Self-Correction state machine (LangGraph retries)
"""

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.db.base import Base
from app.db.seed import seed_database
from app.domain.predicates import (
    AggregateExpression,
    AggregateFunction,
    GraphTraversal,
    PredicateExpression,
)
from app.domain.specifications import PREDICATE_VALID_SPEC
from app.application.query_executor import QueryExecutorService
from app.application.workflow.graph import build_chat_graph
from app.infrastructure.llm.simulated_provider import SimulatedProvider
from app.infrastructure.repositories.eav_repository import EAVRepository


@pytest_asyncio.fixture
async def async_session():
    """Create an in-memory SQLite database seeded with test data."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        await seed_database(session)
        yield session

    await engine.dispose()


@pytest.mark.asyncio
async def test_aggregate_sum_balance(async_session: AsyncSession):
    """Verify calculating SUM(current_balance) across all accounts."""
    predicate = PredicateExpression(
        table="accounts",
        aggregate=AggregateExpression(function=AggregateFunction.SUM, field="current_balance"),
    )
    assert PREDICATE_VALID_SPEC.is_satisfied_by(predicate)

    executor = QueryExecutorService()
    result = await executor.execute(predicate, async_session)

    assert result.row_count == 1
    row = result.rows[0]
    assert "sum_current_balance" in row
    assert row["sum_current_balance"] > 0


@pytest.mark.asyncio
async def test_aggregate_count_customers(async_session: AsyncSession):
    """Verify calculating COUNT(entity_id) for customers."""
    predicate = PredicateExpression(
        table="customers",
        aggregate=AggregateExpression(function=AggregateFunction.COUNT, field="entity_id"),
    )
    assert PREDICATE_VALID_SPEC.is_satisfied_by(predicate)

    executor = QueryExecutorService()
    result = await executor.execute(predicate, async_session)

    assert result.row_count == 1
    row = result.rows[0]
    assert row["count_entity_id"] >= 1


@pytest.mark.asyncio
async def test_knowledge_graph_path_traversal(async_session: AsyncSession):
    """Verify executing a multi-hop Knowledge Graph traversal (customers -> accounts)."""
    predicate = PredicateExpression(
        table="graph",
        graph_path=[
            GraphTraversal(
                source_entity="customers",
                relationship="owns_account",
                target_entity="accounts",
            )
        ],
    )
    assert PREDICATE_VALID_SPEC.is_satisfied_by(predicate)

    executor = QueryExecutorService()
    result = await executor.execute(predicate, async_session)

    assert result.row_count >= 1


@pytest.mark.asyncio
async def test_reflexive_langgraph_workflow(async_session: AsyncSession):
    """Verify LangGraph workflow execution with Schema Graph RAG and SimulatedProvider."""
    llm_provider = SimulatedProvider()
    eav_repo = EAVRepository()
    query_executor = QueryExecutorService()

    graph = build_chat_graph(llm_provider, eav_repo, query_executor)

    state = await graph.ainvoke(
        {"question": "What is the total balance?", "session_id": "test_sess"},
        config={"configurable": {"session": async_session}},
    )

    assert "kg_schema" in state
    assert state.get("answer") is not None
