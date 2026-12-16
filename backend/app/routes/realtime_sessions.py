"""Admin-only realtime push, VM wake and native cloud session endpoints."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.exceptions import AppError
from app.models import User
from app.routes.deps import require_admin
from app.services import realtime_sessions_service
from app.services.muse_direct.realtime_sessions import resolve_topic

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["realtime-sessions"], dependencies=[Depends(require_admin)])

STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


class WakeRequest(BaseModel):
    """Body for waking a sleeping agent VM."""

    model_config = ConfigDict(extra="forbid")

    retry_count: int = Field(default=0, ge=0, le=5)


class SessionActionRequest(BaseModel):
    """Body for one whitelisted cloud session action."""

    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=20)
    title: str | None = Field(default=None, max_length=120)


class PokeRequest(BaseModel):
    """Body for nudging one native conversation."""

    model_config = ConfigDict(extra="forbid")

    session_id: str | None = Field(default=None, max_length=200)


class ReactionRequest(BaseModel):
    """Body for toggling one native emoji reaction."""

    model_config = ConfigDict(extra="forbid")

    message_id: str = Field(min_length=1, max_length=200)
    emoji: str = Field(min_length=1, max_length=32)


def _audit(admin: User, action: str, agent_id: int, **extra: object) -> None:
    """Write one admin action to the application audit log."""
    detail = " ".join(f"{key}={value}" for key, value in extra.items())
    logger.info("audit action=%s admin=%s agent=%s %s", action, admin.username, agent_id, detail)


@router.post("/agents/{agent_id}/vm/wake")
async def wake_agent_vm(
    agent_id: int,
    payload: WakeRequest | None = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """唤醒休眠虚拟机，返回唤醒状态且绝不回传 cookie/token。"""
    body = payload or WakeRequest()
    data = await realtime_sessions_service.wake_vm(db, agent_id, body.retry_count)
    _audit(admin, "vm.wake", agent_id, vm=data.get("vm_id"), awake=data.get("awake"))
    return {"data": data}


@router.get("/agents/{agent_id}/cloud-sessions")
async def list_cloud_sessions(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """列出该账号的全部原生云端会话。"""
    return {"data": await realtime_sessions_service.list_sessions(db, agent_id)}


@router.post("/agents/{agent_id}/cloud-sessions/poke")
async def poke_cloud_session(
    agent_id: int,
    payload: PokeRequest | None = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """轻戳催促卡住的原生会话。"""
    body = payload or PokeRequest()
    data = await realtime_sessions_service.poke_session(db, agent_id, body.session_id)
    _audit(admin, "cloud_session.poke", agent_id, session=data.get("session_id"))
    return {"data": data}


@router.post("/agents/{agent_id}/cloud-sessions/{session_id}/action")
async def manage_cloud_session(
    agent_id: int,
    session_id: str,
    payload: SessionActionRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """置顶 / 取消置顶 / 归档 / 取消归档 / 重命名 / 删除原生会话。"""
    data = await realtime_sessions_service.run_session_action(
        db, agent_id, session_id, payload.action, payload.title
    )
    _audit(admin, f"cloud_session.{payload.action}", agent_id, session=session_id, title=payload.title)
    return {"data": data}


@router.post("/agents/{agent_id}/native-reactions")
async def toggle_native_reaction(
    agent_id: int,
    payload: ReactionRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """切换原生消息表情反应（emoji ≤ 16 字符）。"""
    data = await realtime_sessions_service.toggle_reaction(db, agent_id, payload.message_id, payload.emoji)
    _audit(admin, "native_reaction.toggle", agent_id, message=payload.message_id)
    return {"data": data}


class _RealtimeResponse(StreamingResponse):
    """Own the slot even if the client disconnects before the first frame."""

    def __init__(self, agent, agent_id: int, topics: list[str]):
        self.agent_id = agent_id
        frames = realtime_sessions_service.stream_frames(agent, agent_id, topics, release_on_exit=False)
        super().__init__(frames, media_type="text/event-stream", headers=STREAM_HEADERS)

    async def __call__(self, scope, receive, send):
        if not realtime_sessions_service.acquire_stream_slot(self.agent_id):
            raise AppError("该智能体实时流并发已达上限（2 条），请稍后重试", 429)
        try:
            await super().__call__(scope, receive, send)
        finally:
            realtime_sessions_service.release_stream_slot(self.agent_id)


@router.get("/agents/{agent_id}/realtime-stream")
async def agent_realtime_stream(
    agent_id: int,
    topic: str = Query(default="activity", max_length=80),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """SSE 实时事件流：单连接可承载多主题（逗号分隔，最多 3 个），25 秒自动收尾。"""
    topics = _parse_topics(topic)
    agent = await asyncio.to_thread(realtime_sessions_service.get_agent, db, agent_id)
    return _RealtimeResponse(agent, agent_id, topics)


def _parse_topics(raw: str) -> list[str]:
    """Split and validate the comma-separated topic list, keeping order and removing repeats."""
    topics: list[str] = []
    for item in raw.split(","):
        name = item.strip()
        if not name or name in topics:
            continue
        resolve_topic(name)
        topics.append(name)
    if not topics:
        raise AppError("实时流主题不能为空", 400)
    if len(topics) > 3:
        raise AppError("单条实时流最多订阅 3 个主题", 400)
    return topics


__all__ = [
    "router",
    "STREAM_HEADERS",
    "WakeRequest",
    "SessionActionRequest",
    "PokeRequest",
    "ReactionRequest",
]
