"""Admin-only fleet control endpoints for Muse direct agents."""

import asyncio

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.exceptions import AppError
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import fleet_control_service

router = APIRouter(prefix="/api", tags=["fleet-control"], dependencies=[Depends(require_admin)])


class ModelUpdate(BaseModel):
    """Target model for one agent."""

    model: str = Field(min_length=1, max_length=120)


class SkillToggle(BaseModel):
    """Skill switch payload."""

    disabled: bool


class ConnectorReconnect(BaseModel):
    """Optional connector account to reconnect."""

    account_id: str | None = Field(default=None, max_length=200)


class MailboxProvision(BaseModel):
    """Optional custom handle and display name for a new Muse Mail mailbox."""

    model_config = ConfigDict(extra="forbid")

    handle: str | None = Field(default=None, max_length=32)
    name: str | None = Field(default=None, max_length=80)


class EgressHitlUpdate(BaseModel):
    """Whitelisted egress HITL switches."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool | None = None
    mode: str | None = Field(default=None, max_length=40)
    auto_approve: bool | None = None
    require_approval: bool | None = None
    timeout_seconds: int | None = Field(default=None, ge=0, le=604800)


@router.get("/agents/{agent_id}/control-overview", response_model=Data[dict])
async def control_overview(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """Return one aggregated control snapshot, isolating section failures."""
    data = await asyncio.to_thread(fleet_control_service.get_control_overview, db, agent_id)
    return {"data": data}


@router.post("/agents/{agent_id}/model", response_model=Data[dict])
async def update_model(agent_id: int, body: ModelUpdate, db: Session = Depends(get_db)) -> dict:
    """Switch the active model of one agent."""
    data = await asyncio.to_thread(fleet_control_service.set_agent_model, db, agent_id, body.model)
    return {"data": data}


@router.post("/agents/{agent_id}/skills/{skill_id}", response_model=Data[dict])
async def toggle_skill(agent_id: int, skill_id: str, body: SkillToggle, db: Session = Depends(get_db)) -> dict:
    """Enable or disable one skill."""
    data = await asyncio.to_thread(fleet_control_service.toggle_skill, db, agent_id, skill_id, body.disabled)
    return {"data": data}


@router.post("/agents/{agent_id}/connectors/{connector_id}/reconnect", response_model=Data[dict])
async def reconnect_connector(
    agent_id: int,
    connector_id: str,
    body: ConnectorReconnect | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Reconnect a connector, optionally for a single account."""
    account_id = body.account_id if body else None
    data = await asyncio.to_thread(fleet_control_service.reconnect_connector, db, agent_id, connector_id, account_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/egress-hitl", response_model=Data[dict])
async def update_egress_hitl(agent_id: int, body: EgressHitlUpdate, db: Session = Depends(get_db)) -> dict:
    """Update whitelisted HITL fields on the egress firewall."""
    payload = body.model_dump(exclude_none=True)
    if not payload:
        raise AppError("至少需要一个 HITL 字段", 400)
    data = await asyncio.to_thread(fleet_control_service.update_hitl, db, agent_id, payload)
    return {"data": data}


@router.get("/agents/{agent_id}/spaces/{slug}/export")
async def export_space(agent_id: int, slug: str, db: Session = Depends(get_db)) -> Response:
    """Export one Space as sandboxed HTML."""
    html = await asyncio.to_thread(fleet_control_service.export_space, db, agent_id, slug)
    headers = {
        "Content-Security-Policy": "sandbox",
        "Content-Disposition": f'attachment; filename="{slug}.html"',
        "X-Content-Type-Options": "nosniff",
    }
    return Response(content=html, media_type="text/html; charset=utf-8", headers=headers)


@router.get("/fleet/emails")
async def fleet_emails(db: Session = Depends(get_db)) -> dict:
    """Aggregate mailboxes across every logged-in direct agent."""
    data = await asyncio.to_thread(fleet_control_service.get_fleet_emails, db)
    return {"data": data}


@router.get("/agents/{agent_id}/emails/threads/{thread_id}")
async def email_thread(agent_id: int, thread_id: str, db: Session = Depends(get_db)) -> dict:
    """Return all messages of one mailbox thread."""
    data = await asyncio.to_thread(fleet_control_service.get_thread, db, agent_id, thread_id)
    return {"data": data}


@router.get("/fleet/emails/{agent_id}/handle-availability")
async def check_handle_availability(agent_id: int, handle: str, db: Session = Depends(get_db)) -> dict:
    """Check whether a requested mailbox prefix is still free."""
    data = await asyncio.to_thread(fleet_control_service.check_handle, db, agent_id, handle)
    return {"data": data}


@router.post("/fleet/emails/{agent_id}/provision")
async def provision_mailbox(agent_id: int, body: MailboxProvision | None = None,
                            db: Session = Depends(get_db)) -> dict:
    """Create the Muse Mail mailbox of one direct agent."""
    payload = body or MailboxProvision()
    data = await asyncio.to_thread(
        fleet_control_service.provision_mailbox, db, agent_id, payload.handle, payload.name
    )
    return {"data": data}


__all__ = ["router"]
