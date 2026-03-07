"""Task Manager - business logic for unified task system."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from melting.core.dao.tasks_dao import tasks_dao
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.models.tasks import TaskPriority, TaskStatus, TaskType
from melting.infra.logging import app_logger

VALID_TYPES = {t.value for t in TaskType}
VALID_STATUSES = {s.value for s in TaskStatus}
VALID_PRIORITIES = {p.value for p in TaskPriority}

VALID_TRANSITIONS = {
    "pending": {"in_progress", "completed", "skipped"},
    "in_progress": {"completed", "skipped", "pending"},
    "completed": {"pending"},
    "skipped": {"pending"},
}


class TaskManager:
    """Central business logic for task operations."""

    async def create_task(
        self,
        user_id: str,
        title: str,
        description: Optional[str] = None,
        priority: str = "medium",
        due_date: Optional[datetime] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a misc task (user-facing)."""
        self._validate_priority(priority)
        if not title or not title.strip():
            raise ValidationException("Task title is required")
        if len(title) > 255:
            raise ValidationException("Task title must be 255 characters or fewer")

        task = await tasks_dao.create(
            user_id=user_id,
            title=title.strip(),
            type="misc",
            priority=priority,
            description=description,
            due_date=due_date,
            company_id=company_id,
            job_id=job_id,
            contact_id=contact_id,
        )
        app_logger.info(f"Task created: {task.id} for user {user_id}")
        return task.model_dump()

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
    ) -> Dict[str, Any]:
        """List tasks with filters."""
        if status and status not in VALID_STATUSES:
            raise ValidationException(f"Invalid status '{status}'. Valid: {', '.join(sorted(VALID_STATUSES))}")
        if type and type not in VALID_TYPES:
            raise ValidationException(f"Invalid type '{type}'. Valid: {', '.join(sorted(VALID_TYPES))}")
        if priority and priority not in VALID_PRIORITIES:
            raise ValidationException(f"Invalid priority '{priority}'. Valid: {', '.join(sorted(VALID_PRIORITIES))}")

        tasks = await tasks_dao.get_tasks(
            user_id=user_id,
            status=status,
            type=type,
            priority=priority,
            company_id=company_id,
            job_id=job_id,
            contact_id=contact_id,
            include_completed=include_completed,
            sort_by=sort_by,
        )
        summary = await tasks_dao.get_summary(user_id)
        return {"tasks": tasks, "summary": summary}

    async def get_task(self, user_id: str, task_id: str) -> Dict[str, Any]:
        """Get a single task by ID."""
        task = await tasks_dao.get_by_id(user_id, task_id)
        if not task:
            raise ResourceNotFoundException(f"Task {task_id} not found")
        return task.model_dump()

    async def update_task(
        self,
        user_id: str,
        task_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Update a task."""
        task = await tasks_dao.get_by_id(user_id, task_id)
        if not task:
            raise ResourceNotFoundException(f"Task {task_id} not found")

        # Only misc tasks can have title/description edited
        if task.type != "misc" and (title is not None or description is not None):
            raise ValidationException("Cannot edit title or description of system tasks")

        if priority is not None:
            self._validate_priority(priority)

        update_fields: Dict[str, Any] = {}

        if title is not None:
            if not title.strip():
                raise ValidationException("Task title cannot be empty")
            if len(title) > 255:
                raise ValidationException("Task title must be 255 characters or fewer")
            update_fields["title"] = title.strip()

        if description is not None:
            update_fields["description"] = description

        if status is not None:
            self._validate_status_transition(task.status, status)
            update_fields["status"] = status
            if status == "completed":
                update_fields["completed_at"] = datetime.now(timezone.utc)
            elif status == "pending" and task.status in ("completed", "skipped"):
                update_fields["completed_at"] = None

        if priority is not None:
            update_fields["priority"] = priority

        if due_date is not None:
            update_fields["due_date"] = due_date

        updated = await tasks_dao.update(task_id, user_id, **update_fields)
        if not updated:
            raise ResourceNotFoundException(f"Task {task_id} not found")
        app_logger.info(f"Task updated: {task_id}")
        return updated.model_dump()

    async def delete_task(self, user_id: str, task_id: str) -> None:
        """Delete a misc task (user-facing)."""
        task = await tasks_dao.get_by_id(user_id, task_id)
        if not task:
            raise ResourceNotFoundException(f"Task {task_id} not found")
        if task.type != "misc":
            raise ValidationException("System tasks cannot be deleted")

        await tasks_dao.delete(task_id, user_id)
        app_logger.info(f"Task deleted: {task_id}")

    async def create_system_task(
        self,
        user_id: str,
        title: str,
        type: str,
        priority: str = "medium",
        due_date: Optional[datetime] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        source_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Create a system task with dedup."""
        # Check for existing non-completed task
        existing = await tasks_dao.find_by_entity(
            user_id=user_id,
            type=type,
            job_id=job_id,
            contact_id=contact_id,
            source_id=source_id,
        )
        if existing:
            app_logger.debug(f"Dedup: skipping system task creation, existing task {existing.id}")
            return existing.model_dump()

        task = await tasks_dao.create(
            user_id=user_id,
            title=title,
            type=type,
            priority=priority,
            due_date=due_date,
            company_id=company_id,
            job_id=job_id,
            contact_id=contact_id,
            source_id=source_id,
        )
        app_logger.info(f"System task created: {task.id} type={type}")
        return task.model_dump()

    async def complete_task_by_entity(
        self,
        user_id: str,
        type: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        source_id: Optional[str] = None,
    ) -> int:
        """Auto-complete tasks by entity match."""
        count = await tasks_dao.complete_by_entity(
            user_id=user_id,
            type=type,
            job_id=job_id,
            contact_id=contact_id,
            source_id=source_id,
        )
        if count > 0:
            app_logger.info(f"Auto-completed {count} {type} task(s)")
        return count

    async def delete_tasks_by_entity(
        self,
        user_id: str,
        job_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        type: Optional[str] = None,
    ) -> int:
        """Delete tasks when source entity is removed."""
        if type and job_id:
            count = await tasks_dao.delete_by_type_and_job(user_id, type, job_id)
        elif job_id:
            count = await tasks_dao.delete_by_job(user_id, job_id)
        elif contact_id:
            count = await tasks_dao.delete_by_contact(user_id, contact_id)
        elif company_id:
            count = await tasks_dao.delete_by_company(user_id, company_id)
        else:
            return 0

        if count > 0:
            app_logger.info(f"Deleted {count} task(s) for entity cleanup")
        return count

    async def delete_tasks_by_source(self, user_id: str, source_id: str) -> int:
        """Delete tasks by source_id (e.g., message_id)."""
        count = await tasks_dao.delete_by_source(user_id, source_id)
        if count > 0:
            app_logger.info(f"Deleted {count} task(s) by source_id")
        return count

    async def update_task_title_by_entity(
        self, user_id: str, type: str, job_id: str, new_title: str
    ) -> int:
        """Update task title when entity state changes."""
        count = await tasks_dao.update_title_by_entity(user_id, type, job_id, new_title)
        if count > 0:
            app_logger.info(f"Updated {count} task title(s) by entity")
        return count

    def _validate_priority(self, priority: str) -> None:
        if priority not in VALID_PRIORITIES:
            raise ValidationException(
                f"Invalid priority '{priority}'. Valid: {', '.join(sorted(VALID_PRIORITIES))}"
            )

    def _validate_status_transition(self, current: str, new: str) -> None:
        if new not in VALID_STATUSES:
            raise ValidationException(
                f"Invalid status '{new}'. Valid: {', '.join(sorted(VALID_STATUSES))}"
            )
        allowed = VALID_TRANSITIONS[current]
        if new not in allowed:
            raise ValidationException(
                f"Invalid status transition from '{current}' to '{new}'"
            )


task_manager = TaskManager()
