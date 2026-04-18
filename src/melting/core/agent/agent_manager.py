"""Agent Manager — session CRUD, message persistence, run lifecycle."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from melting.core.agent import agent_stream, claude_managed_agent_client
from melting.core.agent.models import AgentRun, AgentRunStatus
from melting.core.dao.agent_runs_dao import agent_runs_dao
from melting.core.dao.chat_messages_dao import chat_messages_dao
from melting.core.dao.chat_sessions_dao import chat_sessions_dao
from melting.core.dao.platform_credits_dao import platform_credits_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.usage_tracking.anthropic_usage_tracker import anthropic_usage_tracker
from melting.infra.agent_sse import agent_sse_channel
from melting.infra.logging import app_logger

CONCURRENCY_LIMIT = 5
_USER_CREDIT_WARNING_CENTS = 100
_GLOBAL_CREDIT_WARNING_PERCENT = 10
_TERMINAL_STATUSES = {AgentRunStatus.CANCELLED.value, AgentRunStatus.COMPLETED.value, AgentRunStatus.FAILED.value}

_anthropic_client: Any = None


class AgentManager:
    """Central business logic for agent chat and workflow operations."""

    def set_client(self, client: Any) -> None:
        """Set the Anthropic client during server startup."""
        global _anthropic_client
        _anthropic_client = client

    _SESSION_EXCLUDE = {"ma_session_id", "ma_agent_id"}
    _RUN_EXCLUDE = {"ma_session_id"}

    async def create_session(self, user_id: str, model: Optional[str] = None) -> Dict[str, Any]:
        """Create a new chat session."""
        session = await chat_sessions_dao.create(
            user_id=user_id,
            model=model if model is not None else "claude-sonnet-4-6",
        )
        app_logger.info(f"Chat session created: {session.id} for user {user_id}")
        return session.model_dump(exclude=self._SESSION_EXCLUDE)

    async def get_session(self, session_id: str, user_id: str) -> Dict[str, Any]:
        """Get a chat session. Raises if not found or wrong user."""
        session = await chat_sessions_dao.get_by_id(session_id, user_id)
        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")
        return session.model_dump(exclude=self._SESSION_EXCLUDE)

    async def list_sessions(
        self, user_id: str, status: Optional[str] = None, limit: int = 20, offset: int = 0
    ) -> List[Dict[str, Any]]:
        """List chat sessions for a user."""
        sessions = await chat_sessions_dao.list_by_user(user_id, status=status, limit=limit, offset=offset)
        return [s.model_dump(exclude=self._SESSION_EXCLUDE) for s in sessions]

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
        return session.model_dump(exclude=self._SESSION_EXCLUDE)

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
    ) -> Dict[str, Any]:
        if _anthropic_client is None:
            raise ValidationException("Agent system is not available")

        # Parallel pre-run validation (4 reads → 1 round-trip)
        session, active_runs, user, global_credits = await asyncio.gather(
            chat_sessions_dao.get_by_id(session_id, user_id),
            agent_runs_dao.list_by_user(user_id, status="running"),
            users_dao.get_by_id(user_id),
            platform_credits_dao.get_balance(),
        )

        if not session:
            raise ResourceNotFoundException(f"Chat session {session_id} not found")

        for run in active_runs:
            if run.session_id == session_id:
                app_logger.warning(
                    f"[Agent] Blocked send — session {session_id[:8]} has active run "
                    f"{run.id[:8]} (status={run.status}, started={run.started_at})"
                )
                raise ValidationException("Session already has an active run")

        if user and not user.is_admin and user.credit_balance_cents <= 0:
            raise ValidationException("Your credit balance is exhausted. Contact admin to add credits.")

        if global_credits["balance_cents"] <= 0:
            raise ValidationException("Platform credits exhausted. Contact admin.")

        model = session.model
        ma_session_id = session.ma_session_id

        await chat_messages_dao.create(
            session_id=session_id,
            role="user",
            content=content,
        )
        app_logger.info(f"[Agent] User message ({session_id[:8]})")
        app_logger.debug(f"[Agent] User message content ({session_id[:8]}): {content[:100]}")

        if not session.title:
            title = content[:50] + ("..." if len(content) > 50 else "")
            await chat_sessions_dao.update(session_id, user_id, title=title)

        created_run = await agent_runs_dao.create(
            user_id=user_id,
            type="chat",
            model=model,
            concurrency_limit=CONCURRENCY_LIMIT,
            session_id=session_id,
        )
        if created_run is None:
            raise ValidationException(
                f"Maximum concurrent runs reached ({CONCURRENCY_LIMIT}). "
                "Wait for a running agent to finish before starting another."
            )
        run = await agent_runs_dao.update_status(
            created_run.id, AgentRunStatus.RUNNING.value,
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
            agent_stream.run_turn(
                _anthropic_client,
                ma_session_id,
                content,
                user_id,
                email,
                run.id,
                session_id,
                model,
                self._on_turn_complete,
                self._on_run_error,
            )
        )

        return run.model_dump(exclude=self._RUN_EXCLUDE)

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
        assert run.session_id is not None, f"Run {run_id} has no session_id"

        await chat_messages_dao.create(
            session_id=run.session_id,
            role="assistant",
            content=content,
            tool_calls=tool_calls or None,
            tool_results=tool_results or None,
            agent_run_id=run_id,
            model=run.model,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            cost_cents=usage["cost_cents"],
        )

        if run.status in _TERMINAL_STATUSES:
            app_logger.info(f"Run {run_id} already {run.status}, writing tokens only")
            await agent_runs_dao.update_tokens(
                run_id,
                total_input_tokens=run.total_input_tokens + usage["input_tokens"],
                total_output_tokens=run.total_output_tokens + usage["output_tokens"],
                total_cost_cents=Decimal(str(run.total_cost_cents)) + Decimal(str(usage["cost_cents"])),
                tool_call_count=run.tool_call_count + usage["tool_call_count"],
            )
            cost_cents = usage["cost_cents"]
            if cost_cents > 0:
                rounded = int(round(cost_cents))
                await asyncio.gather(
                    anthropic_usage_tracker.track_usage(
                        operation_type="agent_turn",
                        units_used=rounded,
                        user_id=run.user_id,
                        resource_type="agent_run",
                        resource_id=run_id,
                        metadata={
                            "model": run.model,
                            "input_tokens": usage["input_tokens"],
                            "output_tokens": usage["output_tokens"],
                            "terminal_status": run.status,
                        },
                    ),
                    users_dao.deduct_credits(run.user_id, rounded),
                    platform_credits_dao.deduct(rounded),
                )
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

        cost_cents = usage["cost_cents"]
        if cost_cents > 0:
            rounded_cost = int(round(cost_cents))

            # Parallel: analytics write + both credit deductions (3 writes → 1 round-trip)
            _, new_user_balance, global_result = await asyncio.gather(
                anthropic_usage_tracker.track_usage(
                    operation_type="agent_turn",
                    units_used=rounded_cost,
                    user_id=run.user_id,
                    resource_type="agent_run",
                    resource_id=run_id,
                    metadata={
                        "model": run.model,
                        "input_tokens": usage["input_tokens"],
                        "output_tokens": usage["output_tokens"],
                    },
                ),
                users_dao.deduct_credits(run.user_id, rounded_cost),
                platform_credits_dao.deduct(rounded_cost),
            )

            if new_user_balance <= _USER_CREDIT_WARNING_CENTS:
                await agent_sse_channel.publish(run.user_id, "budget_warning", {
                    "run_id": run_id,
                    "credit_balance_cents": new_user_balance,
                    "message": f"Low credit balance: ${new_user_balance / 100:.2f} remaining.",
                })

            initial = global_result["initial_balance_cents"]
            balance = global_result["balance_cents"]
            if initial > 0 and balance <= initial * _GLOBAL_CREDIT_WARNING_PERCENT / 100:
                app_logger.warning(
                    f"Global platform credits low: {balance}/{initial} cents remaining"
                )

        tools_used = ", ".join(tc["name"] for tc in tool_calls) if tool_calls else "none"
        app_logger.info(
            f"[Agent] Response ({run.session_id[:8] if run.session_id else 'no-session'}): tools=[{tools_used}] "
            f"{usage['input_tokens']}in/{usage['output_tokens']}out tokens"
        )
        response_preview = content[:150] if content else "(no text)"
        app_logger.debug(f"[Agent] Response content ({run.session_id[:8] if run.session_id else 'no-session'}): {response_preview}")

    async def _on_run_error(self, run_id: str, error: str) -> None:
        """Callback when a run errors. Updates run to failed, clears MA session."""
        run = await self._get_run_by_id(run_id)

        if run.status in _TERMINAL_STATUSES:
            app_logger.info(f"Run {run_id} already {run.status}, skipping error update")
            return

        await agent_runs_dao.update_status(
            run_id, AgentRunStatus.FAILED.value,
            error=error,
            completed_at=datetime.now(timezone.utc),
        )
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

        was_running = run.status == AgentRunStatus.RUNNING.value
        agent_stream.mark_run_cancelled(run_id)
        loop = asyncio.get_running_loop()
        loop.call_later(300, agent_stream.discard_cancelled_run, run_id)
        run = await agent_runs_dao.update_status(run_id, AgentRunStatus.CANCELLED.value)
        app_logger.info(f"Run {run_id} cancelled")

        await agent_sse_channel.publish(user_id, "done", {
            "run_id": run_id,
            "session_id": run.session_id,
            "status": "cancelled",
        })

        if was_running and run.ma_session_id:
            try:
                await claude_managed_agent_client.send_interrupt(_anthropic_client, run.ma_session_id)
            except Exception as e:
                app_logger.warning(f"Interrupt failed for MA session {run.ma_session_id}: {e}")
        return run.model_dump(exclude=self._RUN_EXCLUDE)

    async def list_runs(
        self, user_id: str, status: Optional[str] = None, limit: int = 20
    ) -> List[Dict[str, Any]]:
        runs = await agent_runs_dao.list_by_user(user_id, status=status, limit=limit)
        return [r.model_dump(exclude=self._RUN_EXCLUDE) for r in runs]

    async def mark_active_runs_interrupted(self) -> int:
        """Mark all running/review_pending runs as interrupted. Used at startup and shutdown."""
        count = await agent_runs_dao.mark_interrupted_on_startup()
        if count > 0:
            app_logger.warning(f"Marked {count} runs as interrupted")
        return count

    async def _get_run_by_id(self, run_id: str) -> AgentRun:
        """Get a run by ID without user scoping. Internal use only (callbacks)."""
        run = await agent_runs_dao.get_by_id_internal(run_id)
        if not run:
            raise ResourceNotFoundException(f"Agent run {run_id} not found")
        return run


agent_manager = AgentManager()
