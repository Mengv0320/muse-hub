"""Personal memory DTOs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PersonalMemoryCategory = Literal["profile", "preference", "rule", "fact"]


class PersonalMemoryCreate(BaseModel):
    """A new owner-level memory visible to every agent."""

    model_config = ConfigDict(extra="forbid")

    category: PersonalMemoryCategory = "fact"
    content: str = Field(min_length=1, max_length=2000)
    pinned: bool = True
    source: str | None = Field(default=None, max_length=120)


class PersonalMemoryUpdate(BaseModel):
    """Editable fields of an owner-level memory."""

    model_config = ConfigDict(extra="forbid")

    category: PersonalMemoryCategory | None = None
    content: str | None = Field(default=None, min_length=1, max_length=2000)
    pinned: bool | None = None


class PersonalMemoryOut(BaseModel):
    """A serialized owner-level memory."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    content: str
    pinned: bool
    source: str | None = None
    created_at: datetime
    updated_at: datetime


class PersonalMemoryListOut(BaseModel):
    """Personal memory list envelope."""

    items: list[PersonalMemoryOut] = Field(default_factory=list)
    total: int = 0
