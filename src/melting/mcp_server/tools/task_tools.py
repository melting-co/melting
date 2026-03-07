"""MCP tools for unified task system."""

from typing import Annotated, List, Literal, Optional

from fastmcp.dependencies import Depends
from pydantic import BaseModel, Field

from melting.core.exceptions import ValidationException
from melting.core.task_manager import task_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id

TaskStatus = Literal["pending", "in_progress", "completed", "skipped"]
TaskType = Literal["interview", "application", "email", "respond", "misc"]
TaskPriority = Literal["high", "medium", "low"]


class TaskSummary(BaseModel):
    id: str
    title: str
    type: str
    status: str
    priority: str
    due_date: Optional[str] = None
    company_name: Optional[str] = None
    contact_name: Optional[str] = None


class TaskResult(BaseModel):
    task: dict


class TaskListResult(BaseModel):
    tasks: List[TaskSummary]
    count: int
    summary: dict


class TaskDeleteResult(BaseModel):
    success: bool


@mcp.tool
async def create_task(
    title: Annotated[str, Field(description="Task title")],
    description: Annotated[Optional[str], Field(description="Task description")] = None,
    due_date: Annotated[Optional[str], Field(description="Due date in ISO format")] = None,
    priority: Annotated[TaskPriority, Field(description="Task priority: high, medium, low")] = "medium",
    company_id: Annotated[Optional[str], Field(description="Link to company UUID")] = None,
    job_id: Annotated[Optional[str], Field(description="Link to job UUID")] = None,
    contact_id: Annotated[Optional[str], Field(description="Link to contact UUID")] = None,
    user_id: str = Depends(get_current_user_id),
) -> TaskResult:
    """Create a personal task for your job search. Use for reminders, to-dos, or follow-ups."""
    from datetime import datetime

    parsed_due_date = None
    if due_date:
        try:
            parsed_due_date = datetime.fromisoformat(due_date)
        except ValueError:
            raise ValidationException(f"Invalid due_date format '{due_date}'. Use ISO format (e.g., '2026-03-15' or '2026-03-15T10:00:00')")

    task = await task_manager.create_task(
        user_id=user_id,
        title=title,
        description=description,
        priority=priority,
        due_date=parsed_due_date,
        company_id=company_id,
        job_id=job_id,
        contact_id=contact_id,
    )
    return TaskResult(task=task)


@mcp.tool
async def get_tasks(
    status: Annotated[Optional[TaskStatus], Field(description="Filter: pending, in_progress, completed, skipped")] = None,
    type: Annotated[Optional[TaskType], Field(description="Filter: interview, application, email, respond, misc")] = None,
    priority: Annotated[Optional[TaskPriority], Field(description="Filter: high, medium, low")] = None,
    company_id: Annotated[Optional[str], Field(description="Filter by company UUID")] = None,
    include_completed: Annotated[bool, Field(description="Include completed/skipped tasks")] = False,
    user_id: str = Depends(get_current_user_id),
) -> TaskListResult:
    """List your tasks with optional filters. Shows pending tasks by default."""
    result = await task_manager.get_tasks(
        user_id=user_id,
        status=status,
        type=type,
        priority=priority,
        company_id=company_id,
        include_completed=include_completed,
    )
    summaries = [
        TaskSummary(
            id=t["id"],
            title=t["title"],
            type=t["type"],
            status=t["status"],
            priority=t["priority"],
            due_date=t["due_date"].isoformat() if t.get("due_date") else None,
            company_name=t.get("company_name"),
            contact_name=t.get("contact_name"),
        )
        for t in result["tasks"]
    ]
    return TaskListResult(tasks=summaries, count=len(summaries), summary=result["summary"])


@mcp.tool
async def update_task(
    task_id: Annotated[str, Field(description="UUID of the task")],
    status: Annotated[Optional[TaskStatus], Field(description="New status")] = None,
    priority: Annotated[Optional[TaskPriority], Field(description="New priority")] = None,
    title: Annotated[Optional[str], Field(description="New title (misc tasks only)")] = None,
    description: Annotated[Optional[str], Field(description="New description (misc tasks only)")] = None,
    due_date: Annotated[Optional[str], Field(description="New due date in ISO format")] = None,
    user_id: str = Depends(get_current_user_id),
) -> TaskResult:
    """Update a task's status, priority, or details. Use status='completed' to mark done."""
    from datetime import datetime

    parsed_due_date = None
    if due_date:
        try:
            parsed_due_date = datetime.fromisoformat(due_date)
        except ValueError:
            raise ValidationException(f"Invalid due_date format '{due_date}'. Use ISO format (e.g., '2026-03-15' or '2026-03-15T10:00:00')")

    task = await task_manager.update_task(
        user_id=user_id,
        task_id=task_id,
        title=title,
        description=description,
        status=status,
        priority=priority,
        due_date=parsed_due_date,
    )
    return TaskResult(task=task)


@mcp.tool
async def delete_task(
    task_id: Annotated[str, Field(description="UUID of the task to delete (misc tasks only)")],
    user_id: str = Depends(get_current_user_id),
) -> TaskDeleteResult:
    """Delete a personal task. Only works for misc tasks (system tasks are managed automatically)."""
    await task_manager.delete_task(user_id=user_id, task_id=task_id)
    return TaskDeleteResult(success=True)
