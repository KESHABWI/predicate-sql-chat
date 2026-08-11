"""API endpoints for managing chat sessions and messages history."""

import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.base import get_async_session
from app.infrastructure.repositories.chat_history_repository import (
    ChatHistoryRepository,
)
from app.core.exceptions import RepositoryError

router = APIRouter(prefix="/chats", tags=["Chat History"])


def get_chat_history_repo() -> ChatHistoryRepository:
    """Dependency provider for ChatHistoryRepository."""
    return ChatHistoryRepository()


# ── Pydantic Schemas ───────────────────────────────────────────────────────


class ChatSessionCreate(BaseModel):
    session_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    title: str = Field(min_length=1, max_length=255)


class ChatSessionRename(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ChatSessionResponse(BaseModel):
    session_id: uuid.UUID
    title: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatMessageResponse(BaseModel):
    message_id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


# ── API Routes ─────────────────────────────────────────────────────────────


@router.get("", response_model=list[ChatSessionResponse])
async def list_chat_sessions(
    session: AsyncSession = Depends(get_async_session),
    repo: ChatHistoryRepository = Depends(get_chat_history_repo),
):
    """List all persisted chat sessions sorted by creation time (newest first)."""
    try:
        return await repo.list_sessions(session)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list chat sessions.",
        ) from exc


@router.post(
    "", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED
)
async def create_chat_session(
    request: ChatSessionCreate,
    session: AsyncSession = Depends(get_async_session),
    repo: ChatHistoryRepository = Depends(get_chat_history_repo),
):
    """Create a new chat session with a specified ID and title."""
    try:
        # Check if session already exists
        existing = await repo.get_session(session, request.session_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Chat session {request.session_id} already exists.",
            )
        return await repo.create_session(
            session=session,
            session_id=request.session_id,
            title=request.title,
        )
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create chat session.",
        ) from exc


@router.put("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def rename_chat_session(
    session_id: uuid.UUID,
    request: ChatSessionRename,
    session: AsyncSession = Depends(get_async_session),
    repo: ChatHistoryRepository = Depends(get_chat_history_repo),
):
    """Rename a chat session."""
    try:
        existing = await repo.get_session(session, session_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chat session {session_id} not found.",
            )
        await repo.rename_session(session, session_id, request.title)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to rename chat session.",
        ) from exc


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: uuid.UUID,
    session: AsyncSession = Depends(get_async_session),
    repo: ChatHistoryRepository = Depends(get_chat_history_repo),
):
    """Delete a chat session and all its associated messages."""
    try:
        existing = await repo.get_session(session, session_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chat session {session_id} not found.",
            )
        await repo.delete_session(session, session_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete chat session.",
        ) from exc


@router.get("/{session_id}/messages", response_model=list[ChatMessageResponse])
async def get_chat_messages(
    session_id: uuid.UUID,
    session: AsyncSession = Depends(get_async_session),
    repo: ChatHistoryRepository = Depends(get_chat_history_repo),
):
    """Get all messages associated with a chat session in chronological order."""
    try:
        existing = await repo.get_session(session, session_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chat session {session_id} not found.",
            )
        return await repo.get_messages(session, session_id)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get chat messages.",
        ) from exc
