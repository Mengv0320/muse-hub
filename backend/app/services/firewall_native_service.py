"""Business layer for the native Sentinel firewall surfaces."""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.services import interaction_service, workspace_service
from app.services.agent_snapshot import snapshot_agent
from app.services.muse_direct import firewall_native as gateway
from app.services.muse_direct.errors import MuseDirectError

logger = logging.getLogger("muse.firewall_native")

DECIDE_REPEAT_TTL_SECONDS = 600.0
_DECIDE_GUARD = threading.Lock()
_DECIDE_IN_FLIGHT: set[tuple[int, str]] = set()
_DECIDE_RECENT: dict[tuple[int, str], float] = {}


def _agent(db: Session, agent_id: int):
    """Load one direct Muse agent and reject missing credentials."""
    return workspace_service.get_direct_agent(db, agent_id)


def _failure(exc: Exception) -> str:
    """Turn any gateway or transport failure into one readable message."""
    detail = str(exc).strip()
    return detail[:300] if detail else exc.__class__.__name__


def _guard(action: str, func, *args):
    """Run one gateway operation and normalize its failure into an AppError."""
    try:
        return func(*args)
    except AppError:
        raise
    except MuseDirectError as exc:
        raise AppError(_failure(exc), 400) from exc
    except Exception as exc:  # noqa: BLE001 - every transport shape becomes one message
        raise AppError(f"{action}失败：{_failure(exc)}", 400) from exc


def _audit(action: str, agent_id: int, detail: str = "") -> None:
    """Write one audit line for every mutating firewall operation."""
    logger.info("firewall action=%s agent=%s %s", action, agent_id, detail)


def _section(reader) -> dict:
    """Run one read section, degrading to an error string instead of raising."""
    try:
        return {"data": reader(), "error": None}
    except Exception as exc:  # noqa: BLE001 - sections must degrade independently
        return {"data": None, "error": _failure(exc)}


def _read_sections(agent) -> dict:
    """Read inventory and network rules concurrently against one agent snapshot."""
    readers = {
        "inventory": lambda: gateway.get_permissions_inventory(agent),
        "network": lambda: gateway.get_network_and_protocol_rules(agent),
    }
    with ThreadPoolExecutor(max_workers=len(readers)) as pool:
        futures = {name: pool.submit(_section, reader) for name, reader in readers.items()}
        return {name: future.result() for name, future in futures.items()}


def get_overview(db: Session, agent_id: int) -> dict:
    """Aggregate the permission inventory and egress rules for one agent."""
    agent = snapshot_agent(_agent(db, agent_id))
    sections = _read_sections(agent)
    network = sections["network"]["data"] or {}
    return {
        "agent_id": agent.id,
        "handle": agent.handle,
        "display_name": agent.display_name,
        "ok": all(section["error"] is None for section in sections.values()) and not network.get("errors"),
        "inventory": sections["inventory"],
        "network_rules": network.get("network_rules", []),
        "protocols": network.get("protocols", []),
        "tproxy_mode": network.get("tproxy_mode", ""),
        "mitm_mode": network.get("mitm_mode", ""),
        "sni_rejection_mode": network.get("sni_rejection_mode", ""),
        "errors": network.get("errors", {}),
    }


def get_editable(db: Session, agent_id: int, approval_id: str) -> dict:
    """Read one editable approval draft for the approval center modal."""
    agent = snapshot_agent(_agent(db, agent_id))
    return _guard("读取可编辑消息", gateway.get_approval_editable_message, agent, approval_id)


def _decide_key(agent_id: int, approval_id: str) -> tuple[int, str]:
    """Build the in-flight key for one approval."""
    return int(agent_id), approval_id.strip()


def _mark_decided(key: tuple[int, str]) -> None:
    """Remember one completed decision so repeats skip the upstream call."""
    with _DECIDE_GUARD:
        now = time.monotonic()
        for stale in [item for item, stamp in _DECIDE_RECENT.items() if now - stamp > DECIDE_REPEAT_TTL_SECONDS]:
            _DECIDE_RECENT.pop(stale, None)
        _DECIDE_RECENT[key] = now


def _already_decided(key: tuple[int, str]) -> bool:
    """Check the recent-decision cache without touching upstream."""
    with _DECIDE_GUARD:
        stamp = _DECIDE_RECENT.get(key)
        if stamp is None:
            return False
        if time.monotonic() - stamp >= DECIDE_REPEAT_TTL_SECONDS:
            _DECIDE_RECENT.pop(key, None)
            return False
        return True


def _skipped(local_id: int | None, detail: str) -> dict:
    """Build the idempotent result returned for a duplicate submission."""
    return {
        "ok": True,
        "approved": False,
        "saved": False,
        "decision_error": None,
        "already_resolved": True,
        "detail": detail,
        "local_interaction_id": local_id,
    }


def _run_decision(
    db: Session, agent_id: int, approval_id: str, edits: dict, approve: bool, resolved_by: str
) -> dict:
    """Call the gateway once and mirror an accepted approval into local state."""
    agent = snapshot_agent(_agent(db, agent_id))
    action = "保存并放行外发审批" if approve else "保存外发审批修改"
    result = _guard(action, gateway.edit_and_approve_message, agent, approval_id, edits, approve)
    synced = None
    if approve and result.get("approved") and not result.get("decision_error"):
        synced = interaction_service.complete_native_approval(db, agent_id, approval_id, resolved_by)
        _mark_decided(_decide_key(agent_id, approval_id))
    _audit(
        "edit_approval",
        agent_id,
        f"approval={approval_id} approve={approve} "
        f"decision_error={bool(result.get('decision_error'))} "
        f"local={synced.id if synced else '-'}",
    )
    return {**result, "local_interaction_id": synced.id if synced else None}


def edit_and_decide(
    db: Session,
    agent_id: int,
    approval_id: str,
    edits: dict,
    approve: bool = True,
    resolved_by: str = "admin",
) -> dict:
    """Save edited content; repeated approve calls never re-trigger the upstream decision."""
    key = _decide_key(agent_id, approval_id)
    existing = interaction_service.find_native_approval(db, agent_id, approval_id)
    local_id = existing.id if existing else None
    if approve and existing is not None and existing.status != "pending":
        return _skipped(local_id, "该审批已处理，未重复提交上游")
    with _DECIDE_GUARD:
        if key in _DECIDE_IN_FLIGHT:
            return _skipped(local_id, "该审批正在处理中，请勿重复提交")
        _DECIDE_IN_FLIGHT.add(key)
    try:
        if approve and _already_decided(key):
            return _skipped(local_id, "该审批已处理，未重复提交上游")
        return _run_decision(db, agent_id, approval_id, edits, approve, resolved_by)
    finally:
        with _DECIDE_GUARD:
            _DECIDE_IN_FLIGHT.discard(key)


def update_network_rules(db: Session, agent_id: int, rules: list[dict]) -> dict:
    """Replace the agent allowlist with validated rules."""
    agent = snapshot_agent(_agent(db, agent_id))
    result = _guard("保存网络出口规则", gateway.update_network_rules, agent, rules)
    _audit("update_network_rules", agent_id, f"count={result.get('count')}")
    return {"agent_id": agent.id, **result}


def allow_hub(db: Session, agent_id: int) -> dict:
    """Allow the Hub public host through the agent firewall."""
    agent = snapshot_agent(_agent(db, agent_id))
    result = _guard("一键放行 Muse Hub", gateway.allow_hub_host_rule, agent, settings.public_base_url)
    rule = result.get("rule") or {}
    _audit("allow_hub", agent_id, f"host={rule.get('host')}")
    return {"agent_id": agent.id, **result}


def update_protocol(db: Session, agent_id: int, protocol_key: str, mode: str) -> dict:
    """Switch one direct-connect protocol mode."""
    agent = snapshot_agent(_agent(db, agent_id))
    result = _guard("切换直连协议", gateway.update_protocol_mode, agent, protocol_key, mode)
    _audit("update_protocol", agent_id, f"protocol={result.get('key')} mode={result.get('mode')}")
    return {"agent_id": agent.id, **result}


def reset_connector(db: Session, agent_id: int, connector: str) -> dict:
    """Reset one connector policy back to the Sentinel default."""
    agent = snapshot_agent(_agent(db, agent_id))
    result = _guard("重置连接器策略", gateway.reset_connector_policy, agent, connector)
    _audit("reset_connector", agent_id, f"connector={result.get('connector')}")
    return {"agent_id": agent.id, **result}


__all__ = [
    "allow_hub",
    "edit_and_decide",
    "get_editable",
    "get_overview",
    "reset_connector",
    "update_network_rules",
    "update_protocol",
]
