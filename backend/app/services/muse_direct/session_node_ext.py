"""Low-level Meta Muse calls for Phase 20f: sessions, nodes, SSH boundary.

Only parameter shaping plus ``Gateway.call_json`` forwarding lives here. Input
validation and confirmation gates belong to session_node_ext_service.
"""

from __future__ import annotations

from typing import Any

from app.services.muse_direct.transport import _session

SESSION_STATE_ACTIONS = ("pin", "unpin", "archive", "unarchive")
NODE_ACTIONS = ("heartbeat", "disconnect", "unpair")
_APPROVAL_SLOT = "approval"


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def start_session(agent, origin: str = "fresh", lifecycle: str = "persistent") -> dict:
    """Open a fresh persistent session via session.start."""
    body = {"method": "/api/session/start", "params": {"origin": origin, "lifecycle": lifecycle}}
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("session.start", body=body, timeout=30)
    return _as_dict(raw)


def change_session_state(agent, session_id: str, action: str) -> dict:
    """Pin/unpin/archive/unarchive one cloud session."""
    body = {"method": f"/api/session/{action}", "session_id": session_id}
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json(f"session.{action}", body=body, timeout=20)
    return {"session_id": session_id, "action": action, "ok": True}


def delete_session(agent, session_id: str) -> dict:
    """Permanently delete one cloud session (service layer confirms first)."""
    body = {"method": "/api/session/delete", "session_id": session_id}
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json("session.delete", body=body, timeout=20)
    return {"session_id": session_id, "deleted": True}


def mark_chat_seen(agent, thread_id: str) -> dict:
    """Mark one Muse chat thread as read."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json("chat.mark_seen", path_params={"thread_id": thread_id}, timeout=20)
    return {"thread_id": thread_id, "ok": True}


def delete_chat_message(agent, message_id: str, session_id: str | None = None) -> dict:
    """Delete one chat message (service layer confirms first)."""
    body: dict[str, Any] = {"message_id": message_id}
    if session_id:
        body["session_id"] = session_id
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json("chat.delete_message", body=body, timeout=20)
    return {"message_id": message_id, "deleted": True}


def history_window(agent, session_id: str, anchor_seq: int, limit: int = 20) -> dict:
    """Read one anchored window of a session transcript."""
    query = {"session_id": session_id, "anchor_seq": anchor_seq, "limit": limit}
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("chat.history_window", query=query, timeout=20)
    return _as_dict(raw)


def link_preview(agent, url: str) -> dict:
    """Fetch Meta's link preview card for one http(s) URL."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("link_preview", body={"url": url}, timeout=20)
    return _as_dict(raw)


def list_nodes(agent) -> dict:
    """List paired device nodes for one Muse account."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("node.list", body={}, timeout=20)
    return _as_dict(raw)


def rename_node(agent, node_id: str, name: str) -> dict:
    """Rename one paired device node."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json("node.rename", body={"node_id": node_id, "name": name}, timeout=20)
    return {"node_id": node_id, "name": name, "ok": True}


def node_action(agent, node_id: str, action: str) -> dict:
    """Send heartbeat/disconnect/unpair for one device node."""
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json(f"node.{action}", body={"node_id": node_id}, timeout=20)
    return {"node_id": node_id, "action": action, "ok": True}


def set_ssh_operator(agent, enabled: bool) -> dict:
    """Enable or disable the account-level SSH operator boundary."""
    method = "ssh.operator.enable" if enabled else "ssh.operator.disable"
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        gateway.call_json(method, body={}, timeout=20)
    return {"enabled": enabled, "method": method, "ok": True}


def nodes_invoke_ack(agent, node_id: str, invocation_id: str) -> dict:
    """Ack one device-node invocation.

    [未真机验证] body 仅使用 node.list 响应已确认的 node_id 与文档中的
    invocation_id，上游是否要求额外字段待实测确认。
    """
    body = {"node_id": node_id, "invocation_id": invocation_id}
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("nodes.invoke_ack", body=body, timeout=20)
    return _as_dict(raw)


def nodes_invoke_result(
    agent,
    node_id: str,
    invocation_id: str,
    result: dict | None = None,
    error: str | None = None,
) -> dict:
    """Report one device-node invocation result.

    [未真机验证] body 仅使用 node_id / invocation_id 两个已确认键；可选
    result / error 字段名未经真机验证。
    """
    body: dict[str, Any] = {"node_id": node_id, "invocation_id": invocation_id}
    if result is not None:
        body["result"] = result
    if error is not None:
        body["error"] = error
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("nodes.invoke_result", body=body, timeout=20)
    return _as_dict(raw)


def nodes_sync(agent, node_id: str) -> dict:
    """Request a device-node sync.

    [未真机验证] body 仅使用 node.list 响应已确认的 node_id。
    """
    with _session(agent, slot=_APPROVAL_SLOT) as gateway:
        raw = gateway.call_json("nodes.sync", body={"node_id": node_id}, timeout=20)
    return _as_dict(raw)
