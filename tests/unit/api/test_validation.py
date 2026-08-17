import pytest
import pytest_asyncio
import uuid
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.base import Base
from app.schemas.chat import ChatRequest
from app.infrastructure.repositories.chat_history_repository import ChatHistoryRepository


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
        yield session
    await engine.dispose()


def test_chat_request_valid_session_id():
    valid_uuid = str(uuid.uuid4())
    req = ChatRequest(question="What is my balance?", session_id=valid_uuid)
    assert req.session_id == valid_uuid


def test_chat_request_invalid_session_id():
    with pytest.raises(ValidationError) as exc_info:
        ChatRequest(question="What is my balance?", session_id="invalid-uuid-1234")
    assert "session_id must be a valid UUID string" in str(exc_info.value)


@pytest.mark.asyncio
async def test_chat_history_repository_role_validation(test_session):
    repo = ChatHistoryRepository()
    session_id = uuid.uuid4()
    with pytest.raises(ValueError) as exc_info:
        await repo.create_message(
            session=test_session,
            session_id=session_id,
            role="invalid_role",
            content="Hello",
        )
    assert "Invalid role" in str(exc_info.value)
