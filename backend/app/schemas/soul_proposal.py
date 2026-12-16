"""DTOs for SOUL.md / AGENTS.md evolution proposals."""

from typing import Literal

from pydantic import BaseModel, Field

SoulTargetFile = Literal["SOUL.md", "AGENTS.md"]
SoulProposalStatus = Literal["pending", "approved", "rejected"]


class SoulProposalCreate(BaseModel):
    """Payload submitted by an agent proposing a persona-file change."""

    target_file: SoulTargetFile = "SOUL.md"
    title: str = Field(min_length=1, max_length=160)
    reason: str = Field(default="", max_length=2000)
    proposed_content: str = Field(min_length=1, max_length=50000)
    channel_id: int | None = Field(default=None, gt=0)


class SoulProposalReview(BaseModel):
    """Admin decision on one pending proposal."""

    action: Literal["approve", "reject"]
    note: str = Field(default="", max_length=1000)


class SoulProposalOut(BaseModel):
    """Full proposal representation enriched with its agent identity."""

    id: int
    agent_id: int
    channel_id: int | None = None
    target_file: SoulTargetFile
    title: str
    reason: str
    proposed_content: str
    diff_preview: str
    status: SoulProposalStatus
    reviewed_by: str | None = None
    review_note: str
    created_at: str
    reviewed_at: str | None = None
    agent_handle: str
    agent_name: str
