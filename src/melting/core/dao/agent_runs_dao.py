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
        concurrency_limit: int,
        session_id: Optional[str] = None,
        company_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        workflow_params: Optional[dict] = None,
    ) -> Optional[AgentRun]:
        """Create a new agent run if under the concurrency limit.

        Returns None if the user already has `concurrency_limit` active runs.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO agent_runs (
                    user_id, type, model,
                    session_id, company_id,
                    workflow_name, workflow_params
                )
                SELECT $1, $2, $3, $4, $5, $6, $7::jsonb
                WHERE (
                    SELECT COUNT(*) FROM agent_runs
                    WHERE user_id = $1 AND status IN ('running', 'review_pending')
                ) < $8
                RETURNING *
                """,
                user_id,
                type,
                model,
                session_id,
                company_id,
                workflow_name,
                json.dumps(workflow_params) if workflow_params is not None else None,
                concurrency_limit,
            )
            if row is None:
                return None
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

    async def update_tokens(
        self, run_id: str, total_input_tokens: int, total_output_tokens: int,
        total_cost_cents, tool_call_count: int,
    ) -> AgentRun:
        """Update token totals on a run without changing status. Used for cancelled runs."""

        async def do_update(conn):
            row = await conn.fetchrow(
                """
                UPDATE agent_runs SET
                    total_input_tokens = $2,
                    total_output_tokens = $3,
                    total_cost_cents = $4,
                    tool_call_count = $5,
                    updated_at = NOW()
                WHERE id = $1
                RETURNING *
                """,
                run_id,
                total_input_tokens,
                total_output_tokens,
                total_cost_cents,
                tool_call_count,
            )
            return AgentRun(**dict(row))

        return await self._execute_query(do_update, "Failed to update agent run tokens")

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

    async def get_total_cost_for_user(self, user_id: str) -> int:
        """Get total agent spend for a user in cents (rounded)."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT COALESCE(SUM(total_cost_cents), 0) AS total FROM agent_runs WHERE user_id = $1",
                user_id,
            )
            return int(round(float(row["total"])))

        return await self._execute_query(query, "Failed to get total cost for user")

    async def get_spend_for_user(self, user_id: str) -> dict:
        """Get per-day and per-run breakdown for a single user."""
        async def query(conn):
            by_day = await conn.fetch(
                """SELECT DATE(created_at) AS day,
                          COUNT(*) AS run_count,
                          ROUND(SUM(total_cost_cents))::INTEGER AS cost_cents
                   FROM agent_runs WHERE user_id = $1
                   GROUP BY DATE(created_at)
                   ORDER BY day DESC""",
                user_id,
            )
            runs = await conn.fetch(
                """SELECT id, model, status, total_cost_cents,
                          total_input_tokens, total_output_tokens,
                          created_at, completed_at
                   FROM agent_runs WHERE user_id = $1
                   ORDER BY created_at DESC
                   LIMIT 50""",
                user_id,
            )
            return {
                "by_day": [dict(r) for r in by_day],
                "runs": [dict(r) for r in runs],
            }

        return await self._execute_query(query, "Failed to get spend for user")


agent_runs_dao = AgentRunsDAO()
