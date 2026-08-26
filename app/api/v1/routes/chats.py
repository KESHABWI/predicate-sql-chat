"""API endpoints for managing chat sessions and messages history."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RepositoryError
from app.core.security import verify_api_key
from app.db.base import get_async_session
from app.infrastructure.repositories.chat_history_repository import (
    ChatHistoryRepository,
)

router = APIRouter(
    prefix="/chats",
    tags=["Chat History"],
    dependencies=[Depends(verify_api_key)],
)
repo = ChatHistoryRepository()


# ── Pydantic Schemas ───────────────────────────────────────────────────────


class ChatSessionCreate(BaseModel):
    session_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    title: str = Field(min_length=1, max_length=255)


class ChatSessionRename(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ChatSessionResponse(BaseModel):
    """Response schema for a single chat session."""

    session_id: uuid.UUID
    title: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatMessageResponse(BaseModel):
    """Response schema for a single chat message."""

    message_id: uuid.UUID
    session_id: uuid.UUID
    role: str
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ── API Routes ─────────────────────────────────────────────────────────────


@router.get("", response_model=list[ChatSessionResponse])
async def list_chat_sessions(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> list[ChatSessionResponse]:
    """List all persisted chat sessions sorted by creation time (newest first)."""
    try:
        sessions = await repo.list_sessions(session)
        return [ChatSessionResponse.model_validate(s) for s in sessions]
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc


@router.post(
    "", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED
)
async def create_chat_session(
    request: ChatSessionCreate,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> ChatSessionResponse:
    """Create a new chat session with a specified ID and title."""
    try:
        # Check if session already exists
        existing = await repo.get_session(session, request.session_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Chat session {request.session_id} already exists.",
            )
        created = await repo.create_session(
            session=session,
            session_id=request.session_id,
            title=request.title,
        )
        return ChatSessionResponse.model_validate(created)
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc


@router.put("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def rename_chat_session(
    session_id: uuid.UUID,
    request: ChatSessionRename,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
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
            detail=str(exc),
        ) from exc


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_session(
    session_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> None:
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
            detail=str(exc),
        ) from exc


@router.get("/{session_id}/messages", response_model=list[ChatMessageResponse])
async def get_chat_messages(
    session_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> list[ChatMessageResponse]:
    """Get all messages associated with a chat session in chronological order."""
    try:
        existing = await repo.get_session(session, session_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Chat session {session_id} not found.",
            )
        messages = await repo.get_messages(session, session_id)
        return [ChatMessageResponse.model_validate(m) for m in messages]
    except RepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
