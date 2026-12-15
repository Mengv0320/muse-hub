"""Owner-level personal memory shared by every agent."""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, utcnow


class PersonalMemory(IdMixin, CreatedAtMixin, Base):
    """A durable owner preference, fact or rule visible to all agents."""

    __tablename__ = "personal_memories"
    __table_args__ = (
        CheckConstraint(
            "category IN ('profile', 'preference', 'rule', 'fact')",
            name="ck_personal_memories_category",
        ),
    )

    category: Mapped[str] = mapped_column(String(24), default="fact", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    pinned: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str | None] = mapped_column(String(120), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
