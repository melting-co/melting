"""Session management for Personalization Studio.

Sessions track the state of an email composition workflow:
- Contact, company, and optional job being targeted
- Current draft (subject + body)
- Conversation history for multi-turn refinement
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from melting.core.infrastructure.logging import app_logger


class StudioSession:
    """Represents a studio session for email composition."""

    def __init__(
        self,
        session_id: str,
        user_id: str,
        contact_id: str,
        company_id: str,
        job_id: Optional[str] = None,
    ):
        self.id = session_id
        self.user_id = user_id
        self.contact_id = contact_id
        self.company_id = company_id
        self.job_id = job_id

        # Current draft
        self.draft: Optional[Dict[str, str]] = None
        self.hooks_used: List[str] = []

        # Conversation history for refinement (LangChain messages)
        self.conversation_history: List[BaseMessage] = []

        # Timestamps
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        """Serialize session to dict for API response."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "contact_id": self.contact_id,
            "company_id": self.company_id,
            "job_id": self.job_id,
            "draft": self.draft,
            "hooks_used": self.hooks_used,
            "message_count": len(self.conversation_history),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    def update_draft(
        self,
        subject: str,
        body: str,
        hooks_used: Optional[List[str]] = None,
        include_resume: bool = False,
        links: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        """Update the current draft."""
        self.draft = {
            "subject": subject,
            "body": body,
            "include_resume": include_resume,
            "links": links,
        }
        if hooks_used is not None:
            self.hooks_used = hooks_used
        self.updated_at = datetime.utcnow()

    def add_user_message(self, content: str) -> None:
        """Add a user message to conversation history."""
        self.conversation_history.append(HumanMessage(content=content))
        self.updated_at = datetime.utcnow()

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant message to conversation history."""
        self.conversation_history.append(AIMessage(content=content))
        self.updated_at = datetime.utcnow()


class SessionManager:
    """
    Manages studio sessions.

    Sessions are stored in memory with TTL.
    For production scale, consider Redis or database persistence.
    """

    def __init__(self, ttl_minutes: int = 60):
        self._sessions: Dict[str, StudioSession] = {}
        self._ttl = timedelta(minutes=ttl_minutes)

    async def create_session(
        self,
        user_id: str,
        contact_id: str,
        company_id: str,
        job_id: Optional[str] = None,
    ) -> StudioSession:
        """Create a new studio session."""
        session_id = str(uuid4())

        session = StudioSession(
            session_id=session_id,
            user_id=user_id,
            contact_id=contact_id,
            company_id=company_id,
            job_id=job_id,
        )

        self._sessions[session_id] = session
        self._cleanup_expired()

        app_logger.info(
            f"Created studio session {session_id} for user {user_id}, "
            f"contact {contact_id}"
        )

        return session

    async def get_session(
        self,
        session_id: str,
        user_id: str,
    ) -> Optional[StudioSession]:
        """
        Get a session by ID, verifying ownership.

        Returns None if session not found, expired, or not owned by user.
        """
        session = self._sessions.get(session_id)

        if not session:
            return None

        # Verify ownership
        if session.user_id != user_id:
            app_logger.warning(
                f"Session {session_id} access denied for user {user_id}"
            )
            return None

        # Check expiration
        if datetime.utcnow() - session.created_at > self._ttl:
            del self._sessions[session_id]
            app_logger.info(f"Session {session_id} expired")
            return None

        return session

    async def delete_session(self, session_id: str, user_id: str) -> bool:
        """Delete a session. Returns True if deleted, False if not found."""
        session = await self.get_session(session_id, user_id)
        if session:
            del self._sessions[session_id]
            app_logger.info(f"Deleted studio session {session_id}")
            return True
        return False

    def _cleanup_expired(self) -> None:
        """Remove expired sessions."""
        now = datetime.utcnow()
        expired = [
            sid
            for sid, session in self._sessions.items()
            if now - session.created_at > self._ttl
        ]
        for sid in expired:
            del self._sessions[sid]
        if expired:
            app_logger.info(f"Cleaned up {len(expired)} expired studio sessions")


# Singleton instance
session_manager = SessionManager()
