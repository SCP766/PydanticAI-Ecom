from __future__ import annotations

from pydantic_ai.messages import ModelMessage

from app.core.exceptions.base import SessionNotFoundError
from app.domain.chat_session import ChatSession


class ChatSessionRepository:
    """
    In-memory store for per-session pydantic-ai message history.

    Replace the backing store with Redis / a DB table for multi-process deployments.
    Single responsibility: read and write ChatSession objects. No business logic.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, ChatSession] = {}

    def get_or_create(self, session_id: str, customer_id: str) -> ChatSession:
        """Return existing session or create a new empty one."""
        if session_id not in self._sessions:
            self._sessions[session_id] = ChatSession(
                session_id=session_id,
                customer_id=customer_id,
            )
        return self._sessions[session_id]

    def get(self, session_id: str) -> ChatSession:
        """Return existing session or raise SessionNotFoundError."""
        session = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")
        return session

    def save_messages(
        self,
        session_id: str,
        customer_id: str,
        new_messages: list[ModelMessage],
    ) -> None:
        """Append new messages returned by agent.run() to the session history."""
        session = self.get_or_create(session_id, customer_id)
        session.messages.extend(new_messages)
        session.touch()

    def get_history(self, session_id: str) -> list[ModelMessage]:
        """Return stored messages for a session, or an empty list if not yet created."""
        session = self._sessions.get(session_id)
        return list(session.messages) if session else []

    def delete(self, session_id: str) -> None:
        """Remove a session (e.g. after confirmed cancellation or logout)."""
        self._sessions.pop(session_id, None)
