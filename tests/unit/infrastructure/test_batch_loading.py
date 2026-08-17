import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.base import Base
from app.db.seed import seed_database
from app.infrastructure.repositories.customer_repository import CustomerRepository
from app.infrastructure.repositories.account_repository import AccountRepository
from app.domain.predicates import PredicateExpression


@pytest_asyncio.fixture
async def test_session():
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
async def test_customer_repository_batch_loading(test_session):
    repo = CustomerRepository()
    predicate = PredicateExpression(table="customers")
    rows = await repo.get_by_predicate(predicate, test_session)
    assert len(rows) > 0
    # Check that rows have flattened attributes and aliases
    first_row = rows[0]
    assert "entity_id" in first_row
    assert "customer_id" in first_row
    assert "full_name" in first_row


@pytest.mark.asyncio
async def test_account_repository_batch_loading(test_session):
    repo = AccountRepository()
    predicate = PredicateExpression(table="accounts")
    rows = await repo.get_by_predicate(predicate, test_session)
    assert len(rows) > 0
    first_row = rows[0]
    assert "entity_id" in first_row
    assert "account_id" in first_row
    assert "account_number" in first_row
