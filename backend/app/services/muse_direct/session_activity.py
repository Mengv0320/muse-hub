"""Meta Muse gateway adapter for side-chat pruning, activity, sub-agents and goals."""

from typing import Any, Literal

from app.core.exceptions import AppError
from app.services.muse_direct.transport import _session

SessionKind = Literal["archive", "unarchive", "delete", "pin", "unpin"]

_SESSION_KINDS = ("archive", "unarchive", "delete", "pin", "unpin")
_MAX_ID_LENGTH = 200


def _clean_id(value: str, label: str) -> str:
    """Reject empty or traversal-like identifiers before the gateway call."""
    text = str(value or "").strip()
    if not text or len(text) > _MAX_ID_LENGTH:
        raise AppError(f"{label} 非法", 400)
    if any(token in text for token in ("..", "/", "\\", "\x00")):
        raise AppError(f"{label} 非法", 400)
    return text


def _rows(raw: Any, *keys: str) -> list[dict]:
    """Pick the first list payload from a gateway response."""
    if isinstance(raw, list):
        return [row for row in raw if isinstance(row, dict)]
    if isinstance(raw, dict):
        for key in keys:
            value = raw.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []


def _text(value: Any, fallback: str = "") -> str:
    """Normalize any scalar field into a trimmed string."""
    return str(value if value is not None else fallback).strip()


def _optional_call(gateway: Any, method: str, query: dict | None = None) -> Any:
    """Call an optional gateway route, degrading to None when unsupported."""
    try:
        return gateway.call_json(method, query=query, timeout=15)
    except Exception:  # noqa: BLE001 - optional gateway routes must never break a page
        return None


def delete_chat_turn(agent, message_id: str, session_id: str | None = None) -> dict:
    """Delete exactly one chat turn so a derailed reply stops poisoning context."""
    body: dict[str, Any] = {"message_id": _clean_id(message_id, "message_id")}
    if session_id:
        body["session_id"] = _clean_id(session_id, "session_id")
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json("chat.delete_turn", body=body, timeout=15) or {"ok": True}


def session_op(agent, kind: SessionKind, session_id: str) -> dict:
    """Archive, unarchive, delete, pin or unpin one Meta Muse session."""
    if kind not in _SESSION_KINDS:
        raise AppError(f"不支持的会话操作：{kind}", 400)
    body = {"method": f"/api/session/{kind}", "session_id": _clean_id(session_id, "session_id")}
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json(f"session.{kind}", body=body, timeout=15) or {"ok": True}


def rename_session(agent, session_id: str, title: str) -> dict:
    """Rename a side-chat session, capping the official 80-character title limit."""
    sid = _clean_id(session_id, "session_id")
    clean_title = str(title or "").strip()[:80]
    if not clean_title:
        raise AppError("标题不能为空", 400)
    body = {"session_id": sid, "title": clean_title}
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json("session.rename", body=body, timeout=15) or {"ok": True}


def search_native_chat(agent, query: str, limit: int = 20) -> dict:
    """Search official Muse chat history through the native search route."""
    text = str(query or "").strip()
    if not text:
        raise AppError("搜索关键词不能为空", 400)
    bounded = max(1, min(int(limit or 20), 50))
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json("chat.search", query={"q": text[:200], "limit": bounded}, timeout=15) or {}


def list_activity(agent, limit: int = 30) -> list[dict]:
    """Read and normalize the official activity timeline."""
    bounded = max(1, min(int(limit or 30), 100))
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("activity.list", timeout=15)
    items: list[dict] = []
    for row in _rows(raw, "activity", "items", "events"):
        event_id = _text(row.get("id") or row.get("event_id"))
        if not event_id:
            continue
        items.append({
            "id": event_id,
            "title": _text(row.get("title") or row.get("name") or row.get("kind"), "活动"),
            "summary": _text(row.get("summary") or row.get("detail") or row.get("text")),
            "status": _text(row.get("status"), "unknown"),
            "timestamp": row.get("timestamp") or row.get("created_at") or row.get("at"),
            "goal_id": row.get("goal_id") or None,
        })
    return items[:bounded]


def _status_text(raw: Any, sub_id: str) -> str:
    """Extract one sub-agent status from a route-specific response shape."""
    if isinstance(raw, dict):
        row = raw.get("row")
        if isinstance(row, dict):
            return _text(row.get("status"))
        value = raw.get(sub_id)
        if value is None:
            value = raw.get("status")
        if isinstance(value, dict):
            value = value.get("status")
        return _text(value)
    return _text(raw)


def _subagent_rows(raw: Any) -> list[dict]:
    """Merge active and recent rows returned by the official roster route."""
    if not isinstance(raw, dict):
        return _rows(raw, "subagents", "items", "agents")
    rows: list[dict] = []
    for key in ("active", "recent", "subagents", "items", "agents"):
        value = raw.get(key)
        if isinstance(value, list):
            rows.extend(row for row in value if isinstance(row, dict))
    return rows


def list_subagents(agent) -> dict:
    """Read the official sub-agent roster and live status, degrading to empty."""
    with _session(agent, slot="approval") as gateway:
        listed = _optional_call(gateway, "subagents.list")
        items: list[dict] = []
        for row in _subagent_rows(listed):
            sub_id = _text(row.get("agent_id") or row.get("id") or row.get("subagent_id") or row.get("name"))
            if not sub_id:
                continue
            items.append({
                "id": sub_id,
                "name": _text(row.get("name") or row.get("title"), sub_id[:8]),
                "status": _text(row.get("status"), "unknown"),
                "role": _text(row.get("role")),
                "updated_at": (
                    row.get("updated_at") or row.get("timestamp")
                    or row.get("completed_at") or row.get("seen_at") or row.get("created_at")
                ),
            })
        statuses: dict[str, str] = {}
        for item in items:
            raw = _optional_call(gateway, "subagents.status", query={"agent_id": item["id"]})
            status = _status_text(raw, item["id"])
            if status:
                statuses[item["id"]] = status
                item["status"] = status
    return {"items": items, "status": statuses}


def list_goals(agent) -> list[dict]:
    """Read and normalize official Muse goals, including stale leftovers."""
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("goals.list", timeout=15)
    items: list[dict] = []
    for row in _rows(raw, "goals", "items"):
        goal_id = _text(row.get("id") or row.get("goal_id"))
        if not goal_id:
            continue
        items.append({
            "id": goal_id,
            "title": _text(row.get("title") or row.get("name"), "未命名目标"),
            "subtitle": _text(row.get("subtitle") or row.get("summary") or row.get("description")),
            "status": _text(row.get("status"), "unknown"),
            "schedule": _text(row.get("schedule") or row.get("schedule_key") or row.get("cadence")),
            "updated_at": row.get("updated_at") or row.get("updated_at_ms") or row.get("timestamp"),
        })
    return items


def delete_goal(agent, goal_id: str) -> dict:
    """Delete a stale official goal that keeps reminding after its job is gone."""
    gid = _clean_id(goal_id, "goal_id")
    with _session(agent, slot="approval") as gateway:
        return gateway.call_json("goals.delete", path_params={"id": gid}, timeout=15) or {"ok": True}


__all__ = [
    "delete_chat_turn",
    "session_op",
    "rename_session",
    "search_native_chat",
    "list_activity",
    "list_subagents",
    "list_goals",
    "delete_goal",
]
