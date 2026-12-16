"""Admin REST routes for fleet memory search and workspace Git time travel."""

import asyncio

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.exceptions import AppError
from app.models import User
from app.routes.deps import require_admin
from app.services import fleet_memory_service

router = APIRouter(tags=["fleet-memory"])


class RestoreIn(BaseModel):
    file: str = Field(min_length=1, max_length=40)


def _parse_ids(raw: str | None) -> list[int] | None:
    """Parse ?agent_ids=1,2 into ids, rejecting non-numeric fragments."""
    if not raw:
        return None
    ids: list[int] = []
    for chunk in raw.split(","):
        text = chunk.strip()
        if not text:
            continue
        if not text.isdigit():
            raise AppError("agent_ids 必须是逗号分隔的数字", 400)
        ids.append(int(text))
    return ids or None


@router.get("/api/fleet/memory/search")
async def search_fleet_memory(
    q: str = Query(min_length=1, max_length=200),
    agent_ids: str | None = Query(default=None),
    limit: int = Query(default=8, ge=1, le=30),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Search semantic memory across every logged-in direct Muse agent."""
    ids = _parse_ids(agent_ids)
    data = await asyncio.to_thread(fleet_memory_service.search_fleet_memory, db, q, ids, limit)
    return {"data": data}


@router.post("/api/agents/{agent_id}/memory/reindex")
async def reindex_agent_memory(
    agent_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Rebuild one agent's semantic memory index."""
    data = await asyncio.to_thread(
        fleet_memory_service.trigger_memory_maintenance, db, agent_id, "reindex"
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/memory/consolidate")
async def consolidate_agent_memory(
    agent_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Consolidate one agent's memory into compact long-term notes."""
    data = await asyncio.to_thread(
        fleet_memory_service.trigger_memory_maintenance, db, agent_id, "consolidate"
    )
    return {"data": data}


@router.get("/api/agents/{agent_id}/workspace-history")
async def list_workspace_history(
    agent_id: int,
    filename: str = Query(alias="file", min_length=1, max_length=40),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """List Git commits touching one persona workspace file."""
    data = await asyncio.to_thread(
        fleet_memory_service.list_workspace_history, db, agent_id, filename, limit
    )
    return {"data": data}


@router.get("/api/agents/{agent_id}/workspace-history/{commit}")
async def preview_workspace_revision(
    agent_id: int,
    commit: str,
    filename: str = Query(alias="file", min_length=1, max_length=40),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Return the full historical text of one persona revision."""
    data = await asyncio.to_thread(
        fleet_memory_service.preview_workspace_revision, db, agent_id, filename, commit
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/workspace-history/{commit}/restore")
async def restore_workspace_revision(
    agent_id: int,
    commit: str,
    payload: RestoreIn,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Back up the live file and roll it back to the chosen revision."""
    data = await asyncio.to_thread(
        fleet_memory_service.restore_workspace_revision, db, agent_id, payload.file, commit
    )
    return {"data": data}
