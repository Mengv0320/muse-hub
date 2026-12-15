"""Admin-only routes for the native Sentinel firewall surfaces."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import firewall_native_service as service

logger = logging.getLogger("muse.firewall_native")

router = APIRouter(prefix="/api", tags=["firewall-native"], dependencies=[Depends(require_admin)])


class NetworkRuleItem(BaseModel):
    """One allowlist rule submitted from the firewall pane."""

    model_config = ConfigDict(extra="forbid")

    host: str = Field(max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    note: str | None = Field(default=None, max_length=120)


class NetworkRulesUpdate(BaseModel):
    """Body for replacing the agent egress allowlist."""

    model_config = ConfigDict(extra="forbid")

    rules: list[NetworkRuleItem] = Field(max_length=200)


class ProtocolModeUpdate(BaseModel):
    """Body for switching one direct-connect protocol mode."""

    model_config = ConfigDict(extra="forbid")

    mode: str = Field(min_length=1, max_length=32)


class ApprovalEditRequest(BaseModel):
    """Body for editing and optionally approving one outbound message."""

    model_config = ConfigDict(extra="forbid")

    subject: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, max_length=20000)
    recipients: list[str] | None = Field(default=None, max_length=50)
    approve: bool = True


def _audit(admin: User, action: str, agent_id: int, target: str = "-") -> None:
    """Log one admin-triggered firewall mutation."""
    logger.info("firewall_native action=%s agent=%s target=%s admin=%s", action, agent_id, target, admin.username)


@router.get("/agents/{agent_id}/approvals/{approval_id}/editable", response_model=Data[dict])
async def get_editable(agent_id: int, approval_id: str, db: Session = Depends(get_db)) -> dict:
    """读取待审批外发消息的可编辑草稿。"""
    data = await asyncio.to_thread(service.get_editable, db, agent_id, approval_id)
    return {"data": data}


@router.post("/agents/{agent_id}/approvals/{approval_id}/edit-decide", response_model=Data[dict])
async def edit_and_decide(
    agent_id: int,
    approval_id: str,
    payload: ApprovalEditRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """保存修改后的消息内容并按需放行外发。"""
    edits = {key: value for key, value in payload.model_dump(exclude_none=True).items() if key != "approve"}
    data = await asyncio.to_thread(
        service.edit_and_decide, db, agent_id, approval_id, edits, payload.approve, admin.username
    )
    _audit(admin, "编辑并放行外发审批", agent_id, approval_id)
    return {"data": data}


@router.get("/agents/{agent_id}/firewall/overview", response_model=Data[dict])
async def get_overview(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """聚合权限资产、网络出口规则与直连协议开关。"""
    data = await asyncio.to_thread(service.get_overview, db, agent_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/firewall/network-rules", response_model=Data[dict])
async def update_network_rules(
    agent_id: int,
    payload: NetworkRulesUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """整体替换该 Agent 的网络出口白名单。"""
    rules = [rule.model_dump(exclude_none=True) for rule in payload.rules]
    data = await asyncio.to_thread(service.update_network_rules, db, agent_id, rules)
    _audit(admin, "更新网络出口规则", agent_id, f"{len(rules)} 条")
    return {"data": data}


@router.post("/agents/{agent_id}/firewall/allow-hub", response_model=Data[dict])
async def allow_hub(agent_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    """一键把 Muse Hub 公网地址加入该 Agent 的出口白名单。"""
    data = await asyncio.to_thread(service.allow_hub, db, agent_id)
    rule = data.get("rule") or {}
    _audit(admin, "一键放行 Muse Hub", agent_id, str(rule.get("host") or "-"))
    return {"data": data}


@router.patch("/agents/{agent_id}/firewall/protocols/{protocol_key}", response_model=Data[dict])
async def update_protocol(
    agent_id: int,
    protocol_key: str,
    payload: ProtocolModeUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """切换某个直连协议的拒绝/询问/放行模式。"""
    data = await asyncio.to_thread(service.update_protocol, db, agent_id, protocol_key, payload.mode)
    _audit(admin, "切换直连协议", agent_id, f"{protocol_key}={payload.mode}")
    return {"data": data}


@router.delete("/agents/{agent_id}/firewall/connectors/{connector}", response_model=Data[dict])
async def reset_connector(
    agent_id: int,
    connector: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """把单个连接器的权限策略重置为 Sentinel 默认值。"""
    data = await asyncio.to_thread(service.reset_connector, db, agent_id, connector)
    _audit(admin, "重置连接器策略", agent_id, connector)
    return {"data": data}


__all__ = [
    "ApprovalEditRequest",
    "NetworkRuleItem",
    "NetworkRulesUpdate",
    "ProtocolModeUpdate",
    "router",
]
