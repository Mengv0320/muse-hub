"""Native Meta Muse scheduled-task protocol adapter."""

from app.services.muse_direct.errors import MuseDirectError
from app.services.muse_direct.transport import _session


def list_native_tasks(agent) -> list[dict]:
    """Read Meta Muse's real scheduled tasks/reminders, excluding internal heartbeats."""
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("tasks.list", timeout=12)
    schedules = raw.get("schedules") if isinstance(raw, dict) else []
    items = []
    for row in schedules if isinstance(schedules, list) else []:
        if not isinstance(row, dict) or row.get("is_heartbeat"):
            continue
        job_id = str(row.get("id") or "").strip()
        if not job_id:
            continue
        items.append({
            "job_id": job_id,
            "title": str(row.get("title") or job_id),
            "schedule_key": str(row.get("schedule_key") or ""),
            "mode": str(row.get("mode") or "task"),
            "enabled": bool(row.get("enabled", True)),
            "next_run_at_utc": row.get("next_run_at_utc"),
            "timezone": str(row.get("timezone") or "Asia/Shanghai"),
            "pausable": bool(row.get("pausable", True)),
        })
    return items

def control_native_task(agent, job_id: str, action: str) -> dict:
    """Pause, resume, run or delete a native Meta Muse scheduled task."""
    method_map = {
        "pause": "tasks.pause",
        "resume": "tasks.resume",
        "run": "tasks.run",
        "delete": "tasks.delete",
    }
    method = method_map.get(action)
    if not method:
        raise MuseDirectError(f"不支持的任务操作：{action}")
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json(method, path_params={"job_id": job_id}, body={}, timeout=15) or {"ok": True}

def list_recent_scheduled_runs(agent, limit: int = 8) -> list[dict]:
    """Return recent Meta native scheduled task runs for proactive delivery fallback."""
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("tasks.runs", body={"limit": limit}, timeout=15)
    runs = raw.get("runs") if isinstance(raw, dict) else raw
    return [row for row in runs if isinstance(row, dict)] if isinstance(runs, list) else []


__all__ = [
    "list_native_tasks",
    "control_native_task",
    "list_recent_scheduled_runs",
]
