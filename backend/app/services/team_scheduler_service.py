"""Read-only team scheduler plan built on the existing dispatch scorer."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Task
from app.services import channel_service, dispatch_service

_ACTIVE_STATUSES = ("pending", "running", "waiting_human")
_PRIORITY_ORDER = {"urgent": 0, "high": 1, "normal": 2, "low": 3}


def _status_counts(db: Session, channel_id: int) -> dict[str, int]:
    """Count every task state for the channel."""
    counts = {key: 0 for key in ("pending", "running", "waiting_human", "done", "failed", "cancelled")}
    rows = db.execute(
        select(Task.status, func.count(Task.id))
        .where(Task.channel_id == channel_id)
        .group_by(Task.status)
    ).all()
    for status, count in rows:
        counts[str(status)] = int(count)
    return counts


def _is_blocked(task: Task, done_ids: set[int]) -> bool:
    """A pending task is blocked when its dependency is not finished yet."""
    return (
        task.status == "pending"
        and task.depends_on_task_id is not None
        and task.depends_on_task_id not in done_ids
    )


def _brief(task: Task) -> dict:
    """Serialize the small scheduler-facing projection of one task."""
    return {
        "id": task.id,
        "title": task.title,
        "priority": task.priority,
        "required_tags": task.required_tags,
        "assignee_agent_id": task.assignee_agent_id,
        "depends_on_task_id": task.depends_on_task_id,
    }


def _sort_key(task: Task) -> tuple[int, int]:
    """Order ready work by priority first, then oldest task id first."""
    return (_PRIORITY_ORDER.get(task.priority, 9), task.id)


def _hint(next_task: Task | None, candidates: list[dict], recommended: int | None,
          blocked: list[Task]) -> str:
    """Turn the plan into one plain-language next-step sentence."""
    if next_task is None:
        if blocked:
            return f"{len(blocked)} 个任务等待依赖完成后才可派发"
        return "当前没有待派任务"
    if next_task.assignee_agent_id is not None:
        return f"下一手 #{next_task.id}「{next_task.title}」已指定负责人"
    candidate = next((item for item in candidates if item["agent_id"] == recommended), None)
    if candidate is not None:
        return f"下一手 #{next_task.id}「{next_task.title}」建议 @{candidate['handle']}（{candidate['score']} 分）"
    return f"下一手 #{next_task.id}「{next_task.title}」暂无满足 required_tags 的可用成员"


def _build_plan_payload(db: Session, channel_id: int, counts: dict[str, int],
                        next_task: Task | None, ready: list[Task],
                        blocked: list[Task]) -> dict:
    """Attach candidate scoring and a plain-language hint to the plan."""
    candidates: list[dict] = []
    recommended: int | None = None
    if next_task is not None:
        preview = dispatch_service.preview_dispatch(db, channel_id, next_task.required_tags)
        candidates = preview["candidates"]
        recommended = next_task.assignee_agent_id or preview["recommended_agent_id"]
    return {
        "channel_id": channel_id,
        "counts": counts,
        "next_task": _brief(next_task) if next_task is not None else None,
        "ready": [_brief(task) for task in ready],
        "blocked": [_brief(task) for task in blocked],
        "recommended_agent_id": recommended,
        "candidates": candidates,
        "hint": _hint(next_task, candidates, recommended, blocked),
    }


def build_scheduler_plan(db: Session, channel_id: int) -> dict:
    """Return the next-move plan for one channel's task board."""
    channel_service.get_channel(db, channel_id)
    tasks = list(db.scalars(select(Task).where(Task.channel_id == channel_id)).all())
    done_ids = {task.id for task in tasks if task.status == "done"}
    active = [task for task in tasks if task.status in _ACTIVE_STATUSES]
    blocked = [task for task in active if _is_blocked(task, done_ids)]
    ready = sorted(
        [task for task in active if task.status == "pending" and not _is_blocked(task, done_ids)],
        key=_sort_key,
    )
    counts = _status_counts(db, channel_id)
    counts["ready"] = len(ready)
    counts["blocked"] = len(blocked)
    next_task = ready[0] if ready else None
    return _build_plan_payload(db, channel_id, counts, next_task, ready, blocked)


__all__ = ["build_scheduler_plan"]
