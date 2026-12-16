"""Direct Muse wrappers for subagent state and remote browser task operations.

Read-only probes live behind ``subagents_browser_service``; the write paths
(takeover / release / clipboard) only run on an explicit admin action.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from app.core.exceptions import AppError
from app.services.muse_direct.transport import _session

SUBAGENTS_LIST = "subagents.list"
SUBAGENTS_STATUS = "subagents.status"
BROWSER_DEBUG_ACCESS = "browser.debug_access.get"
COMPUTER_CONTEXT = "computer.context"
BROWSER_TASK_GET = "browser_task.get"
BROWSER_TASK_LEASE_INFO = "browser_task.lease_info"
BROWSER_TASK_TAKEOVER = "browser_task.takeover"
BROWSER_TASK_RELEASE = "browser_task.release"
BROWSER_TASK_STOP = "browser_task.stop"
BROWSER_TASK_END_AND_RELEASE = "browser_task.end_and_release"
BROWSER_TASK_VIEWER = "browser_task.viewer"
BROWSER_TASK_HEARTBEAT = "browser_task.heartbeat"
BROWSER_TASK_PRESENT = "browser_task.present"
BROWSER_TASK_CLOSE = "browser_task.close"
BROWSER_TASK_REFRESH_ENVIRONMENT = "browser_task.refresh_environment"
BROWSER_TASK_CLIPBOARD_READINESS = "browser_task.clipboard.readiness"
CLIPBOARD_METHODS = {
    "copy": "browser_task.clipboard.copy",
    "paste": "browser_task.clipboard.paste",
}

MAX_CLIPBOARD_TEXT = 16384
_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_SUBAGENT_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


def validate_task_id(task_id: str) -> str:
    """Return a safe task id or raise a clear 400 instead of touching the gateway."""
    value = (task_id or "").strip()
    if not _TASK_ID_RE.fullmatch(value):
        raise AppError("browser task_id 非法：只允许 1-128 位字母、数字、_ . : -", 400)
    return value


def validate_subagent_id(subagent_id: str) -> str:
    """Return a safe subagent id or raise a clear 400."""
    value = (subagent_id or "").strip()
    if not _SUBAGENT_ID_RE.fullmatch(value):
        raise AppError("子代理 id 非法", 400)
    return value


def _call(
    agent: Any,
    method: str,
    *,
    path_params: dict[str, str] | None = None,
    query: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Run one Noise RPC inside a pooled direct-Muse session."""
    with _session(agent, slot="subagents-browser") as gateway:
        return gateway.call_json(
            method,
            path_params=path_params,
            query=query,
            body=body,
            timeout=timeout,
        )


def list_subagents(agent: Any, limit: int = 20) -> dict[str, Any]:
    """Fetch recent and active subagents, capped to the documented page size."""
    safe_limit = max(1, min(int(limit), 100))
    return _call(agent, SUBAGENTS_LIST, query={"limit": safe_limit}, timeout=20.0)


def get_subagent(agent: Any, subagent_id: str) -> dict[str, Any]:
    """Fetch one subagent row by its agent UUID."""
    return _call(
        agent,
        SUBAGENTS_STATUS,
        query={"agent_id": validate_subagent_id(subagent_id)},
        timeout=20.0,
    )


def browser_debug_access(agent: Any) -> dict[str, Any]:
    """Return the account-level remote browser debug gate."""
    return _call(agent, BROWSER_DEBUG_ACCESS, timeout=15.0)


def computer_context(agent: Any) -> dict[str, Any]:
    """Return the current computer.context snapshot with browser tasks."""
    return _call(agent, COMPUTER_CONTEXT, timeout=30.0)


def browser_task_get(agent: Any, task_id: str) -> dict[str, Any]:
    """Read one browser task snapshot."""
    return _call(
        agent,
        BROWSER_TASK_GET,
        path_params={"task_id": validate_task_id(task_id)},
        timeout=20.0,
    )


def browser_task_lease_info(agent: Any, task_id: str) -> dict[str, Any]:
    """Read the current lease of one browser task (read-only)."""
    return _call(
        agent,
        BROWSER_TASK_LEASE_INFO,
        path_params={"task_id": validate_task_id(task_id)},
        timeout=20.0,
    )


def browser_task_takeover(agent: Any, task_id: str) -> dict[str, Any]:
    """Ask Muse to hand the browser task to the human viewer."""
    return _call(
        agent,
        BROWSER_TASK_TAKEOVER,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=15.0,
    )


def browser_task_release(agent: Any, task_id: str) -> dict[str, Any]:
    """Release a held browser task lease."""
    return _call(
        agent,
        BROWSER_TASK_RELEASE,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=10.0,
    )


def browser_task_stop(agent: Any, task_id: str) -> dict[str, Any]:
    """Stop one browser task without releasing its lease."""
    return _call(
        agent,
        BROWSER_TASK_STOP,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=15.0,
    )


def browser_task_end_and_release(agent: Any, task_id: str) -> dict[str, Any]:
    """End one browser task and release its lease (long-running Muse call)."""
    return _call(
        agent,
        BROWSER_TASK_END_AND_RELEASE,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=120.0,
    )


def browser_task_viewer(
    agent: Any, task_id: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Patch a browser task viewer payload (passed through to Muse)."""
    return _call(
        agent,
        BROWSER_TASK_VIEWER,
        path_params={"task_id": validate_task_id(task_id)},
        body=body or {},
        timeout=15.0,
    )


def browser_task_clipboard_readiness(agent: Any, task_id: str) -> dict[str, Any]:
    """Ask whether the browser task clipboard can be read or written."""
    return _call(
        agent,
        BROWSER_TASK_CLIPBOARD_READINESS,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=15.0,
    )


def browser_task_heartbeat(agent: Any, task_id: str) -> dict[str, Any]:
    """Send one agent heartbeat for a browser task."""
    return _call(
        agent,
        BROWSER_TASK_HEARTBEAT,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=10.0,
    )


def browser_task_present(agent: Any, task_id: str) -> dict[str, Any]:
    """Mark one browser task as presented in the live viewer."""
    return _call(
        agent,
        BROWSER_TASK_PRESENT,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=20.0,
    )


def browser_task_close(agent: Any, task_id: str) -> dict[str, Any]:
    """Close one browser task."""
    return _call(
        agent,
        BROWSER_TASK_CLOSE,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=10.0,
    )


def browser_task_refresh_environment(agent: Any, task_id: str) -> dict[str, Any]:
    """Refresh the browser environment for one task (long-running Muse call)."""
    return _call(
        agent,
        BROWSER_TASK_REFRESH_ENVIRONMENT,
        path_params={"task_id": validate_task_id(task_id)},
        body={},
        timeout=150.0,
    )


def browser_task_clipboard(
    agent: Any,
    task_id: str,
    action: str,
    *,
    text: str | None = None,
    operation_id: str | None = None,
    expected_takeover_id: str | None = None,
) -> dict[str, Any]:
    """Copy from or paste into one browser task clipboard."""
    method = CLIPBOARD_METHODS.get(action)
    if method is None:
        raise AppError("clipboard action 只能是 copy 或 paste", 400)
    body: dict[str, Any] = {
        "operation_id": operation_id or str(uuid.uuid4()),
        "expected_takeover_id": expected_takeover_id or "",
    }
    if action == "paste":
        body["text"] = text or ""
    return _call(
        agent,
        method,
        path_params={"task_id": validate_task_id(task_id)},
        body=body,
        timeout=15.0,
    )
