"""Admin endpoints for mailbox settings, paired devices, voice and browser tasks."""

import asyncio
import logging
import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.routes.deps import require_admin
from app.services import native_extras_service
from app.services.muse_direct.native_extras import safe_attachment_filename

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["native-extras"], dependencies=[Depends(require_admin)])

_ASCII_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class VoiceUpdate(BaseModel):
    """Payload for switching the active Muse voice."""

    model_config = ConfigDict(extra="forbid")

    voice_id: str = Field(min_length=1, max_length=120)


class EmailSettingsUpdate(BaseModel):
    """Payload for saving mailbox signature and sync toggles."""

    model_config = ConfigDict(extra="forbid")

    include_signature: bool | None = None
    background_sync: bool | None = None
    signature: str | None = Field(default=None, max_length=2000)


def _audit(admin: User, action: str, agent_id: int, **extra: object) -> None:
    """Write one admin action to the application audit log."""
    detail = " ".join(f"{key}={value}" for key, value in extra.items())
    logger.info(
        "audit action=%s admin=%s agent=%s %s",
        action,
        admin.username,
        agent_id,
        detail,
    )


def _attachment_headers(filename: str) -> dict[str, str]:
    """Force a download and keep the filename header injection safe."""
    safe = safe_attachment_filename(filename)
    ascii_name = _ASCII_NAME.sub("_", safe).strip("._") or "attachment"
    disposition = (
        f'attachment; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(safe, safe='')}"
    )
    return {"Content-Disposition": disposition, "X-Content-Type-Options": "nosniff"}


@router.get("/agents/{agent_id}/email-settings")
async def email_settings(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """Return mailbox settings and authorized owners."""
    data = await asyncio.to_thread(native_extras_service.get_email_settings, db, agent_id)
    return {"data": data}


@router.patch("/agents/{agent_id}/email-settings")
async def update_email_settings(
    agent_id: int,
    payload: EmailSettingsUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Save mailbox signature and background-sync preferences."""
    changes = payload.model_dump(exclude_none=True)
    data = await asyncio.to_thread(
        native_extras_service.update_email_settings, db, agent_id, changes
    )
    _audit(admin, "update_email_settings", agent_id, fields=",".join(sorted(changes)))
    return {"data": data}


@router.delete("/agents/{agent_id}/email-owners/{owner_id}")
async def revoke_email_owner(
    agent_id: int,
    owner_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Revoke one additional mailbox owner."""
    data = await asyncio.to_thread(
        native_extras_service.revoke_email_owner, db, agent_id, owner_id
    )
    _audit(admin, "revoke_email_owner", agent_id, owner_id=owner_id)
    return {"data": data}


@router.delete("/agents/{agent_id}/email-messages/{message_id}")
async def delete_email_message(
    agent_id: int,
    message_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Delete one email message."""
    data = await asyncio.to_thread(
        native_extras_service.delete_email_message, db, agent_id, message_id
    )
    _audit(admin, "delete_email_message", agent_id, message_id=message_id)
    return {"data": data}


@router.get("/agents/{agent_id}/email-messages/{message_id}/attachments/{index}")
async def download_email_attachment(
    agent_id: int,
    message_id: str,
    index: int,
    db: Session = Depends(get_db),
) -> Response:
    """Download one attachment as a forced attachment response."""
    content, filename, media_type = await asyncio.to_thread(
        native_extras_service.download_email_attachment,
        db,
        agent_id,
        message_id,
        index,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers=_attachment_headers(filename),
    )


@router.get("/agents/{agent_id}/device-voice")
async def device_voice(agent_id: int, db: Session = Depends(get_db)) -> dict:
    """Return paired nodes and the current voice profile."""
    data = await asyncio.to_thread(native_extras_service.get_device_voice, db, agent_id)
    return {"data": data}


@router.post("/agents/{agent_id}/voice")
async def update_voice(
    agent_id: int,
    payload: VoiceUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Switch the active Muse voice."""
    data = await asyncio.to_thread(
        native_extras_service.set_voice, db, agent_id, payload.voice_id
    )
    _audit(admin, "set_voice", agent_id, voice_id=payload.voice_id)
    return {"data": data}


@router.post("/agents/{agent_id}/browser/clear-cookies")
async def clear_browser_cookies(
    agent_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Clear every cookie in the account's cloud browser."""
    data = await asyncio.to_thread(native_extras_service.clear_browser_cookies, db, agent_id)
    _audit(admin, "clear_browser_cookies", agent_id)
    return {"data": data}


@router.post("/agents/{agent_id}/browser-tasks/{task_id}/refresh-env")
async def refresh_browser_environment(
    agent_id: int,
    task_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Refresh the environment held by one browser task."""
    data = await asyncio.to_thread(
        native_extras_service.refresh_browser_environment, db, agent_id, task_id
    )
    _audit(admin, "refresh_browser_environment", agent_id, task_id=task_id)
    return {"data": data}
