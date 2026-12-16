"""Admin routes for VM thumbnails, fleet gallery, clipboard and preview wall."""

import asyncio

from fastapi import APIRouter, Depends, Query, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.routes.deps import bearer_scheme, require_admin
from app.routes.media import _media_user
from app.services import vm_media_ops_service

router = APIRouter(tags=["vm-media-ops"])

_IMAGE_HEADERS = {
    "Cache-Control": "private, max-age=300",
    "X-Content-Type-Options": "nosniff",
}


class ClipboardPasteIn(BaseModel):
    task_id: str
    text: str
    takeover_id: str | None = None


class ClipboardCopyIn(BaseModel):
    task_id: str
    takeover_id: str | None = None


def _image_response(data: bytes, media_type: str) -> Response:
    return Response(content=data, media_type=media_type, headers=_IMAGE_HEADERS)


@router.get("/api/agents/{agent_id}/vm-files/thumbnail")
async def vm_file_thumbnail(
    agent_id: int,
    path: str = Query(..., min_length=1, max_length=1024),
    ticket: str | None = None,
    token: str | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Response:
    """Stream one authenticated VM thumbnail for direct img tags."""
    _media_user(token, credentials, db, ticket=ticket)
    data, media_type = await asyncio.to_thread(
        vm_media_ops_service.get_vm_thumbnail, db, agent_id, path
    )
    return _image_response(data, media_type)


@router.get("/api/fleet/gallery")
async def fleet_gallery(
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Aggregate the artifact library of every direct Muse."""
    data = await asyncio.to_thread(
        vm_media_ops_service.list_fleet_gallery, db, _admin, q, limit
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/vm-screen/clipboard/paste")
async def vm_clipboard_paste(
    agent_id: int,
    payload: ClipboardPasteIn,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Paste text into the live browser task clipboard."""
    data = await asyncio.to_thread(
        vm_media_ops_service.paste_clipboard,
        db,
        agent_id,
        payload.task_id,
        payload.text,
        payload.takeover_id,
    )
    return {"data": data}


@router.post("/api/agents/{agent_id}/vm-screen/clipboard/copy")
async def vm_clipboard_copy(
    agent_id: int,
    payload: ClipboardCopyIn,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Read the live browser task clipboard."""
    data = await asyncio.to_thread(
        vm_media_ops_service.copy_clipboard,
        db,
        agent_id,
        payload.task_id,
        payload.takeover_id,
    )
    return {"data": data}


@router.get("/api/fleet/vm-previews")
async def fleet_vm_previews(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    """Aggregate active browser-task metadata for the multi-agent preview wall."""
    data = await asyncio.to_thread(vm_media_ops_service.list_fleet_vm_previews, db, _admin)
    return {"data": data}


@router.get("/api/agents/{agent_id}/vm-preview/{task_id}/{sha256}")
async def vm_preview_image(
    agent_id: int,
    task_id: str,
    sha256: str,
    ticket: str | None = None,
    token: str | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Response:
    """Stream one authenticated computer preview frame."""
    _media_user(token, credentials, db, ticket=ticket)
    data, media_type = await asyncio.to_thread(
        vm_media_ops_service.get_vm_preview_image, db, agent_id, task_id, sha256
    )
    return _image_response(data, media_type)
