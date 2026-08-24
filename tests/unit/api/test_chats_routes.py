"""Unit tests for chat sessions and history CRUD API routes."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base, get_async_session
from app.main import app


@pytest_asyncio.fixture
async def api_client() -> AsyncGenerator[AsyncClient, None]:
    """Fixture providing an in-memory SQLite AsyncClient for testing API endpoints."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    async def override_get_async_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_async_session] = override_get_async_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest.mark.asyncio
async def test_chats_crud_flow(api_client: AsyncClient) -> None:
    """Test full CRUD lifecycle of chat sessions and messages."""
    # 1. List initially empty
    resp = await api_client.get("/api/v1/chats")
    assert resp.status_code == 200
    assert resp.json() == []

    # 2. Create session
    sess_id = str(uuid.uuid4())
    create_resp = await api_client.post(
        "/api/v1/chats",
        json={"session_id": sess_id, "title": "Test Chat"},
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["session_id"] == sess_id
    assert data["title"] == "Test Chat"

    # 3. List contains session
    list_resp = await api_client.get("/api/v1/chats")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["session_id"] == sess_id

    # 4. Rename session
    rename_resp = await api_client.put(
        f"/api/v1/chats/{sess_id}",
        json={"title": "Updated Title"},
    )
    assert rename_resp.status_code == 204

    # 5. Get messages (empty)
    msg_resp = await api_client.get(f"/api/v1/chats/{sess_id}/messages")
    assert msg_resp.status_code == 200
    assert msg_resp.json() == []

    # 6. Delete session
    del_resp = await api_client.delete(f"/api/v1/chats/{sess_id}")
    assert del_resp.status_code == 204

    # 7. List is empty again
    list_resp_after = await api_client.get("/api/v1/chats")
    assert list_resp_after.status_code == 200
    assert list_resp_after.json() == []
