"""Owner-level personal memory: one profile shared by every agent."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import PersonalMemory
from app.models.base import utcnow


def memory_to_dict(item: PersonalMemory) -> dict:
    """Serialize one personal memory row."""
    return {
        "id": item.id,
        "category": item.category,
        "content": item.content,
        "pinned": item.pinned,
        "source": item.source,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def list_memories(db: Session, limit: int = 100) -> list[dict]:
    """Return pinned memories first; all agents see the same list."""
    rows = db.scalars(
        select(PersonalMemory)
        .order_by(PersonalMemory.pinned.desc(), PersonalMemory.id.asc())
        .limit(min(max(limit, 1), 200))
    ).all()
    return [memory_to_dict(item) for item in rows]


def create_memory(db: Session, payload) -> dict:
    """Add one owner-level memory."""
    item = PersonalMemory(
        category=payload.category,
        content=payload.content,
        pinned=payload.pinned,
        source=payload.source,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return memory_to_dict(item)


def _get_or_404(db: Session, memory_id: int) -> PersonalMemory:
    item = db.get(PersonalMemory, memory_id)
    if item is None:
        raise NotFoundError("个人记忆不存在")
    return item


def update_memory(db: Session, memory_id: int, payload) -> dict:
    """Edit a memory so the owner can correct stale preferences."""
    item = _get_or_404(db, memory_id)
    if payload.category is not None:
        item.category = payload.category
    if payload.content is not None:
        item.content = payload.content
    if payload.pinned is not None:
        item.pinned = payload.pinned
    item.updated_at = utcnow()
    db.commit()
    db.refresh(item)
    return memory_to_dict(item)


def delete_memory(db: Session, memory_id: int) -> None:
    """Forget one memory (delete is permanent)."""
    item = _get_or_404(db, memory_id)
    db.delete(item)
    db.commit()
