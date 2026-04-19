"""Tasks DAO - manages user task data."""

from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import Task
from melting.core.utils.jsonb_utils import row_to_dict


class TasksDAO(BaseDAO):
    """Data access for user tasks."""

    async def create(
        self,
        user_id: str,
        title: str,
        type: str,
        priority: str = "medium",
        status: str = "pending",
        description: Optional[str] = None,
        due_date=None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        source_id: Optional[str] = None,
    ) -> Task:
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_tasks (user_id, title, type, priority, status, description,
                                       due_date, company_id, job_id, contact_id, source_id)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                RETURNING *
                """,
                user_id, title, type, priority, status, description,
                due_date, company_id, job_id, contact_id, source_id,
            )
            return Task(**dict(row))

        return await self._execute_query(query, "Failed to create task")

    async def get_by_id(self, user_id: str, task_id: str) -> Optional[Task]:
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_tasks WHERE id = $1 AND user_id = $2",
                task_id, user_id,
            )
            return Task(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch task")

    async def get_tasks(
        self,
        user_id: str,
        status: Optional[str] = None,
        type: Optional[str] = None,
        priority: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        include_completed: bool = False,
        sort_by: str = "priority",
    ) -> List[Dict[str, Any]]:
        async def query(conn):
            conditions = ["t.user_id = $1"]
            values: list = [user_id]
            param_num = 2

            if status:
                conditions.append(f"t.status = ${param_num}")
                values.append(status)
                param_num += 1
            elif not include_completed:
                conditions.append("t.status NOT IN ('completed', 'skipped')")

            if type:
                conditions.append(f"t.type = ${param_num}")
                values.append(type)
                param_num += 1

            if priority:
                conditions.append(f"t.priority = ${param_num}")
                values.append(priority)
                param_num += 1

            if company_id:
                conditions.append(f"t.company_id = ${param_num}")
                values.append(company_id)
                param_num += 1

            if job_id:
                conditions.append(f"t.job_id = ${param_num}")
                values.append(job_id)
                param_num += 1

            if contact_id:
                conditions.append(f"t.contact_id = ${param_num}")
                values.append(contact_id)
                param_num += 1

            where_clause = " AND ".join(conditions)

            if sort_by == "due_date":
                order = "t.due_date ASC NULLS LAST, t.created_at DESC"
            else:
                order = """
                    CASE t.priority WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 END,
                    t.due_date ASC NULLS LAST,
                    t.created_at DESC
                """  # noqa: E501

            base_query = """
                SELECT t.*,
                       c.name AS company_name,
                       co.first_name || ' ' || co.last_name AS contact_name
                FROM user_tasks t
                LEFT JOIN companies c ON c.id = t.company_id
                LEFT JOIN contacts co ON co.id = t.contact_id
                WHERE
            """
            query_str = base_query + where_clause + " ORDER BY " + order

            rows = await conn.fetch(query_str, *values)
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tasks")

    async def update(self, task_id: str, user_id: str, **fields) -> Optional[Task]:
        async def query(conn):
            update_parts = []
            values = [task_id, user_id]
            param_num = 3

            for field_name in ("title", "description", "status", "priority", "due_date", "completed_at"):
                if field_name in fields:
                    update_parts.append(f"{field_name} = ${param_num}")
                    values.append(fields[field_name])
                    param_num += 1

            if not update_parts:
                row = await conn.fetchrow(
                    "SELECT * FROM user_tasks WHERE id = $1 AND user_id = $2",
                    task_id, user_id,
                )
                return Task(**dict(row)) if row else None

            set_clause = ", ".join(update_parts)
            query_str = "UPDATE user_tasks SET " + set_clause + " WHERE id = $1 AND user_id = $2 RETURNING *"
            row = await conn.fetchrow(query_str, *values)
            return Task(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update task")

    async def delete(self, task_id: str, user_id: str) -> bool:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE id = $1 AND user_id = $2",
                task_id, user_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete task")

    async def delete_by_job(self, user_id: str, job_id: str) -> int:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE user_id = $1 AND job_id = $2",
                user_id, job_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to delete tasks by job")

    async def delete_by_contact(self, user_id: str, contact_id: str) -> int:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to delete tasks by contact")

    async def delete_by_company(self, user_id: str, company_id: str) -> int:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE user_id = $1 AND company_id = $2",
                user_id, company_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to delete tasks by company")

    async def delete_by_source(self, user_id: str, source_id: str) -> int:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE user_id = $1 AND source_id = $2",
                user_id, source_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to delete tasks by source")

    async def complete_by_entity(
        self,
        user_id: str,
        type: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        source_id: Optional[str] = None,
    ) -> int:
        async def query(conn):
            conditions = ["user_id = $1", "type = $2", "status NOT IN ('completed', 'skipped')"]
            values: list = [user_id, type]
            param_num = 3

            if job_id:
                conditions.append(f"job_id = ${param_num}")
                values.append(job_id)
                param_num += 1
            if contact_id:
                conditions.append(f"contact_id = ${param_num}")
                values.append(contact_id)
                param_num += 1
            if source_id:
                conditions.append(f"source_id = ${param_num}")
                values.append(source_id)
                param_num += 1

            where_clause = " AND ".join(conditions)
            query_str = "UPDATE user_tasks SET status = 'completed', completed_at = NOW() WHERE " + where_clause
            result = await conn.execute(query_str, *values)
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to complete tasks by entity")

    async def find_by_entity(
        self,
        user_id: str,
        type: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        source_id: Optional[str] = None,
    ) -> Optional[Task]:
        async def query(conn):
            conditions = ["user_id = $1", "type = $2", "status NOT IN ('completed', 'skipped')"]
            values: list = [user_id, type]
            param_num = 3

            if job_id:
                conditions.append(f"job_id = ${param_num}")
                values.append(job_id)
                param_num += 1
            if contact_id:
                conditions.append(f"contact_id = ${param_num}")
                values.append(contact_id)
                param_num += 1
            if source_id:
                conditions.append(f"source_id = ${param_num}")
                values.append(source_id)
                param_num += 1

            where_clause = " AND ".join(conditions)
            query_str = "SELECT * FROM user_tasks WHERE " + where_clause
            row = await conn.fetchrow(query_str, *values)
            return Task(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to find task by entity")

    async def update_title_by_entity(
        self, user_id: str, type: str, job_id: str, new_title: str
    ) -> int:
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE user_tasks SET title = $1
                WHERE user_id = $2 AND type = $3 AND job_id = $4
                  AND status NOT IN ('completed', 'skipped')
                """,
                new_title, user_id, type, job_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to update task title by entity")

    async def get_summary(self, user_id: str) -> Dict[str, Any]:
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT type, COUNT(*) AS type_count
                FROM user_tasks
                WHERE user_id = $1
                  AND status NOT IN ('completed', 'skipped')
                GROUP BY type
                """,
                user_id,
            )

            total_row = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status IN ('completed', 'skipped')) AS completed
                FROM user_tasks WHERE user_id = $1
                """,
                user_id,
            )

            by_type = {row["type"]: row["type_count"] for row in rows}
            return {
                "total": total_row["total"],
                "completed": total_row["completed"],
                "by_type": by_type,
            }

        return await self._execute_query(query, "Failed to get task summary")

    async def delete_by_type_and_job(self, user_id: str, type: str, job_id: str) -> int:
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_tasks WHERE user_id = $1 AND type = $2 AND job_id = $3",
                user_id, type, job_id,
            )
            return int(result.split(" ")[1])

        return await self._execute_query(query, "Failed to delete tasks by type and job")


tasks_dao = TasksDAO()
