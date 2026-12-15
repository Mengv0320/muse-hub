"""Admin endpoints for native Muse side-chat hygiene, activity and goals."""

import asyncio
from typing import Literal

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import native_ops_service

router = APIRouter(tags=["native-ops"], dependencies=[Depends(require_admin)])

SessionAction = Literal["archive", "unarchive", "delete"]


class MetaSessionActionIn(BaseModel):
    """Optional body variant of the session lifecycle action."""

    action: SessionAction | None = None


class MetaSessionRenameIn(BaseModel):
    """New title for one side-chat session."""

    title: str = Field(min_length=1, max_length=80)


class DeleteTurnIn(BaseModel):
    """One chat turn to prune, optionally scoped to a session."""

    message_id: str = Field(min_length=1, max_length=200)
    session_id: str | None = Field(default=None, max_length=200)


@router.post("/api/agents/{agent_id}/meta-sessions/{session_id}/archive", response_model=Data[dict])
async def archive_meta_session(
    agent_id: int,
    session_id: str,
    action: SessionAction | None = Query(default=None),
    payload: MetaSessionActionIn | None = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Archive, unarchive or delete one official Meta Muse session."""
    resolved = (payload.action if payload and payload.action else action) or "archive"
    data = await asyncio.to_thread(
        native_ops_service.archive_meta_session, db, agent_id, session_id, resolved
    )
    return {"data": data}


@router.patch("/api/agents/{agent_id}/meta-sessions/{session_id}", response_model=Data[dict])
async def rename_meta_session(
    agent_id: int,
    session_id: str,
    payload: MetaSessionRenameIn,
    db: Session = Depends(get_db),
) -> dict:
    """Rename one official Meta Muse side-chat session."""
    data = await asyncio.to_thread(
        native_ops_service.rename_meta_session, db, agent_id, session_id, payload.title
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/meta-sessions/delete-turn", response_model=Data[dict])
async def delete_chat_turn(
    agent_id: int,
    payload: DeleteTurnIn,
    db: Session = Depends(get_db),
) -> dict:
    """Remove one derailed turn so the side-chat context stays clean."""
    data = await asyncio.to_thread(
        native_ops_service.delete_turn, db, agent_id, payload.message_id, payload.session_id
    )
    return {"data": data}


@router.post("/api/channels/{channel_id}/agents/{agent_id}/reset-side-chat", response_model=Data[dict])
async def reset_side_chat(
    channel_id: int,
    agent_id: int,
    db: Session = Depends(get_db),
) -> dict:
    """Archive the channel side-chat and detach it for a clean next session."""
    data = await asyncio.to_thread(native_ops_service.reset_side_chat, db, channel_id, agent_id)
    return {"data": data}


@router.get("/api/agents/{agent_id}/native-activity", response_model=Data[dict])
async def get_native_activity(
    agent_id: int,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """Return the official activity timeline and sub-agent roster."""
    data = await asyncio.to_thread(native_ops_service.load_activity, db, agent_id, limit)
    return {"data": data}


@router.get("/api/agents/{agent_id}/native-goals", response_model=Data[list[dict]])
async def list_native_goals(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """List official goals, including stale ones left behind by deleted jobs."""
    data = await asyncio.to_thread(native_ops_service.load_goals, db, agent_id)
    return {"data": data}


@router.delete("/api/agents/{agent_id}/native-goals/{goal_id}", response_model=Data[dict])
async def delete_native_goal(
    agent_id: int,
    goal_id: str,
    db: Session = Depends(get_db),
) -> dict:
    """Delete one official goal by id."""
    data = await asyncio.to_thread(native_ops_service.remove_goal, db, agent_id, goal_id)
    return {"data": data}
