"""Repository for managing ChatSession and ChatMessage database operations."""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RepositoryError
from app.core.logging import get_logger
from app.db.models.chat_history import ChatMessage, ChatSession

logger = get_logger(__name__)


class ChatHistoryRepository:
    """Provides methods to persist and retrieve chat sessions and messages."""

    async def create_session(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
        title: str,
    ) -> ChatSession:
        """Create a new chat session with a specified ID and title."""
        try:
            db_session = ChatSession(session_id=session_id, title=title)
            session.add(db_session)
            await session.commit()
            logger.info("chat_session_created", session_id=str(session_id), title=title)
            return db_session
        except Exception as exc:
            await session.rollback()
            raise RepositoryError(
                f"Failed to create chat session: {exc}", cause=exc
            ) from exc

    async def get_session(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
    ) -> ChatSession | None:
        """Retrieve a specific chat session by its ID."""
        try:
            result = await session.execute(
                select(ChatSession).where(ChatSession.session_id == session_id)
            )
            return result.scalar_one_or_none()
        except Exception as exc:
            raise RepositoryError(
                f"Failed to retrieve chat session {session_id}: {exc}", cause=exc
            ) from exc

    async def list_sessions(self, session: AsyncSession) -> Sequence[ChatSession]:
        """List all chat sessions ordered by creation date descending."""
        try:
            result = await session.execute(
                select(ChatSession).order_by(ChatSession.created_at.desc())
            )
            return result.scalars().all()
        except Exception as exc:
            raise RepositoryError(
                f"Failed to list chat sessions: {exc}", cause=exc
            ) from exc

    async def rename_session(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
        title: str,
    ) -> None:
        """Rename an existing chat session."""
        try:
            await session.execute(
                update(ChatSession)
                .where(ChatSession.session_id == session_id)
                .values(title=title)
            )
            await session.commit()
            logger.info(
                "chat_session_renamed", session_id=str(session_id), new_title=title
            )
        except Exception as exc:
            await session.rollback()
            raise RepositoryError(
                f"Failed to rename chat session {session_id}: {exc}", cause=exc
            ) from exc

    async def delete_session(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
    ) -> None:
        """Delete a chat session and all its messages (cascade delete)."""
        try:
            await session.execute(
                delete(ChatSession).where(ChatSession.session_id == session_id)
            )
            await session.commit()
            logger.info("chat_session_deleted", session_id=str(session_id))
        except Exception as exc:
            await session.rollback()
            raise RepositoryError(
                f"Failed to delete chat session {session_id}: {exc}", cause=exc
            ) from exc

    async def create_message(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
        role: str,
        content: str,
    ) -> ChatMessage:
        """Save a message associated with a chat session."""
        try:
            # First, check if session exists. If not, auto-create it with a default title.
            chat_sess = await self.get_session(session, session_id)
            if chat_sess is None:
                title = content[:30] + "..." if len(content) > 30 else content
                await self.create_session(session, session_id, title)

            msg = ChatMessage(session_id=session_id, role=role, content=content)
            session.add(msg)
            await session.commit()
            logger.debug("chat_message_created", session_id=str(session_id), role=role)
            return msg
        except Exception as exc:
            await session.rollback()
            raise RepositoryError(
                f"Failed to create chat message for session {session_id}: {exc}",
                cause=exc,
            ) from exc

    async def _ensure_session_exists(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
        first_content: str,
    ) -> None:
        """Create session if it does not yet exist using first message content as title."""
        chat_sess = await self.get_session(session, session_id)
        if chat_sess is None:
            title = (
                first_content[:30] + "..."
                if len(first_content) > 30
                else first_content
            )
            await self.create_session(session, session_id, title)

    async def create_messages(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
        messages: list[tuple[str, str]],
    ) -> list[ChatMessage]:
        """Save multiple messages associated with a chat session in a single transaction."""
        if not messages:
            return []
        try:
            await self._ensure_session_exists(session, session_id, messages[0][1])

            created_msgs = [
                ChatMessage(session_id=session_id, role=role, content=content)
                for role, content in messages
            ]
            session.add_all(created_msgs)
            await session.commit()
            logger.debug(
                "chat_messages_batch_created",
                session_id=str(session_id),
                count=len(created_msgs),
            )
            return created_msgs
        except Exception as exc:
            await session.rollback()
            raise RepositoryError(
                f"Failed to batch create chat messages for session {session_id}: {exc}",
                cause=exc,
            ) from exc

    async def get_messages(
        self,
        session: AsyncSession,
        session_id: uuid.UUID,
    ) -> Sequence[ChatMessage]:
        """Get all messages for a session ordered by creation date ascending."""
        try:
            result = await session.execute(
                select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.created_at.asc())
            )
            return result.scalars().all()
        except Exception as exc:
            raise RepositoryError(
                f"Failed to get chat messages for session {session_id}: {exc}",
                cause=exc,
            ) from exc
