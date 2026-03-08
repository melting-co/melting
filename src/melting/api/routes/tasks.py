"""Task routes - CRUD for unified task system."""

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.task_manager import task_manager

router = APIRouter()


class CreateTaskRequest(BaseModel):
    title: str
    description: Optional[str] = None
    priority: str = "medium"
    due_date: Optional[datetime] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    contact_id: Optional[str] = None


class UpdateTaskRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    due_date: Optional[datetime] = None


@router.get("")
@handle_exceptions
async def get_tasks(
    status: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    company_id: Optional[str] = Query(None),
    job_id: Optional[str] = Query(None),
    contact_id: Optional[str] = Query(None),
    include_completed: bool = Query(False),
    sort_by: str = Query("priority"),
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List tasks with filters."""
    result = await task_manager.get_tasks(
        user_id=current_user.user_id,
        status=status,
        type=type,
        priority=priority,
        company_id=company_id,
        job_id=job_id,
        contact_id=contact_id,
        include_completed=include_completed,
        sort_by=sort_by,
    )
    return {"status": "success", "data": result}


@router.post("", status_code=201)
@handle_exceptions
async def create_task(
    request: CreateTaskRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a misc task."""
    task = await task_manager.create_task(
        user_id=current_user.user_id,
        title=request.title,
        description=request.description,
        priority=request.priority,
        due_date=request.due_date,
        company_id=request.company_id,
        job_id=request.job_id,
        contact_id=request.contact_id,
    )
    return {"status": "success", "message": "Task created", "data": task}


@router.patch("/{task_id}")
@handle_exceptions
async def update_task(
    task_id: str,
    request: UpdateTaskRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update a task."""
    task = await task_manager.update_task(
        user_id=current_user.user_id,
        task_id=task_id,
        title=request.title,
        description=request.description,
        status=request.status,
        priority=request.priority,
        due_date=request.due_date,
    )
    return {"status": "success", "data": task}


@router.delete("/{task_id}", status_code=204)
@handle_exceptions
async def delete_task(
    task_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> None:
    """Delete a misc task."""
    await task_manager.delete_task(
        user_id=current_user.user_id,
        task_id=task_id,
    )
