"""Admin-only endpoints for reasoning depth, egress firewall, credentials and custom connectors."""

import asyncio
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.routes.deps import require_admin
from app.services import fleet_control_ext_service

logger = logging.getLogger("muse.fleet_control_ext")

router = APIRouter(prefix="/api", tags=["fleet-control-ext"], dependencies=[Depends(require_admin)])


class ReasoningUpdate(BaseModel):
    """Reasoning depth for the root and subagent roles."""

    model_config = ConfigDict(extra="forbid")

    root_effort: str | None = Field(default=None, max_length=20)
    subagent_effort: str | None = Field(default=None, max_length=20)


class PermissionDefaultsUpdate(BaseModel):
    """Default connector and network policies."""

    model_config = ConfigDict(extra="forbid")

    connector_default: str | None = Field(default=None, max_length=20)
    network_default: str | None = Field(default=None, max_length=20)


class PermissionRevokeRequest(BaseModel):
    """One long-lived grant to revoke."""

    model_config = ConfigDict(extra="forbid")

    permission_id: str = Field(min_length=1, max_length=240)


class HitlModeUpdate(BaseModel):
    """The real hitl_mode field of the egress firewall."""

    model_config = ConfigDict(extra="forbid")

    hitl_mode: str = Field(min_length=1, max_length=40)


class CustomConnectorCreate(BaseModel):
    """A custom connector registration request."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    endpoint: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=300)


def _audit(admin: User, action: str, agent_id: int, target: str = "-") -> None:
    """Record one admin write for the security audit trail."""
    logger.info(
        "fleet_control_ext action=%s agent=%s target=%s admin=%s",
        action,
        agent_id,
        target,
        getattr(admin, "username", "-"),
    )


@router.get("/agents/{agent_id}/reasoning-config")
async def get_reasoning_config(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """Read one agent's reasoning depth configuration."""
    data = await asyncio.to_thread(fleet_control_ext_service.get_reasoning, db, agent_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/reasoning-config")
async def update_reasoning_config(
    agent_id: int,
    body: ReasoningUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Update one agent's reasoning depth configuration."""
    payload = body.model_dump(exclude_none=True)
    data = await asyncio.to_thread(
        fleet_control_ext_service.update_reasoning,
        db,
        agent_id,
        payload.get("root_effort"),
        payload.get("subagent_effort"),
    )
    _audit(admin, "更新思考深度", agent_id, ",".join(sorted(payload)))
    return {"data": data}


@router.get("/agents/{agent_id}/security-advanced")
async def get_security_advanced(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """Return defaults, active grants and credential metadata with per-section isolation."""
    data = await asyncio.to_thread(fleet_control_ext_service.get_security_advanced, db, agent_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/permission-defaults")
async def update_permission_defaults(
    agent_id: int,
    body: PermissionDefaultsUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Update default connector and network policies."""
    payload = body.model_dump(exclude_none=True)
    data = await asyncio.to_thread(
        fleet_control_ext_service.update_permission_defaults,
        db,
        agent_id,
        payload.get("connector_default"),
        payload.get("network_default"),
    )
    _audit(admin, "更新默认权限策略", agent_id, ",".join(sorted(payload)))
    return {"data": data}


@router.post("/agents/{agent_id}/permissions/revoke")
async def revoke_permission(
    agent_id: int,
    body: PermissionRevokeRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Revoke one long-lived egress grant."""
    data = await asyncio.to_thread(fleet_control_ext_service.revoke_permission, db, agent_id, body.permission_id)
    _audit(admin, "撤销长期授权", agent_id, body.permission_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/egress-hitl-v2")
async def update_hitl_mode(
    agent_id: int,
    body: HitlModeUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Update the real hitl_mode field of the egress firewall."""
    data = await asyncio.to_thread(fleet_control_ext_service.update_hitl_mode, db, agent_id, body.hitl_mode)
    _audit(admin, "更新 HITL 模式", agent_id, body.hitl_mode)
    return {"data": data}


@router.get("/agents/{agent_id}/custom-connectors")
async def list_custom_connectors(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """List custom connectors registered for one agent."""
    data = await asyncio.to_thread(fleet_control_ext_service.list_custom_connectors, db, agent_id)
    return {"data": data}


@router.post("/agents/{agent_id}/custom-connectors")
async def create_custom_connector(
    agent_id: int,
    body: CustomConnectorCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Register a custom connector after SSRF validation."""
    data = await asyncio.to_thread(
        fleet_control_ext_service.register_custom_connector,
        db,
        agent_id,
        body.model_dump(),
    )
    _audit(admin, "注册自定义连接器", agent_id, body.name)
    return {"data": data}


@router.delete("/agents/{agent_id}/custom-connectors/{connector_id}")
async def delete_custom_connector(
    agent_id: int,
    connector_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Delete one custom connector."""
    data = await asyncio.to_thread(
        fleet_control_ext_service.delete_custom_connector, db, agent_id, connector_id
    )
    _audit(admin, "删除自定义连接器", agent_id, connector_id)
    return {"data": data}


@router.delete("/agents/{agent_id}/credentials/{name}")
async def delete_credential(
    agent_id: int,
    name: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Delete one stored credential by name."""
    data = await asyncio.to_thread(fleet_control_ext_service.delete_credential, db, agent_id, name)
    _audit(admin, "删除凭据", agent_id, name)
    return {"data": data}


@router.get("/agents/{agent_id}/connectors/{connector_id}/connect-info")
async def get_connect_info(agent_id: int, connector_id: str, db: Session = Depends(get_db)) -> dict:
    """Read one connector's connect info."""
    data = await asyncio.to_thread(fleet_control_ext_service.get_connect_info, db, agent_id, connector_id)
    return {"data": data}


@router.post("/agents/{agent_id}/connectors/{connector_id}/disconnect")
async def disconnect_connector(
    agent_id: int,
    connector_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Disconnect one connector."""
    data = await asyncio.to_thread(fleet_control_ext_service.disconnect_connector, db, agent_id, connector_id)
    _audit(admin, "断开连接器", agent_id, connector_id)
    return {"data": data}
