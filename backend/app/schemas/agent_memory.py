"""DTOs for agent-owned channel memory and read cursors."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentMemoryCreate(BaseModel):
    """A low-trust context item written by an agent after reading messages."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["decision", "fact", "open_question"] = "decision"
    content: str = Field(min_length=1, max_length=2000)
    source_message_ids: list[int] = Field(default_factory=list, max_length=20)
    thread_id: int | None = Field(default=None, gt=0)


class AgentChannelRead(BaseModel):
    """Advance one agent's channel read cursor to a visible message id."""

    model_config = ConfigDict(extra="forbid")

    message_id: int = Field(gt=0)
