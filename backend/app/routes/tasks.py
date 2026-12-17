"""Admin task board endpoints."""

import asyncio
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models import Agent, AgentRun, ChannelMember, Message, Task, User
from app.realtime.hub import manager
from app.routes.deps import require_admin
from app.schemas.common import Data, Page
from app.schemas.message import MessageOut
from app.schemas.task import (
    DispatchPreviewOut, DispatchPreviewRequest, SchedulerOverviewOut, SchedulerPlanOut,
    TaskAssignRequest, TaskCheckpointRequest, TaskCreate, TaskDetail, TaskOut, TaskRequeue, TaskReviewRequest,
    TaskStatus, TaskUpdate,
)
from app.services import dispatch_service, error_text, muse_direct_client, task_service, team_scheduler_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(require_admin)])


def _task_detail(db: Session, task_id: int) -> TaskDetail:
    """Load and validate a task detail DTO."""
    return TaskDetail.model_validate(task_service.get_task_detail(db, task_id))


async def _broadcast_woken(woken: list[tuple[Task, list[AgentRun]]]) -> None:
    """Broadcast every downstream task woken by a finished dependency."""
    for child, runs in woken:
        await manager.broadcast(child.channel_id, "task.updated", task_service.task_to_dict(child))
        for run in runs:
            await manager.broadcast(child.channel_id, "agent.run", task_service.run_to_dict(run))


@router.get("", response_model=Data[Page[TaskOut]])
def list_tasks(
    channel_id: int | None = Query(default=None, gt=0),
    status: TaskStatus | None = Query(default=None),
    assignee_agent_id: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """List tasks with board filters and pagination."""
    tasks, total = task_service.list_tasks(db, page, page_size, channel_id, status, assignee_agent_id)
    items = [TaskOut.model_validate(task_service.task_to_dict(task)) for task in tasks]
    return {"data": {"items": items, "total": total, "page": page, "page_size": page_size}}


@router.post("", response_model=Data[TaskDetail], status_code=201)
async def create_task(
    payload: TaskCreate,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Create a task, publish a task_card and notify subscribers."""
    task, card, runs, created = task_service.create_task(db, payload, user)
    if not created:
        response.status_code = 200
        return {"data": _task_detail(db, task.id)}
    data = _task_detail(db, task.id)
    await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
    await manager.broadcast(
        task.channel_id, "message.created", MessageOut.model_validate(card).model_dump(mode="json")
    )
    for run in runs:
        await manager.broadcast(task.channel_id, "agent.run", task_service.run_to_dict(run))
    return {"data": data}


@router.post("/dispatch-preview", response_model=Data[DispatchPreviewOut])
def dispatch_preview(payload: DispatchPreviewRequest, db: Session = Depends(get_db)) -> dict:
    """Rank members by skill, readiness, workload and cached Muse quota."""
    preview = dispatch_service.preview_dispatch(db, payload.channel_id, payload.required_tags)
    return {"data": DispatchPreviewOut.model_validate(preview)}


@router.get("/scheduler-plan", response_model=Data[SchedulerPlanOut])
def scheduler_plan(channel_id: int = Query(gt=0), db: Session = Depends(get_db)) -> dict:
    """Return the next-move plan for one channel's task board."""
    plan = team_scheduler_service.build_scheduler_plan(db, channel_id)
    return {"data": SchedulerPlanOut.model_validate(plan)}


@router.get("/scheduler-overview", response_model=Data[SchedulerOverviewOut])
def scheduler_overview(db: Session = Depends(get_db)) -> dict:
    """Return the cross-channel next-move queue."""
    overview = team_scheduler_service.build_scheduler_overview(db)
    return {"data": SchedulerOverviewOut.model_validate(overview)}


def _fetch_agent_native_tasks(snapshot) -> list[dict]:
    """Fetch one muse_direct agent's native tasks safely without breaking the board."""
    try:
        rows = muse_direct_client.list_native_tasks(snapshot)
    except Exception:  # noqa: BLE001
        return []
    return [
        {**row, "agent_id": snapshot.id, "agent_handle": snapshot.handle, "agent_name": snapshot.display_name}
        for row in rows
    ]


@router.get("/muse-native")
async def list_muse_native_tasks(
    channel_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> dict:
    """Pull real native scheduled tasks/reminders from muse_direct agents in this channel."""
    stmt = select(Agent).where(
        Agent.transport == "muse_direct",
        Agent.muse_cookie_enc.is_not(None),
        Agent.status != "auth_expired",
    )
    if channel_id is not None:
        stmt = stmt.join(ChannelMember, ChannelMember.agent_id == Agent.id).where(ChannelMember.channel_id == channel_id)
    agents = list(db.scalars(stmt.order_by(Agent.id.asc())).all())
    snapshots = [
        SimpleNamespace(
            id=a.id, handle=a.handle, display_name=a.display_name,
            muse_cookie_enc=a.muse_cookie_enc, muse_proxy_url=a.muse_proxy_url,
        )
        for a in agents
    ]
    if not snapshots:
        return {"data": {"items": []}}
    batches = await asyncio.gather(*(asyncio.to_thread(_fetch_agent_native_tasks, snap) for snap in snapshots))
    items = [row for batch in batches for row in batch]
    return {"data": {"items": items}}


@router.post("/muse-native/{agent_id}/{job_id}/{action}")
async def control_muse_native_task(
    agent_id: int,
    job_id: str,
    action: Literal["pause", "resume", "run", "delete"],
    db: Session = Depends(get_db),
) -> dict:
    """Pause, resume, run or delete a native Meta Muse task directly from the board."""
    agent = db.get(Agent, agent_id)
    if agent is None:
        raise NotFoundError(f"智能体 {agent_id} 不存在")
    if agent.transport != "muse_direct" or not agent.muse_cookie_enc:
        raise ConflictError("该成员未启用 Meta Muse 直连")
    snap = SimpleNamespace(
        id=agent.id, handle=agent.handle,
        muse_cookie_enc=agent.muse_cookie_enc, muse_proxy_url=agent.muse_proxy_url,
    )
    try:
        result = await asyncio.to_thread(muse_direct_client.control_native_task, snap, job_id, action)
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, AppError):
            raise
        raise ConflictError(f"操作 Meta 原生任务失败：{error_text.safe_user_error(str(exc))}") from exc
    return {"data": {"ok": True, "result": result}}


@router.get("/{task_id}", response_model=Data[TaskDetail])
def get_task(task_id: int, db: Session = Depends(get_db)) -> dict:
    """Return a task with its agent run and step timeline."""
    return {"data": _task_detail(db, task_id)}


@router.patch("/{task_id}", response_model=Data[TaskDetail])
async def update_task(
    task_id: int, payload: TaskUpdate, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Patch task fields or perform a guarded CAS status transition."""
    task = task_service.update_task(db, task_id, payload, user.username)
    woken = task_service.wake_downstream_tasks(db, task)
    await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
    await _broadcast_woken(woken)
    return {"data": _task_detail(db, task.id)}


@router.post("/{task_id}/checkpoint", response_model=Data[TaskDetail])
async def save_task_checkpoint(
    task_id: int, payload: TaskCheckpointRequest, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Save a resumable checkpoint for a long-running task."""
    task = task_service.save_checkpoint(db, task_id, payload, user.username)
    await manager.broadcast(task["channel_id"], "task.updated", task)
    return {"data": _task_detail(db, task_id)}


@router.post("/{task_id}/assign", response_model=Data[TaskDetail])
async def assign_task(
    task_id: int, payload: TaskAssignRequest, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Assign one pending task to the chosen agent (one-click scheduler action)."""
    task = task_service.get_task(db, task_id)
    if task.status != "pending":
        raise ConflictError("只有待派任务可以一键派单")
    task = task_service.update_task(
        db, task_id, TaskUpdate(assignee_agent_id=payload.assignee_agent_id), user.username
    )
    await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
    return {"data": _task_detail(db, task_id)}


@router.post("/{task_id}/requeue", response_model=Data[TaskDetail])
async def requeue_task(
    task_id: int, payload: TaskRequeue, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Reopen a failed/cancelled task to the pool or an explicit assignee."""
    task, runs = task_service.requeue_task(db, task_id, payload.assignee_agent_id, user.username)
    await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
    for run in runs:
        await manager.broadcast(task.channel_id, "agent.run", task_service.run_to_dict(run))
    return {"data": _task_detail(db, task.id)}


@router.post("/{task_id}/review", response_model=Data[TaskDetail])
async def review_task(
    task_id: int, payload: TaskReviewRequest, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Approve or reject a task waiting for human acceptance through CAS."""
    task, runs, woken = task_service.review_task(db, task_id, payload, user.username)
    await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
    for run in runs:
        await manager.broadcast(task.channel_id, "agent.run", task_service.run_to_dict(run))
    await _broadcast_woken(woken)
    return {"data": _task_detail(db, task.id)}
