"""Admin routes for the native artifact wall, gallery forwarding and Space sharing."""

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Message, User
from app.routes.deps import require_admin
from app.schemas.common import Data
from app.services import artifacts_spaces_service, bridge_service

router = APIRouter(tags=["artifacts-spaces"], dependencies=[Depends(require_admin)])


class ArtifactPinIn(BaseModel):
    artifact_ref: str = Field(min_length=1, max_length=512)
    pinned: bool = True


class ArtifactRefIn(BaseModel):
    artifact_ref: str = Field(min_length=1, max_length=512)


class GalleryForwardIn(BaseModel):
    agent_id: int = Field(gt=0)
    channel_id: int = Field(gt=0)
    path: str = Field(min_length=1, max_length=1024)
    caption: str | None = Field(default=None, max_length=200)


class SpaceRenameIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@router.get("/api/fleet/artifacts", response_model=Data[dict])
async def fleet_artifacts(
    agent_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    """Aggregate the native artifact feed of every direct Muse."""
    data = await asyncio.to_thread(artifacts_spaces_service.list_fleet_artifacts, db, agent_id, limit)
    return {"data": data}


@router.post("/api/agents/{agent_id}/artifacts/pin", response_model=Data[dict])
async def artifact_pin(agent_id: int, payload: ArtifactPinIn, db: Session = Depends(get_db)) -> dict:
    """Pin or unpin one native artifact."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.pin_artifact, db, agent_id, payload.artifact_ref, payload.pinned
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/artifacts/share", response_model=Data[dict])
async def artifact_share(agent_id: int, payload: ArtifactRefIn, db: Session = Depends(get_db)) -> dict:
    """Create a share link for one native artifact."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.share_artifact, db, agent_id, payload.artifact_ref
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/artifacts/remove", response_model=Data[dict])
async def artifact_remove(agent_id: int, payload: ArtifactRefIn, db: Session = Depends(get_db)) -> dict:
    """Remove one native artifact."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.remove_artifact, db, agent_id, payload.artifact_ref
    )
    return {"data": data}


@router.post("/api/fleet/gallery/forward", response_model=Data[dict])
async def gallery_forward(
    payload: GalleryForwardIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Forward one VM gallery item into a Hub channel as an attachment."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.forward_gallery_item,
        db,
        admin,
        payload.agent_id,
        payload.channel_id,
        payload.path,
        payload.caption,
    )
    message = db.get(Message, data["message_id"])
    if message is not None:
        await bridge_service.broadcast_message_result(
            db,
            message,
            {
                "triggered_agent_ids": data["triggered_agent_ids"],
                "system_message_id": data.get("system_message_id"),
            },
        )
    return {"data": data}


@router.post("/api/agents/{agent_id}/spaces/{slug}/rename", response_model=Data[dict])
async def space_rename(agent_id: int, slug: str, payload: SpaceRenameIn, db: Session = Depends(get_db)) -> dict:
    """Rename one Space; the slug stays in the JSON body for Meta."""
    data = await asyncio.to_thread(artifacts_spaces_service.rename_space, db, agent_id, slug, payload.name)
    return {"data": data}


@router.delete("/api/agents/{agent_id}/spaces/{slug}", response_model=Data[dict])
async def space_delete(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Delete one Space."""
    data = await asyncio.to_thread(artifacts_spaces_service.delete_space, db, agent_id, slug)
    return {"data": data}


@router.get("/api/agents/{agent_id}/spaces/{slug}/share-settings", response_model=Data[dict])
async def space_share_settings(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Read the sharing settings of one Space."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.get_space_share_settings, db, agent_id, slug
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/spaces/{slug}/share", response_model=Data[dict])
async def space_share(
    agent_id: int,
    slug: str,
    payload: dict[str, Any] | None = Body(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Publish one Space with the supplied sharing payload."""
    data = await asyncio.to_thread(
        artifacts_spaces_service.share_space, db, agent_id, slug, payload or {}
    )
    return {"data": data}
