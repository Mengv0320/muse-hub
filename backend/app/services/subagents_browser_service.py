"""Business layer for subagent status, remote browser tasks and Noise streams."""

from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models import Agent
from app.services.muse_direct import noise_streams, subagents_browser
from app.services.muse_direct.errors import MuseAuthError
from app.services.workspace_service import get_direct_agent

LIMIT_DEFAULT = 20
LIMIT_MAX = 100
CLIPBOARD_TEXT_MAX = 16384
CONFIRM_HINT = "属于敏感写操作，必须显式确认（confirm=true）才能执行"

_STATUS_HINTS: dict[int, str] = {
    400: "Muse 拒绝了该请求（400）",
    401: "Muse 登录已失效，请在 Agent 设置里更新 Cookie",
    403: "当前 Muse 账号未开通远程浏览器调试权限（403）",
    404: "浏览器任务不存在或已结束（404）",
    429: "Muse 请求过于频繁，请稍后重试",
}


def _gateway_status(exc: BaseException) -> int | None:
    """Read the raw GatewayError.status wrapped by the direct-Muse transport."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(seen) < 8:
        seen.add(id(current))
        if type(current).__name__ == "GatewayError":
            status = getattr(current, "status", None)
            return status if isinstance(status, int) else -1
        current = current.__cause__ or current.__context__
    return None


def _browser_error(exc: BaseException) -> AppError:
    """Map one wrapped direct-Muse browser failure onto a clear Chinese AppError."""
    if isinstance(exc, AppError):
        return exc
    status = _gateway_status(exc)
    if status in _STATUS_HINTS:
        return AppError(_STATUS_HINTS[status], status if status < 500 else 502)
    if isinstance(exc, MuseAuthError):
        return AppError(_STATUS_HINTS[401], 401)
    if "timeout" in type(exc).__name__.lower():
        return AppError("Muse 请求超时，请稍后重试", 504)
    return AppError("远程浏览器操作失败，请稍后重试", 502)


def _is_unsupported(exc: BaseException) -> bool:
    """True when Muse says the subagent route does not exist on this account."""
    if _gateway_status(exc) == 404:
        return True
    text = f"{exc} {getattr(exc, 'payload', '')}".lower()
    return any(marker in text for marker in ("not found", "not_found", "unknown method", "unsupported"))


def _as_count(value: Any, fallback: int) -> int:
    """Keep a positive integer from the gateway, falling back to a derived count."""
    return value if isinstance(value, int) and value >= 0 else fallback


def _empty_subagents(limit: int) -> dict[str, Any]:
    """The graceful 404 shape: an empty list flagged unsupported."""
    return {
        "active": [],
        "active_count": 0,
        "limit": limit,
        "recent": [],
        "recent_count": 0,
        "unsupported": True,
    }


def _subagents_view(raw: Any, limit: int) -> dict[str, Any]:
    """Normalize the gateway doc into the documented response contract."""
    data = raw if isinstance(raw, dict) else {}
    active = data.get("active") if isinstance(data.get("active"), list) else []
    recent = data.get("recent") if isinstance(data.get("recent"), list) else []
    return {
        "active": active,
        "active_count": _as_count(data.get("active_count"), len(active)),
        "limit": _as_count(data.get("limit"), limit),
        "recent": recent,
        "recent_count": _as_count(data.get("recent_count"), len(recent)),
        "scope": data.get("scope") or "descendants",
        "unsupported": False,
    }


async def list_subagents(db: Session, agent_id: int, limit: int = LIMIT_DEFAULT) -> dict[str, Any]:
    """Return active and recent subagents, degrading a 404 to unsupported."""
    agent = get_direct_agent(db, agent_id)
    safe_limit = max(1, min(int(limit), LIMIT_MAX))
    try:
        raw = await asyncio.to_thread(subagents_browser.list_subagents, agent, safe_limit)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        if _is_unsupported(exc):
            return _empty_subagents(safe_limit)
        raise _browser_error(exc) from exc
    return _subagents_view(raw, safe_limit)


async def _debug_access(agent: Agent) -> dict[str, Any]:
    """Read the account-level debug gate, treating a 403 as allowed=false."""
    try:
        raw = await asyncio.to_thread(subagents_browser.browser_debug_access, agent)
    except Exception as exc:  # noqa: BLE001 - the gate is advisory, never fatal
        if _gateway_status(exc) in (403, 404):
            return {"allowed": False, "reason": _browser_error(exc).detail, "raw": None}
        raise _browser_error(exc) from exc
    data = raw if isinstance(raw, dict) else {}
    return {"allowed": bool(data.get("allowed")), "reason": str(data.get("reason") or ""), "raw": data}


async def _computer_context(agent: Agent) -> dict[str, Any]:
    """Read computer.context, collapsing a 403/404 gate to an empty context."""
    try:
        raw = await asyncio.to_thread(subagents_browser.computer_context, agent)
    except Exception as exc:  # noqa: BLE001 - gate failures degrade to an empty list
        if _gateway_status(exc) in (403, 404):
            return {}
        raise _browser_error(exc) from exc
    return raw if isinstance(raw, dict) else {}


def _task_views(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Add a uniform task_id to every computer.context task row."""
    tasks = raw.get("tasks") if isinstance(raw, dict) else None
    if not isinstance(tasks, list):
        return []
    views: list[dict[str, Any]] = []
    for item in tasks:
        if not isinstance(item, dict):
            continue
        view = dict(item)
        view["task_id"] = item.get("task_id") or item.get("browser_task_id") or ""
        views.append(view)
    return views


async def browser_context(db: Session, agent_id: int) -> dict[str, Any]:
    """Aggregate debug access, browser tasks and their latest action snapshot."""
    agent = get_direct_agent(db, agent_id)
    debug = await _debug_access(agent)
    raw = await _computer_context(agent)
    tasks = _task_views(raw)
    return {
        "debug_access": debug,
        "tasks": tasks,
        "active_count": len(tasks),
        "default_desktop_image": raw.get("default_desktop_image"),
        "read_only": True,
        "unsupported": False,
    }


async def browser_task(db: Session, agent_id: int, task_id: str) -> dict[str, Any]:
    """Read one browser task snapshot (browser_task.get)."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    try:
        return await asyncio.to_thread(subagents_browser.browser_task_get, agent, safe_task)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


async def browser_lease(db: Session, agent_id: int, task_id: str) -> dict[str, Any]:
    """Read the task lease via browser_task.lease_info (read-only)."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    try:
        return await asyncio.to_thread(subagents_browser.browser_task_lease_info, agent, safe_task)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


async def browser_takeover(db: Session, agent_id: int, task_id: str) -> dict[str, Any]:
    """Ask Muse to hand the task to the human viewer (browser_task.takeover)."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    try:
        return await asyncio.to_thread(subagents_browser.browser_task_takeover, agent, safe_task)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


async def browser_release(db: Session, agent_id: int, task_id: str) -> dict[str, Any]:
    """Release the takeover lease via browser_task.release."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    try:
        return await asyncio.to_thread(subagents_browser.browser_task_release, agent, safe_task)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


def _validate_clipboard(action: str, text: str | None) -> str:
    """Validate clipboard action and text before touching the gateway."""
    if action not in subagents_browser.CLIPBOARD_METHODS:
        raise AppError("clipboard action 只能是 copy 或 paste", 400)
    payload_text = text or ""
    if action == "paste" and len(payload_text) > CLIPBOARD_TEXT_MAX:
        raise AppError("剪贴板文本超过 16384 字符上限", 400)
    return payload_text


async def browser_clipboard(
    db: Session,
    agent_id: int,
    task_id: str,
    *,
    action: str,
    text: str | None = None,
    expected_takeover_id: str | None = None,
    operation_id: str | None = None,
) -> dict[str, Any]:
    """Copy from or paste into the task clipboard after strict validation."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    payload_text = _validate_clipboard(action, text)
    try:
        return await asyncio.to_thread(
            subagents_browser.browser_task_clipboard,
            agent,
            safe_task,
            action,
            text=payload_text,
            expected_takeover_id=expected_takeover_id,
            operation_id=operation_id,
        )
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


def require_confirm(confirm: bool, action: str) -> None:
    """Reject a sensitive browser task write unless confirm is explicitly true."""
    if not confirm:
        raise AppError(f"{action} {CONFIRM_HINT}", 400)


def _viewer_body(payload: Any) -> dict[str, Any]:
    """Validate the free-form viewer patch body as a JSON object."""
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise AppError("viewer 参数必须是 JSON 对象", 400)
    return payload


async def _task_call(method: Any, db: Session, agent_id: int, task_id: str) -> dict[str, Any]:
    """Load the agent and run one bare browser task wrapper in a worker thread."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    try:
        return await asyncio.to_thread(method, agent, safe_task)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


async def browser_viewer(
    db: Session, agent_id: int, task_id: str, payload: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Patch the viewer state of one browser task (browser_task.viewer)."""
    agent = get_direct_agent(db, agent_id)
    safe_task = subagents_browser.validate_task_id(task_id)
    body = _viewer_body(payload)
    try:
        return await asyncio.to_thread(
            subagents_browser.browser_task_viewer, agent, safe_task, body
        )
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - gateway failures are user-visible
        raise _browser_error(exc) from exc


async def browser_stop(
    db: Session, agent_id: int, task_id: str, confirm: bool = False
) -> dict[str, Any]:
    """Stop a running browser task only after explicit confirmation."""
    require_confirm(confirm, "browser_task.stop")
    return await _task_call(subagents_browser.browser_task_stop, db, agent_id, task_id)


async def browser_end_and_release(
    db: Session, agent_id: int, task_id: str, confirm: bool = False
) -> dict[str, Any]:
    """End a browser task and release its lease after explicit confirmation."""
    require_confirm(confirm, "browser_task.end_and_release")
    return await _task_call(subagents_browser.browser_task_end_and_release, db, agent_id, task_id)


async def browser_clipboard_readiness(
    db: Session, agent_id: int, task_id: str
) -> dict[str, Any]:
    """Read the browser task clipboard readiness flag (browser_task.clipboard.readiness)."""
    return await _task_call(
        subagents_browser.browser_task_clipboard_readiness, db, agent_id, task_id
    )


async def browser_heartbeat(
    db: Session, agent_id: int, task_id: str
) -> dict[str, Any]:
    """Send one browser task heartbeat (browser_task.heartbeat)."""
    return await _task_call(subagents_browser.browser_task_heartbeat, db, agent_id, task_id)


async def browser_present(
    db: Session, agent_id: int, task_id: str
) -> dict[str, Any]:
    """Present one browser task in the viewer (browser_task.present)."""
    return await _task_call(subagents_browser.browser_task_present, db, agent_id, task_id)


async def browser_close(
    db: Session, agent_id: int, task_id: str, confirm: bool = False
) -> dict[str, Any]:
    """Close one browser task only after explicit confirmation."""
    require_confirm(confirm, "browser_task.close")
    return await _task_call(subagents_browser.browser_task_close, db, agent_id, task_id)


async def browser_refresh_environment(
    db: Session, agent_id: int, task_id: str, confirm: bool = False
) -> dict[str, Any]:
    """Refresh the browser environment after explicit confirmation."""
    require_confirm(confirm, "browser_task.refresh_environment")
    return await _task_call(
        subagents_browser.browser_task_refresh_environment, db, agent_id, task_id
    )


def get_agent(db: Session, agent_id: int) -> Agent:
    """Load one logged-in direct Muse agent for a stream route."""
    return get_direct_agent(db, agent_id)


def stream_domain(domain: str) -> str:
    """Return the normalized public stream domain or raise a readable 400."""
    try:
        return noise_streams.resolve_domain(domain, stream_only=True)
    except ValueError as exc:
        raise AppError("不支持的流域：仅支持 activity、tasks、computer", 400) from exc


def stream_events(
    agent: Agent,
    domain: str,
    *,
    max_seconds: float | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Return the SSE-ready event iterator for one Noise stream domain."""
    normalized = stream_domain(domain)
    if max_seconds is None:
        return noise_streams.stream_events(agent, normalized)
    return noise_streams.stream_events(agent, normalized, max_seconds=max_seconds)


__all__ = [
    "get_agent",
    "list_subagents",
    "browser_context",
    "browser_task",
    "browser_lease",
    "browser_takeover",
    "browser_release",
    "browser_clipboard",
    "require_confirm",
    "browser_viewer",
    "browser_stop",
    "browser_end_and_release",
    "browser_clipboard_readiness",
    "browser_heartbeat",
    "browser_present",
    "browser_close",
    "browser_refresh_environment",
    "stream_domain",
    "stream_events",
]
