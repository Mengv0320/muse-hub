"""Fleet-wide control aggregation for Muse direct agents."""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.agents import Agent
from app.services import workspace_service
from app.services.agent_snapshot import snapshot_agent
from app.services.error_text import _friendly_error
from app.services.muse_direct import fleet_control
from app.services.muse_direct.errors import MuseDirectError

_ADDRESS_KEYS = ("address", "email", "email_address", "mailbox")
_OVERVIEW_SECTIONS = {
    "model": lambda agent: fleet_control.get_model(agent, slot="fleet-overview-model"),
    "skills": lambda agent: fleet_control.list_skills(agent, slot="fleet-overview-skills"),
    "connectors": lambda agent: fleet_control.list_connectors(agent, slot="fleet-overview-connectors"),
    "egress": lambda agent: fleet_control.get_egress_overview(agent, slot="fleet-overview-egress"),
    "spaces": lambda agent: fleet_control.list_spaces(agent, slot="fleet-overview-spaces"),
}


def _section_result(func, agent) -> dict:
    """Run one overview section, isolating any failure."""
    try:
        return {"data": func(agent), "error": None}
    except AppError as exc:
        if exc.status_code == 404 and "route not found" in exc.detail.lower():
            return {"data": None, "error": exc.detail, "unsupported": True}
        return {"data": None, "error": exc.detail}
    except Exception as exc:  # noqa: BLE001 - isolate one section only
        return {"data": None, "error": _friendly_error(exc)}


def get_control_overview(db: Session, agent_id: int) -> dict:
    """Aggregate model, skills, connectors, egress and spaces concurrently."""
    agent = snapshot_agent(workspace_service.get_direct_agent(db, agent_id))
    workers = min(5, len(_OVERVIEW_SECTIONS))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {name: pool.submit(_section_result, func, agent) for name, func in _OVERVIEW_SECTIONS.items()}
        sections = {name: future.result() for name, future in futures.items()}
    overview = {
        "agent_id": agent.id,
        "handle": agent.handle,
        "display_name": agent.display_name,
        "ok": all(section["error"] is None or bool(section.get("unsupported")) for section in sections.values()),
    }
    overview.update(sections)
    return overview


def _guard(action: str, func, *args):
    """Translate gateway failures into user-facing AppError."""
    try:
        return func(*args)
    except AppError:
        raise
    except MuseDirectError as exc:
        raise AppError(f"{action}失败：{str(exc).strip() or _friendly_error(exc)}", 400) from exc
    except Exception as exc:  # noqa: BLE001 - re-raised with context
        raise AppError(f"{action}失败：{_friendly_error(exc)}", 400) from exc


def set_agent_model(db: Session, agent_id: int, model: str) -> dict:
    """Switch one agent's active model."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("切换模型", fleet_control.set_model, agent, model)


def toggle_skill(db: Session, agent_id: int, skill_id: str, disabled: bool) -> dict:
    """Enable or disable a skill for one agent."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("更新技能状态", fleet_control.set_skill_disabled, agent, skill_id, disabled)


def reconnect_connector(db: Session, agent_id: int, connector_id: str, account_id: str | None = None) -> dict:
    """Reconnect a connector or one of its accounts."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("重连连接器", fleet_control.reconnect_connector, agent, connector_id, account_id)


def update_hitl(db: Session, agent_id: int, payload: dict) -> dict:
    """Update egress HITL switches for one agent."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("更新出口防火墙", fleet_control.update_egress_hitl, agent, payload)


def export_space(db: Session, agent_id: int, slug: str) -> bytes:
    """Export one Space document as HTML."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("导出 Space", fleet_control.export_space_html, agent, slug)


def get_thread(db: Session, agent_id: int, thread_id: str) -> list[dict]:
    """Read all messages of one mailbox thread."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("读取邮件", fleet_control.get_email_thread, agent, thread_id)


def _find_address(payload) -> str | None:
    """Find the first email address inside a mailbox payload."""
    if isinstance(payload, str):
        return payload if "@" in payload else None
    if not isinstance(payload, dict):
        return None
    for key in _ADDRESS_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and "@" in value:
            return value
    for value in payload.values():
        found = _find_address(value)
        if found:
            return found
    return None


def _mailbox_row(agent) -> dict:
    """Collect one agent's Muse Mail state, address and latest threads."""
    row = {"agent_id": agent.id, "handle": agent.handle, "display_name": agent.display_name,
           "address": None, "threads": [], "error": None,
           "mail_state": fleet_control.MAIL_UNAVAILABLE, "mail_hint": None}
    try:
        state = fleet_control.get_email_state(agent)
    except Exception as exc:  # noqa: BLE001 - isolate one agent only
        row["mail_state"] = "unknown"
        row["error"] = _friendly_error(exc)
        return row
    row["mail_state"] = str(state.get("state") or "unknown")
    row["mail_hint"] = state.get("message")
    row["address"] = _find_address(state.get("mailbox") or {})
    row["threads"] = (state.get("threads") or [])[:10]
    return row


def get_fleet_emails(db: Session) -> dict:
    """Aggregate mailboxes of every logged-in Muse direct agent."""
    agents = [snapshot_agent(agent) for agent in db.scalars(
        select(Agent).where(Agent.transport == "muse_direct", Agent.muse_cookie_enc.is_not(None)).order_by(Agent.id)
    ).all()]
    if not agents:
        return {"emails": [], "total": 0, "ready": 0}
    with ThreadPoolExecutor(max_workers=min(8, len(agents))) as pool:
        emails = list(pool.map(_mailbox_row, agents))
    ready = sum(1 for row in emails if row["mail_state"] == fleet_control.MAIL_ENABLED)
    return {"emails": emails, "total": len(emails), "ready": ready}


def provision_mailbox(db: Session, agent_id: int, handle: str | None = None,
                      name: str | None = None) -> dict:
    """Create one agent's Muse Mail mailbox through the gateway."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("开通邮箱", fleet_control.create_email_mailbox, agent, handle, name)


def check_handle(db: Session, agent_id: int, handle: str) -> dict:
    """Report whether a mailbox prefix is still available for one agent."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    return _guard("检查邮箱重名", fleet_control.check_email_handle, agent, handle)


__all__ = [
    "get_control_overview",
    "set_agent_model",
    "toggle_skill",
    "reconnect_connector",
    "update_hitl",
    "export_space",
    "get_thread",
    "get_fleet_emails",
    "provision_mailbox",
    "check_handle",
]
