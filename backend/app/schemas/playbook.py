"""Playbook DTOs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ReviewMode = Literal["auto", "human"]


class PlaybookStepIn(BaseModel):
    """One ordered task template inside a playbook."""

    title: str = Field(min_length=1, max_length=120)
    instruction: str = Field(min_length=1, max_length=4000)
    required_tags: list[str] = Field(default_factory=list, max_length=5)
    review_mode: ReviewMode = "auto"


class PlaybookStepOut(PlaybookStepIn):
    """Serialized playbook step."""


class PlaybookCreate(BaseModel):
    """Custom playbook payload."""

    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=255)
    icon: str = Field(default="book", max_length=32)
    steps: list[PlaybookStepIn] = Field(min_length=1, max_length=10)


class PlaybookOut(BaseModel):
    """Playbook catalogue entry."""

    id: int
    name: str
    description: str
    icon: str
    builtin: bool
    steps: list[PlaybookStepOut]
    created_by: str
    created_at: datetime


class PlaybookLaunchIn(BaseModel):
    """Launch a playbook chain into a channel with one topic."""

    channel_id: int = Field(gt=0)
    topic: str = Field(min_length=1, max_length=200)
