"""
AgentRuns DAO - manages agent run entities.

Tables accessed:
- agent_runs
"""

import json
from typing import List, Optional

from melting.core.agent.models import AgentRun, AgentRunStatus
from melting.core.dao.base_dao import BaseDAO
from melting.core.exceptions import ValidationException

_ALLOWED_UPDATE_STATUS_FIELDS = {
    "error",
    "review_items",
    "ma_session_id",
    "started_at",
    "completed_at",
    "total_input_tokens",
    "total_output_tokens",
    "total_cost_cents",
    "tool_call_count",
    "session_hours",
}


class AgentRunsDAO(BaseDAO):
    """Data access for agent run entities."""

    async def create(
        self,
        user_id: str,
        type: str,
        model: str,
        session_id: Optional[str] = None,
        company_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        workflow_params: Optional[dict] = None,
    ) -> AgentRun:
        """Create a new agent run."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO agent_runs (
                    user_id, type, model,
                    session_id, company_id,
                    workflow_name, workflow_params
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
                RETURNING *
                """,
                user_id,
                type,
                model,
                session_id,
                company_id,
                workflow_name,
                json.dumps(workflow_params) if workflow_params is not None else None,
            )
            return AgentRun(**dict(row))

        return await self._execute_query(query, "Failed to create agent run")

    async def get_by_id(self, run_id: str, user_id: str) -> Optional[AgentRun]:
        """Get agent run by ID, scoped to user."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM agent_runs WHERE id = $1 AND user_id = $2",
                run_id,
                user_id,
            )
            return AgentRun(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch agent run")

    async def update_status(
        self, run_id: str, new_status: str, **fields
    ) -> AgentRun:
        """Update agent run status with validated transition. Extra fields: error, review_items,
        ma_session_id, started_at, completed_at, total_input_tokens, total_output_tokens,
        total_cost_cents, tool_call_count, session_hours."""

        # Fetch and validate the transition before the update query
        async def fetch_status(conn):
            row = await conn.fetchrow(
                "SELECT status FROM agent_runs WHERE id = $1",
                run_id,
            )
            return row

        current_row = await self._execute_query(fetch_status, "Failed to fetch agent run status")

        if current_row is None:
            raise ValidationException(f"Agent run {run_id} not found")

        current_status = current_row["status"]
        if not AgentRunStatus.can_transition(
            AgentRunStatus(current_status), AgentRunStatus(new_status)
        ):
            raise ValidationException(
                f"Invalid status transition: {current_status} → {new_status}"
            )

        valid_extra = {k: v for k, v in fields.items() if k in _ALLOWED_UPDATE_STATUS_FIELDS}

        async def do_update(conn):
            update_parts = ["status = $2", "updated_at = NOW()"]
            values = [run_id, new_status]
            param_num = 3

            for field, value in valid_extra.items():
                if field == "review_items":
                    update_parts.append(f"{field} = ${param_num}::jsonb")
                    values.append(json.dumps(value) if value is not None else None)
                else:
                    update_parts.append(f"{field} = ${param_num}")
                    values.append(value)
                param_num += 1

            set_clause = ", ".join(update_parts)
            query_sql = (
                "UPDATE agent_runs SET " + set_clause  # noqa: ignore principle linter - allowlisted field names
                + " WHERE id = $1 RETURNING *"
            )
            row = await conn.fetchrow(query_sql, *values)
            return AgentRun(**dict(row))

        return await self._execute_query(do_update, "Failed to update agent run status")

    async def count_active(self, user_id: str) -> int:
        """Count running + review_pending runs for user."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT COUNT(*) AS cnt FROM agent_runs
                WHERE user_id = $1 AND status IN ('running', 'review_pending')
                """,
                user_id,
            )
            return int(row["cnt"])

        return await self._execute_query(query, "Failed to count active agent runs")

    async def claim_next_queued(
        self, user_id: str, concurrency_limit: int = 5
    ) -> Optional[AgentRun]:
        """Atomically claim the next queued run if under concurrency limit.

        Uses CTE to count active runs and claim next queued run in a single
        atomic statement with SKIP LOCKED to prevent double-claiming.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                WITH active_count AS (
                    SELECT COUNT(*) AS cnt FROM agent_runs
                    WHERE user_id = $1 AND status IN ('running', 'review_pending')
                ),
                next_queued AS (
                    SELECT id FROM agent_runs
                    WHERE user_id = $1 AND status = 'queued'
                    ORDER BY created_at LIMIT 1
                    FOR UPDATE SKIP LOCKED
                )
                UPDATE agent_runs SET status = 'running', started_at = NOW()
                WHERE id = (SELECT id FROM next_queued)
                  AND (SELECT cnt FROM active_count) < $2
                RETURNING *
                """,
                user_id,
                concurrency_limit,
            )
            return AgentRun(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to claim next queued agent run")

    async def list_by_user(
        self,
        user_id: str,
        status: Optional[str] = None,
        limit: int = 20,
    ) -> List[AgentRun]:
        """List agent runs for a user, ordered by created_at DESC."""

        async def query(conn):
            if status is not None:
                rows = await conn.fetch(
                    """
                    SELECT * FROM agent_runs
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    LIMIT $3
                    """,
                    user_id,
                    status,
                    limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM agent_runs
                    WHERE user_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    user_id,
                    limit,
                )
            return [AgentRun(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list agent runs")

    async def get_by_id_internal(self, run_id: str) -> Optional[AgentRun]:
        """Get agent run by ID without user scoping. Internal use only (callbacks)."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM agent_runs WHERE id = $1",
                run_id,
            )
            return AgentRun(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch agent run")

    async def mark_interrupted_on_startup(self, user_id: Optional[str] = None) -> int:
        """Mark all running/review_pending runs as interrupted.

        If user_id is None, marks all users' runs (startup cleanup).
        Returns the count of affected rows.
        """

        async def query(conn):
            if user_id is not None:
                result = await conn.execute(
                    """
                    UPDATE agent_runs
                    SET status = 'interrupted', updated_at = NOW()
                    WHERE user_id = $1 AND status IN ('running', 'review_pending')
                    """,
                    user_id,
                )
            else:
                result = await conn.execute(
                    """
                    UPDATE agent_runs
                    SET status = 'interrupted', updated_at = NOW()
                    WHERE status IN ('running', 'review_pending')
                    """
                )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to mark interrupted agent runs")


agent_runs_dao = AgentRunsDAO()
