"""Business layer for Phase 20f: session governance, device nodes, SSH boundary."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.services.muse_direct import session_node_ext
from app.services.muse_direct.errors import MuseAuthError
from app.services.workspace_service import get_direct_agent

logger = logging.getLogger("muse.20f.session_node")

_MAX_ID = 200
CONFIRM_HINT = "属于敏感写操作，必须显式确认（confirm=true）才能执行"
SSH_BOUNDARY: dict[str, Any] = {
    "svc": "ssh_access",
    "methods": ["ssh.operator.enable", "ssh.operator.disable"],
    "http": ["POST /v1/ssh/operator/enable", "POST /v1/ssh/operator/disable"],
    "request_body": "empty",
    "noise_only": True,
    "note": "账号级 SSH operator 访问边界；仅可显式确认后开启或关闭。",
}


def _exception_chain(exc: BaseException):
    """Yield the exception plus wrapped causes, nearest first, without looping."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(seen) < 8:
        seen.add(id(current))
        yield current
        current = current.__cause__ or current.__context__


def _gateway_error(exc: BaseException) -> BaseException | None:
    for item in _exception_chain(exc):
        if type(item).__name__ == "GatewayError":
            return item
    return None


def _map_error(exc: BaseException) -> AppError:
    """Translate one low-level gateway failure into a coded AppError."""
    gateway = _gateway_error(exc)
    if gateway is not None:
        status = getattr(gateway, "status", -1)
        text = f"{getattr(gateway, 'payload', '')!s} {gateway!s}".lower()
        if status == 403:
            if "voice_calling_not_enabled" in text:
                return AppError("当前账号未开通语音通话能力（voice_calling_not_enabled）", 403)
            return AppError("Muse 拒绝了该操作（403 门控）", 403)
        if status == 404:
            return AppError("上游 Muse 资源不存在（404）", 404)
        if status == 401:
            return AppError("Muse 登录状态失效，请重新登录该 Agent", 401)
    if any(isinstance(item, MuseAuthError) for item in _exception_chain(exc)):
        return AppError("Muse 登录状态失效，请重新登录该 Agent", 401)
    if gateway is None:
        return AppError(str(exc) or "Muse 直连调用失败", 400)
    return AppError(f"Muse 直连调用失败：{text[:300]}", 400)


async def _run(func, *args):
    """Run one blocking Meta call off the event loop, keeping explicit codes."""
    try:
        return await asyncio.to_thread(func, *args)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - Meta protocol failures are user-visible
        raise _map_error(exc) from exc


def _clean(value: str, label: str) -> str:
    text = (value or "").strip()
    if not text or len(text) > _MAX_ID:
        raise AppError(f"{label} 不能为空且不能超过 {_MAX_ID} 字符", 400)
    return text


def require_confirm(confirm: bool, action: str) -> None:
    """Reject a sensitive write unless the caller explicitly confirmed it."""
    if not confirm:
        raise AppError(f"{action} {CONFIRM_HINT}", 400)


async def start_session(
    db: Session, agent_id: int, origin: str = "fresh", lifecycle: str = "persistent"
) -> dict:
    """Start a new cloud session and surface its session id."""
    agent = get_direct_agent(db, agent_id)
    raw = await _run(session_node_ext.start_session, agent, origin, lifecycle)
    session_id = raw.get("session_id") or raw.get("id")
    logger.info("20f session.start agent=%s session=%s", agent_id, session_id)
    return {"agent_id": agent_id, "session_id": session_id, "data": raw}


async def change_session_state(db: Session, agent_id: int, session_id: str, action: str) -> dict:
    """Pin/unpin/archive/unarchive one session after validating the action."""
    if action not in session_node_ext.SESSION_STATE_ACTIONS:
        raise AppError("仅支持 pin/unpin/archive/unarchive", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(session_node_ext.change_session_state, agent, _clean(session_id, "session_id"), action)


async def delete_session(db: Session, agent_id: int, session_id: str, confirm: bool) -> dict:
    """Delete one session; irreversible, therefore confirmation-gated."""
    require_confirm(confirm, "session.delete")
    agent = get_direct_agent(db, agent_id)
    result = await _run(session_node_ext.delete_session, agent, _clean(session_id, "session_id"))
    logger.info("20f session.delete agent=%s session=%s", agent_id, session_id)
    return result


async def mark_seen(db: Session, agent_id: int, thread_id: str) -> dict:
    """Mark one chat thread as read."""
    agent = get_direct_agent(db, agent_id)
    return await _run(session_node_ext.mark_chat_seen, agent, _clean(thread_id, "thread_id"))


async def delete_message(
    db: Session, agent_id: int, message_id: str, session_id: str | None, confirm: bool
) -> dict:
    """Delete one chat message after explicit confirmation."""
    require_confirm(confirm, "chat.delete_message")
    agent = get_direct_agent(db, agent_id)
    sid = _clean(session_id, "session_id") if session_id else None
    return await _run(session_node_ext.delete_chat_message, agent, _clean(message_id, "message_id"), sid)


async def history_window(db: Session, agent_id: int, session_id: str, anchor_seq: int, limit: int) -> dict:
    """Read one anchored transcript window; anchor_seq must be a positive int."""
    if anchor_seq <= 0:
        raise AppError("anchor_seq 必须是正整数（> 0）", 400)
    agent = get_direct_agent(db, agent_id)
    raw = await _run(session_node_ext.history_window, agent, _clean(session_id, "session_id"), anchor_seq, limit)
    return {"agent_id": agent_id, "session_id": session_id, **raw}


async def link_preview(db: Session, agent_id: int, url: str) -> dict:
    """Fetch one link preview after an http(s) scheme check."""
    link = (url or "").strip()
    if not link.startswith(("http://", "https://")) or len(link) > 2048:
        raise AppError("url 必须是 http(s) 链接且不超过 2048 字符", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(session_node_ext.link_preview, agent, link)


async def list_nodes(db: Session, agent_id: int) -> dict:
    """List device nodes for one agent."""
    agent = get_direct_agent(db, agent_id)
    raw = await _run(session_node_ext.list_nodes, agent)
    nodes = raw.get("nodes") if isinstance(raw.get("nodes"), list) else []
    return {"agent_id": agent_id, "nodes": nodes, "count": len(nodes)}


async def rename_node(db: Session, agent_id: int, node_id: str, name: str) -> dict:
    """Rename one node after validating both fields."""
    clean_name = (name or "").strip()
    if not clean_name or len(clean_name) > 80:
        raise AppError("name 不能为空且不超过 80 字符", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(session_node_ext.rename_node, agent, _clean(node_id, "node_id"), clean_name)


async def node_action(db: Session, agent_id: int, node_id: str, action: str, confirm: bool) -> dict:
    """Run node heartbeat/disconnect/unpair with confirmation on unpair."""
    if action not in session_node_ext.NODE_ACTIONS:
        raise AppError("仅支持 heartbeat/disconnect/unpair", 400)
    if action == "unpair":
        require_confirm(confirm, "node.unpair")
    agent = get_direct_agent(db, agent_id)
    return await _run(session_node_ext.node_action, agent, _clean(node_id, "node_id"), action)


async def set_ssh_operator(db: Session, agent_id: int, enabled: bool, confirm: bool) -> dict:
    """Enable/disable the SSH operator boundary; enable must be confirmed."""
    if enabled:
        require_confirm(confirm, "ssh.operator.enable")
    agent = get_direct_agent(db, agent_id)
    result = await _run(session_node_ext.set_ssh_operator, agent, enabled)
    logger.info("20f ssh.operator enabled=%s agent=%s", enabled, agent_id)
    return result


def ssh_boundary() -> dict:
    """Return the statically recorded ssh_access protocol boundary."""
    return dict(SSH_BOUNDARY)


async def nodes_invoke_ack(
    db: Session, agent_id: int, node_id: str, invocation_id: str, confirm: bool
) -> dict:
    """回执设备节点调用确认（nodes.invoke_ack，需 confirm=true）。"""
    require_confirm(confirm, "nodes.invoke_ack")
    agent = get_direct_agent(db, agent_id)
    data = await _run(
        session_node_ext.nodes_invoke_ack,
        agent,
        _clean(node_id, "node_id"),
        _clean(invocation_id, "invocation_id"),
    )
    logger.info("20f nodes.invoke_ack agent=%s node=%s invocation=%s", agent_id, node_id, invocation_id)
    return data


async def nodes_invoke_result(
    db: Session,
    agent_id: int,
    node_id: str,
    invocation_id: str,
    result: dict | None,
    error: str | None,
    confirm: bool,
) -> dict:
    """回执设备节点调用结果（nodes.invoke_result，需 confirm=true）。"""
    require_confirm(confirm, "nodes.invoke_result")
    agent = get_direct_agent(db, agent_id)
    data = await _run(
        session_node_ext.nodes_invoke_result,
        agent,
        _clean(node_id, "node_id"),
        _clean(invocation_id, "invocation_id"),
        result,
        error,
    )
    logger.info("20f nodes.invoke_result agent=%s node=%s invocation=%s", agent_id, node_id, invocation_id)
    return data


async def nodes_sync(db: Session, agent_id: int, node_id: str, confirm: bool) -> dict:
    """请求设备节点同步（nodes.sync，需 confirm=true）。"""
    require_confirm(confirm, "nodes.sync")
    agent = get_direct_agent(db, agent_id)
    data = await _run(session_node_ext.nodes_sync, agent, _clean(node_id, "node_id"))
    logger.info("20f nodes.sync agent=%s node=%s", agent_id, node_id)
    return data
