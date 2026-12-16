"""Agent proposal submission and admin review endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Agent, User
from app.routes.deps import get_current_agent, require_admin
from app.schemas.common import Data
from app.schemas.soul_proposal import (
    SoulProposalCreate,
    SoulProposalOut,
    SoulProposalReview,
    SoulProposalStatus,
)
from app.services import soul_proposal_service

router = APIRouter(tags=["soul-proposals"])


def _out(item: dict) -> SoulProposalOut:
    """Validate a service dict into the response schema."""
    return SoulProposalOut.model_validate(item)


@router.post(
    "/api/agent-bridge/soul-proposals",
    response_model=Data[SoulProposalOut],
    status_code=201,
)
def create_soul_proposal(
    payload: SoulProposalCreate,
    agent: Agent = Depends(get_current_agent),
    db: Session = Depends(get_db),
) -> dict:
    """Accept a SOUL.md / AGENTS.md evolution proposal from an agent."""
    item = soul_proposal_service.create_proposal(db, agent, payload)
    return {"data": _out(item)}


@router.get("/api/soul-proposals", response_model=Data[list[SoulProposalOut]])
def list_soul_proposals(
    status: SoulProposalStatus | None = Query(default=None),
    agent_id: int | None = Query(default=None, gt=0),
    _user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """List proposals for the approval center, pending first."""
    items = soul_proposal_service.list_proposals(db, status=status, agent_id=agent_id)
    return {"data": [_out(item) for item in items]}


@router.post("/api/soul-proposals/{proposal_id}/review", response_model=Data[SoulProposalOut])
def review_soul_proposal(
    proposal_id: int,
    payload: SoulProposalReview,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Approve or reject one pending proposal with CAS protection."""
    item = soul_proposal_service.review_proposal(db, proposal_id, payload, user.username)
    return {"data": _out(item)}
