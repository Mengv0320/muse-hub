"""Meta Muse control-plane VM wake plus native session, reaction and Noise subscription adapters."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import decrypt_secret
from app.services.muse_direct.constants import MUSE_WEB_ORIGIN
from app.services.muse_direct.cookies import normalize_cookies
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.transport import _default_proxy, _proxy_environment, _session

SESSION_ACTION_METHODS = {
    "pin": "session.pin",
    "unpin": "session.unpin",
    "archive": "session.archive",
    "unarchive": "session.unarchive",
    "delete": "session.delete",
    "rename": "session.rename",
}

SUBSCRIBE_TOPICS = {
    "activity": "activity.subscribe",
    "computer": "computer.subscribe",
    "fs": "fs.subscribe",
    "tasks": "tasks.subscribe",
}

_MAX_ID = 200
_MAX_EMOJI = 16
_MAX_TITLE = 80
_MAX_EVENTS = 100
_MAX_SECONDS = 25.0
_SECRET_DETAIL = re.compile(r"(hatch_sess|access_token|cookie|authorization|bearer)\s*[:=]\s*\S+", re.I)


def _text(value: Any, fallback: str = "") -> str:
    """Normalize a scalar into a trimmed string."""
    return str(value if value is not None else fallback).strip()


def _clean_id(value: str, label: str) -> str:
    """Reject empty, oversized or traversal-like identifiers before a gateway call."""
    text = _text(value)
    if not text or len(text) > _MAX_ID:
        raise AppError(f"{label}非法", 400)
    if any(token in text for token in ("..", "/", "\\", "\x00")):
        raise AppError(f"{label}非法", 400)
    return text


def _ms_to_iso(value: Any) -> str | None:
    """Convert Muse millisecond timestamps into UTC ISO-8601 strings."""
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    try:
        return datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _now_iso() -> str:
    """Return the current UTC instant in ISO-8601 form."""
    return datetime.now(timezone.utc).isoformat()


def _wake_result(vm_id: str, status: str, awake: bool, retryable: bool, detail: str) -> dict:
    """Build the only response shape the wake endpoint may expose."""
    return {
        "vm_id": vm_id,
        "status": status,
        "awake": bool(awake),
        "retryable": bool(retryable),
        "detail": detail,
    }


def _safe_detail(payload: dict) -> str:
    """Extract a short human detail while scrubbing credentials."""
    raw = payload.get("detail") or payload.get("message") or payload.get("error") or ""
    if isinstance(raw, dict):
        raw = raw.get("message") or raw.get("code") or ""
    return _SECRET_DETAIL.sub(r"\1=[redacted]", str(raw))[:240]


def _agent_credentials(agent) -> tuple[str, str]:
    """Decrypt the browser cookie and pick the per-account proxy."""
    if not getattr(agent, "muse_cookie_enc", None):
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    try:
        cookies = normalize_cookies(decrypt_secret(agent.muse_cookie_enc))
    except ValueError as error:
        raise MuseAuthError("Muse Cookie 密文无法解密") from error
    proxy = getattr(agent, "muse_proxy_url", None) or _default_proxy() or settings.muse_default_proxy
    return cookies, proxy


def _control_request(
    method: str,
    path: str,
    cookies: str,
    proxy: str,
    bearer: str = "",
    body: dict | None = None,
) -> tuple[int, dict]:
    """Call one muse.ai control-plane endpoint without leaking its payload."""
    headers = {
        "Accept": "application/json",
        "Origin": MUSE_WEB_ORIGIN,
        "Referer": f"{MUSE_WEB_ORIGIN}/",
        "Cookie": cookies,
    }
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    try:
        with _proxy_environment(proxy):
            response = httpx.request(
                method,
                f"{MUSE_WEB_ORIGIN}{path}",
                headers=headers,
                json=body,
                timeout=20.0,
                follow_redirects=True,
            )
    except Exception as error:  # noqa: BLE001 - transport failures map to one bridge error
        raise MuseDirectError(f"控制面请求失败：{error.__class__.__name__}") from error
    parsed: Any = {}
    if response.content:
        try:
            parsed = response.json()
        except ValueError:
            parsed = {}
    return response.status_code, parsed if isinstance(parsed, dict) else {}


def _wake_response(vm_id: str, status_code: int, payload: dict) -> dict:
    """Translate one /api/hatch/vm/wake reply into the public wake state."""
    if status_code in (401, 403):
        raise MuseAuthError("Muse 登录已失效，请更新 Cookie")
    state = _text(payload.get("status") or payload.get("state")).lower()
    detail = _safe_detail(payload)
    if status_code == 200:
        waking = state in {"waking", "pending", "starting", "provisioning"}
        return _wake_result(vm_id, state or "awake", not waking, waking, detail)
    retryable = status_code in (202, 425, 429, 500, 502, 503, 504)
    fallback = f"Muse 唤醒接口返回 HTTP {status_code}"
    return _wake_result(vm_id, state or "error", False, retryable, detail or fallback)


def _control_token(cookies: str, proxy: str, session_payload: dict) -> str:
    """Resolve the control-plane bearer token, preferring /api/auth/check."""
    status_code, payload = _control_request("POST", "/api/auth/check", cookies, proxy)
    if status_code in (401, 403):
        raise MuseAuthError("Muse 登录已失效，请更新 Cookie")
    token = _text(payload.get("access_token") or payload.get("token"))
    return token or _text(session_payload.get("access_token"))


def wake_agent_vm(agent, retry_count: int = 0) -> dict:
    """Wake a sleeping Muse VM through the control plane and report its state."""
    cookies, proxy = _agent_credentials(agent)
    retries = max(0, min(int(retry_count or 0), 5))
    status_code, session_payload = _control_request("GET", "/api/session", cookies, proxy)
    if status_code in (401, 403):
        raise MuseAuthError("Muse 登录已失效，请更新 Cookie")
    vm_id = _text(session_payload.get("vm_id"))
    if not vm_id:
        return _wake_result("", "unavailable", False, True, "Muse 暂未返回虚拟机标识，可稍后重试")
    wake_status, wake_payload = _control_request(
        "POST",
        "/api/hatch/vm/wake",
        cookies,
        proxy,
        bearer=_control_token(cookies, proxy, session_payload),
        body={"vm_id": _clean_id(vm_id, "vm_id"), "retry_count": retries},
    )
    return _wake_response(vm_id, wake_status, wake_payload)


def _normalize_session(item: dict) -> dict:
    """Normalize one native cloud session row across gateway versions."""
    session_id = _text(item.get("id") or item.get("session_id"))
    created_ms = item.get("created_at_ms")
    updated_ms = item.get("updated_at_ms") or item.get("last_activity_at_ms")
    channel = _text(item.get("channel"))
    return {
        "id": session_id,
        "title": _text(item.get("title") or item.get("name"), "未命名会话"),
        "channel": channel,
        "pinned": bool(item.get("pinned") or item.get("is_pinned")),
        "archived": bool(item.get("archived") or item.get("is_archived")),
        "is_primary": bool(item.get("is_primary")),
        "is_thread": bool(item.get("is_thread") or "thread" in channel.lower() or channel.lower() == "side_chat"),
        "created_at_ms": created_ms if isinstance(created_ms, (int, float)) else None,
        "updated_at_ms": updated_ms if isinstance(updated_ms, (int, float)) else None,
        "created_at": _ms_to_iso(created_ms),
        "updated_at": _ms_to_iso(updated_ms),
    }


def list_cloud_sessions(agent) -> list[dict]:
    """List every native Muse cloud session owned by one account."""
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("sessions.list", timeout=20) or {}
    rows = raw.get("sessions") if isinstance(raw, dict) else None
    if not isinstance(rows, list):
        rows = raw if isinstance(raw, list) else []
    sessions = [_normalize_session(row) for row in rows if isinstance(row, dict)]
    return [row for row in sessions if row["id"]]


def manage_cloud_session(agent, session_id: str, action: str, title: str | None = None) -> dict:
    """Pin, archive, rename or delete one native cloud session."""
    method = SESSION_ACTION_METHODS.get(_text(action))
    if method is None:
        raise AppError("不支持的会话操作，仅允许 pin/unpin/archive/unarchive/delete/rename", 400)
    sid = _clean_id(session_id, "session_id")
    body: dict[str, Any] = {"method": f"/api/session/{action}", "session_id": sid}
    clean_title = ""
    if action == "rename":
        clean_title = _text(title)[:_MAX_TITLE]
        if not clean_title:
            raise AppError("会话标题不能为空", 400)
        body["title"] = clean_title
    with _session(agent, slot="approval") as gateway:
        gateway.call_json(method, body=body, timeout=20)
    return {"session_id": sid, "action": action, "title": clean_title or None, "ok": True}


def poke_cloud_session(agent, session_id: str | None = None) -> dict:
    """Nudge one stuck native conversation through chat.poke."""
    sid = _clean_id(session_id, "session_id") if session_id else ""
    body = {"session_id": sid} if sid else {}
    with _session(agent, slot="approval") as gateway:
        gateway.call_json("chat.poke", body=body, timeout=20)
    return {"session_id": sid or None, "poked": True}


def _extract_reactions(raw: Any) -> list[str] | None:
    """Parse Meta's reaction list into ordered unique emoji strings."""
    if not isinstance(raw, dict) or not isinstance(raw.get("reactions"), list):
        return None
    seen: list[str] = []
    for item in raw["reactions"]:
        symbol = _text(item.get("emoji") if isinstance(item, dict) else item)
        if symbol and symbol not in seen:
            seen.append(symbol)
    return seen


def toggle_native_reaction(agent, message_id: str, emoji: str) -> dict:
    """Toggle one native emoji reaction on a Muse message."""
    mid = _clean_id(message_id, "message_id")
    clean_emoji = _text(emoji)
    if not clean_emoji or len(clean_emoji) > _MAX_EMOJI:
        raise AppError("表情符号长度必须为 1~16 个字符", 400)
    with _session(agent, slot="approval") as gateway:
        raw = gateway.call_json("reactions.toggle", body={"message_id": mid, "emoji": clean_emoji}, timeout=20)
    return {"message_id": mid, "emoji": clean_emoji, "toggled": True, "reactions": _extract_reactions(raw)}


def resolve_topic(topic: str) -> str:
    """Return the gateway subscription method for one whitelisted topic."""
    method = SUBSCRIBE_TOPICS.get(_text(topic).lower())
    if method is None:
        raise AppError("不支持的实时订阅主题，仅允许 activity/computer/fs/tasks", 400)
    return method


def _collect_records(gateway, method: str, limit: int, seconds: float) -> list:
    """Read at most `limit` subscription records within `seconds`."""
    if hasattr(gateway, "subscribe_raw"):
        return gateway.subscribe_raw(
            method,
            max_records=limit,
            idle_timeout=min(3.0, seconds),
            overall_timeout=seconds,
        ) or []
    if hasattr(gateway, "subscribe"):
        deadline = time.monotonic() + seconds
        records: list = []
        for record in gateway.subscribe(method, max_events=limit, max_seconds=seconds):
            records.append(record)
            if len(records) >= limit or time.monotonic() >= deadline:
                break
        return records
    raise MuseDirectError("当前网关版本不支持实时订阅")


def _decode_record(record: Any) -> dict | None:
    """Decode one ndjson subscription record into a dictionary."""
    if isinstance(record, (bytes, bytearray)):
        text = bytes(record).decode("utf-8", "replace").strip()
    else:
        text = _text(record)
    if not text:
        return None
    try:
        parsed = json.loads(text)
    except ValueError:
        return {"text": text[:2000]}
    return parsed if isinstance(parsed, dict) else {"value": parsed}


def _normalize_records(records: list, topic: str, limit: int) -> list[dict]:
    """Shape raw records into forwardable realtime events."""
    events: list[dict] = []
    for record in records or []:
        if len(events) >= limit:
            break
        data = _decode_record(record)
        if data is None:
            continue
        kind = _text(data.get("kind") or data.get("type") or data.get("event"), "event")[:60]
        events.append(
            {"seq": len(events), "topic": topic, "kind": kind, "received_at": _now_iso(), "data": data}
        )
    return events


def poll_subscription_events(
    agent,
    topic: str,
    max_events: int = 20,
    max_seconds: float = 12.0,
) -> list[dict]:
    """Open one bounded Noise subscription and return at most `max_events` events."""
    method = resolve_topic(topic)
    limit = max(1, min(int(max_events or 20), _MAX_EVENTS))
    seconds = max(0.5, min(float(max_seconds or 12.0), _MAX_SECONDS))
    with _session(agent, slot="subscribe") as gateway:
        records = _collect_records(gateway, method, limit, seconds)
    return _normalize_records(records, _text(topic).lower(), limit)


__all__ = [
    "SESSION_ACTION_METHODS",
    "SUBSCRIBE_TOPICS",
    "wake_agent_vm",
    "list_cloud_sessions",
    "manage_cloud_session",
    "poke_cloud_session",
    "toggle_native_reaction",
    "resolve_topic",
    "poll_subscription_events",
]
