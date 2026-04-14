"""Agent Manager — Melting-side agent system orchestrator.

Owns: chat session CRUD, message persistence, run lifecycle,
and concurrency control (5 per user).

Delegates to ClaudeManagedAgentClient for Anthropic API interactions.
"""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from melting.core.agent import claude_managed_agent_client
from melting.core.agent.models import AgentRun, AgentRunStatus
from melting.core.dao.agent_runs_dao import agent_runs_dao
from melting.core.dao.chat_messages_dao import chat_messages_dao
from melting.core.dao.chat_sessions_dao import chat_sessions_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.infra.logging import app_logger

CONCURRENCY_LIMIT = 5
ALLOWED_PAGE_TYPES = {"company_detail", "job_detail", "contact_detail", "job_list", "dashboard"}
_TERMINAL_STATUSES = {AgentRunStatus.CANCELLED.value, AgentRunStatus.COMPLETED.value, AgentRunStatus.FAILED.value}

_anthropic_client: Any = None


class AgentManager:
    """Central business logic for agent chat and workflow operations."""

    def set_client(self, client: Any) -> None:
        """Set the Anthropic client during server startup."""
        global _anthropic_client
        _anthropic_client = client

    async def create_session(self, user_id: str, model: Optional[str] = None) -> Dict[str, Any]:
        """Create a new chat session."""
        session = await chat_sessions_dao.create(
            user_id=user_id,
            model=model or "claude-sonnet-4-6",
        )
        app_logger.info(f"Chat session created: {session.id} for user {user_id}")
        return session.model_dump()

    async def get_session(self, session_id: str, user_id: str) -> Dict[str, Any]:
        """Get a chat session. Raises if not found or wrong user."""
        session = await chat_sessions_dao.get_by_id(session_id, user_id)
        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")
        return session.model_dump()

    async def list_sessions(
        self, user_id: str, status: Optional[str] = None, limit: int = 20, offset: int = 0
    ) -> List[Dict[str, Any]]:
        """List chat sessions for a user."""
        sessions = await chat_sessions_dao.list_by_user(user_id, status=status, limit=limit, offset=offset)
        return [s.model_dump() for s in sessions]

    async def update_session(
        self, session_id: str, user_id: str, title: Optional[str] = None, status: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update a chat session."""
        kwargs = {}
        if title is not None:
            kwargs["title"] = title
        if status is not None:
            kwargs["status"] = status
        session = await chat_sessions_dao.update(session_id, user_id, **kwargs)
        return session.model_dump()

    async def delete_session(self, session_id: str, user_id: str) -> None:
        """Delete a chat session and all its messages (cascading)."""
        session = await chat_sessions_dao.get_by_id(session_id, user_id)
        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")
        await chat_sessions_dao.delete(session_id, user_id)
        app_logger.info(f"Chat session deleted: {session_id}")

    async def send_message(
        self,
        session_id: str,
        user_id: str,
        content: str,
        email: str,
        model_override: Optional[str] = None,
        page_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Send a user message and trigger an agent run.

        Validates session, stores user message, checks concurrency limit,
        creates a run, and launches a background turn.
        """
        session = await chat_sessions_dao.get_by_id(session_id, user_id)
        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")

        active_runs = await agent_runs_dao.list_by_user(user_id, status="running")
        for run in active_runs:
            if run.session_id == session_id:
                app_logger.warning(
                    f"[Agent] Blocked send — session {session_id[:8]} has active run "
                    f"{run.id[:8]} (status={run.status}, started={run.started_at})"
                )
                raise ValidationException("Session already has an active run")

        agent_content = content
        if page_context is not None:
            if "page" not in page_context:
                raise ValidationException("page_context must include 'page' field")
            page_type = page_context["page"]
            if page_type not in ALLOWED_PAGE_TYPES:
                raise ValidationException(f"Invalid page context type: {page_type}")
            entity_name = (
                page_context.get("company_name")
                or page_context.get("job_title")
                or page_type
            )
            agent_content = f"[Viewing: {page_type} — {entity_name}] {content}"

        model = model_override if model_override is not None else session.model

        # Validate model before creating any DB records — prevents orphaned runs
        ma_session_id = session.ma_session_id
        if ma_session_id and model != session.model:
            raise ValidationException(
                f"Cannot change model mid-session. This session uses {session.model}. "
                "Start a new chat to use a different model."
            )

        await chat_messages_dao.create(
            session_id=session_id,
            role="user",
            content=content,
        )
        app_logger.info(f"[Agent] User message ({session_id[:8]}): {content[:100]}")

        if not session.title:
            title = content[:50] + ("..." if len(content) > 50 else "")
            await chat_sessions_dao.update(session_id, user_id, title=title)

        run = await agent_runs_dao.create(
            user_id=user_id,
            type="chat",
            model=model,
            concurrency_limit=CONCURRENCY_LIMIT,
            session_id=session_id,
        )
        if run is None:
            raise ValidationException(
                f"Maximum concurrent runs reached ({CONCURRENCY_LIMIT}). "
                "Wait for a running agent to finish before starting another."
            )
        run = await agent_runs_dao.update_status(
            run.id, AgentRunStatus.RUNNING.value,
            started_at=datetime.now(timezone.utc),
        )

        if not ma_session_id:
            ma_session_id = await claude_managed_agent_client.create_session(
                _anthropic_client, "chat", model
            )
            await chat_sessions_dao.update(session_id, user_id, ma_session_id=ma_session_id)
        await agent_runs_dao.update_status(
            run.id, AgentRunStatus.RUNNING.value,
            ma_session_id=ma_session_id,
        )

        asyncio.create_task(
            claude_managed_agent_client.run_turn(
                _anthropic_client,
                ma_session_id,
                agent_content,
                user_id,
                email,
                run.id,
                model,
                self._on_turn_complete,
                self._on_run_error,
            )
        )

        return run.model_dump()

    async def get_messages(
        self, session_id: str, user_id: str, limit: int = 50, offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get message history for a session."""
        session = await chat_sessions_dao.get_by_id(session_id, user_id)
        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")
        messages = await chat_messages_dao.list_by_session(session_id, limit=limit, offset=offset)
        return [m.model_dump() for m in messages]

    async def _on_turn_complete(
        self,
        run_id: str,
        content: str,
        tool_calls: list,
        tool_results: list,
        usage: dict,
    ) -> None:
        """Callback when a turn completes. Stores assistant message, updates run."""
        run = await self._get_run_by_id(run_id)

        await chat_messages_dao.create(
            session_id=run.session_id,
            role="assistant",
            content=content,
            tool_calls=tool_calls if tool_calls else None,
            tool_results=tool_results if tool_results else None,
            agent_run_id=run_id,
            model=run.model,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            cost_cents=usage["cost_cents"],
        )

        # Skip status update if run already reached a terminal state (race with user cancel)
        if run.status in _TERMINAL_STATUSES:
            app_logger.info(f"Run {run_id} already {run.status}, skipping completion update")
            return

        now = datetime.now(timezone.utc)
        session_hours = Decimal("0")
        if run.started_at:
            delta = now - run.started_at
            session_hours = Decimal(str(delta.total_seconds())) / Decimal("3600")

        await agent_runs_dao.update_status(
            run_id, AgentRunStatus.COMPLETED.value,
            completed_at=now,
            total_input_tokens=run.total_input_tokens + usage["input_tokens"],
            total_output_tokens=run.total_output_tokens + usage["output_tokens"],
            total_cost_cents=Decimal(str(run.total_cost_cents)) + Decimal(str(usage["cost_cents"])),
            tool_call_count=run.tool_call_count + usage["tool_call_count"],
            session_hours=session_hours,
        )

        tools_used = ", ".join(tc["name"] for tc in tool_calls) if tool_calls else "none"
        response_preview = content[:150] if content else "(no text)"
        app_logger.info(
            f"[Agent] Response ({run.session_id[:8]}): tools=[{tools_used}] "
            f"{usage['input_tokens']}in/{usage['output_tokens']}out tokens — {response_preview}"
        )

    async def _on_run_error(self, run_id: str, error: str) -> None:
        """Callback when a run errors. Updates run to failed, clears MA session."""
        run = await self._get_run_by_id(run_id)

        # Skip if already terminal (race with user cancel)
        if run.status in _TERMINAL_STATUSES:
            app_logger.info(f"Run {run_id} already {run.status}, skipping error update")
            return

        await agent_runs_dao.update_status(
            run_id, AgentRunStatus.FAILED.value,
            error=error,
            completed_at=datetime.now(timezone.utc),
        )
        # Clear MA session so next turn creates a fresh one
        if run.session_id:
            await chat_sessions_dao.update(
                run.session_id, run.user_id, ma_session_id=None
            )
        app_logger.error(f"Run {run_id} failed: {error}")

    async def cancel_run(self, run_id: str, user_id: str) -> Dict[str, Any]:
        """Cancel a run. Sends interrupt if running."""
        run = await agent_runs_dao.get_by_id(run_id, user_id)
        if not run:
            raise ResourceNotFoundException(f"Agent run {run_id} not found")

        # Mark cancelled in-memory first so run_turn short-circuits custom tools immediately
        claude_managed_agent_client.mark_run_cancelled(run_id)

        # Set CANCELLED in DB — the terminal status guard in _on_turn_complete
        # will skip any completion update that arrives after this.
        run = await agent_runs_dao.update_status(run_id, AgentRunStatus.CANCELLED.value)
        app_logger.info(f"Run {run_id} cancelled")

        # Best-effort interrupt — if this fails, the MA session may continue
        # burning tokens, but our DB is already correct.
        if run.status == AgentRunStatus.CANCELLED.value and run.ma_session_id:
            try:
                await claude_managed_agent_client.send_interrupt(_anthropic_client, run.ma_session_id)
            except Exception as e:
                app_logger.warning(f"Interrupt failed for MA session {run.ma_session_id}: {e}")
        return run.model_dump()

    async def list_runs(
        self, user_id: str, status: Optional[str] = None, limit: int = 20
    ) -> List[Dict[str, Any]]:
        runs = await agent_runs_dao.list_by_user(user_id, status=status, limit=limit)
        return [r.model_dump() for r in runs]

    async def recover_on_startup(self) -> None:
        """Mark all running/review_pending runs as interrupted on server startup."""
        count = await agent_runs_dao.mark_interrupted_on_startup()
        if count > 0:
            app_logger.warning(f"Marked {count} runs as interrupted on startup")

    async def _get_run_by_id(self, run_id: str) -> AgentRun:
        """Get a run by ID without user scoping. Internal use only (callbacks)."""
        run = await agent_runs_dao.get_by_id_internal(run_id)
        if not run:
            raise ResourceNotFoundException(f"Agent run {run_id} not found")
        return run


agent_manager = AgentManager()
