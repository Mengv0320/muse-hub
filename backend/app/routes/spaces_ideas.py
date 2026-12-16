"""Admin endpoints for the interactive Space sandbox, idea cards and goal follow-ups."""

import asyncio
import logging

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.routes.deps import require_admin
from app.services import spaces_ideas_service

logger = logging.getLogger("muse.spaces_ideas")

router = APIRouter(prefix="/api", tags=["spaces-ideas"], dependencies=[Depends(require_admin)])

SPACE_CSP = (
    "default-src 'none'; "
    "script-src 'unsafe-inline' 'unsafe-eval' 'self'; "
    "style-src 'unsafe-inline' 'self'; "
    "img-src data: blob: 'self'; "
    "connect-src 'none'; "
    "frame-ancestors 'self'"
)

SANDBOX_HEADERS = {
    "Content-Security-Policy": SPACE_CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class SideChatUpdate(BaseModel):
    """Side-chat payload saved against one Space."""

    model_config = ConfigDict(extra="forbid")

    side_chat: dict = Field(default_factory=dict)


class GoalUpdate(BaseModel):
    """Whitelisted native goal fields the Hub may change."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=200)
    status: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=4000)
    paused: bool | None = None


class SuggestionDecision(BaseModel):
    """One decision applied to an official goal suggestion."""

    model_config = ConfigDict(extra="forbid")

    decision: str = Field(min_length=1, max_length=20)


@router.get("/agents/{agent_id}/spaces/{slug}/render")
async def render_space_preview(agent_id: int, slug: str, db: Session = Depends(get_db)) -> Response:
    """Render one Space document behind a strict CSP sandbox envelope."""
    data, media_type = await spaces_ideas_service.render_space(db, agent_id, slug)
    return Response(content=data, media_type=media_type, headers=dict(SANDBOX_HEADERS))


@router.get("/agents/{agent_id}/spaces/{slug}/assets/{asset_path:path}")
async def get_space_asset(
    agent_id: int,
    slug: str,
    asset_path: str,
    db: Session = Depends(get_db),
) -> Response:
    """Proxy one Space sub-resource, rejecting traversal and NUL bytes."""
    data, media_type = await spaces_ideas_service.space_asset(db, agent_id, slug, asset_path)
    return Response(content=data, media_type=media_type, headers=dict(SANDBOX_HEADERS))


@router.get("/agents/{agent_id}/spaces/{slug}/debug")
async def get_space_debug(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Read render diagnostics for the debug pane."""
    return {"data": await spaces_ideas_service.space_debug(db, agent_id, slug)}


@router.get("/agents/{agent_id}/spaces/{slug}/side-chat")
async def get_space_side_chat(agent_id: int, slug: str, db: Session = Depends(get_db)) -> dict:
    """Read the side-chat payload of one Space."""
    return {"data": await spaces_ideas_service.space_side_chat(db, agent_id, slug)}


@router.put("/agents/{agent_id}/spaces/{slug}/side-chat")
async def put_space_side_chat(
    agent_id: int,
    slug: str,
    body: SideChatUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Save the side-chat payload of one Space."""
    payload = body.side_chat or {}
    data = await spaces_ideas_service.save_space_side_chat(db, agent_id, slug, payload)
    logger.info("space side-chat save admin_id=%s agent_id=%s slug=%s", admin.id, agent_id, slug)
    return {"data": data}


@router.get("/fleet/idea-cards")
async def list_fleet_idea_cards(
    agent_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> dict:
    """Aggregate native idea cards across direct agents."""
    data = await asyncio.to_thread(spaces_ideas_service.list_fleet_idea_cards, db, agent_id)
    return {"data": data}


@router.get("/agents/{agent_id}/idea-cards/{card_id}")
async def get_idea_card_detail(agent_id: int, card_id: str, db: Session = Depends(get_db)) -> dict:
    """Read one idea card detail."""
    return {"data": await spaces_ideas_service.idea_card_detail(db, agent_id, card_id)}


@router.post("/agents/{agent_id}/idea-cards/{card_id}/execute")
async def execute_idea_card(
    agent_id: int,
    card_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Execute one idea card through the native Muse action."""
    data = await spaces_ideas_service.execute_idea_card(db, agent_id, card_id)
    logger.info("idea card execute admin_id=%s agent_id=%s card_id=%s", admin.id, agent_id, card_id)
    return {"data": data}


@router.get("/agents/{agent_id}/goals/{goal_id}")
async def get_goal(agent_id: int, goal_id: str, db: Session = Depends(get_db)) -> dict:
    """Read one native goal with its official suggestions."""
    return {"data": await spaces_ideas_service.goal_detail(db, agent_id, goal_id)}


@router.patch("/agents/{agent_id}/goals/{goal_id}")
async def update_goal(
    agent_id: int,
    goal_id: str,
    body: GoalUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Update one native goal through whitelisted fields only."""
    payload = body.model_dump(exclude_unset=True)
    data = await spaces_ideas_service.update_goal(db, agent_id, goal_id, payload)
    logger.info(
        "goal update admin_id=%s agent_id=%s goal_id=%s fields=%s",
        admin.id,
        agent_id,
        goal_id,
        sorted(payload),
    )
    return {"data": data}


@router.post("/agents/{agent_id}/goals/{goal_id}/suggestions/{suggestion_id}/decision")
async def decide_goal_suggestion(
    agent_id: int,
    goal_id: str,
    suggestion_id: str,
    body: SuggestionDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict:
    """Accept, dismiss or reject one official goal suggestion."""
    data = await spaces_ideas_service.decide_goal_suggestion(
        db, agent_id, goal_id, suggestion_id, body.decision
    )
    logger.info(
        "goal suggestion admin_id=%s agent_id=%s goal_id=%s decision=%s",
        admin.id,
        agent_id,
        goal_id,
        body.decision,
    )
    return {"data": data}


@router.get("/agents/{agent_id}/goals/{goal_id}/actions")
async def list_goal_actions(agent_id: int, goal_id: str, db: Session = Depends(get_db)) -> dict:
    """Read the executed action stream of one native goal."""
    return {"data": await spaces_ideas_service.goal_actions(db, agent_id, goal_id)}


__all__ = ["router", "SPACE_CSP", "SANDBOX_HEADERS", "GoalUpdate", "SideChatUpdate", "SuggestionDecision"]
