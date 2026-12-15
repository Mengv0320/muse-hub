"""Owner-level personal memory endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.routes.deps import require_admin
from app.schemas.common import Data, DeletedOut
from app.schemas.personal_memory import (
    PersonalMemoryCreate, PersonalMemoryListOut, PersonalMemoryOut, PersonalMemoryUpdate,
)
from app.services import personal_memory_service

router = APIRouter(
    prefix="/api/personal-memories", tags=["personal-memory"], dependencies=[Depends(require_admin)]
)


@router.get("", response_model=Data[PersonalMemoryListOut])
def list_personal_memories(db: Session = Depends(get_db)) -> dict:
    """Return all owner-level memories shared by every agent."""
    items = personal_memory_service.list_memories(db)
    rows = [PersonalMemoryOut.model_validate(item) for item in items]
    return {"data": PersonalMemoryListOut(items=rows, total=len(rows))}


@router.post("", response_model=Data[PersonalMemoryOut], status_code=201)
def create_personal_memory(payload: PersonalMemoryCreate, db: Session = Depends(get_db)) -> dict:
    """Add a durable owner preference or fact."""
    data = personal_memory_service.create_memory(db, payload)
    return {"data": PersonalMemoryOut.model_validate(data)}


@router.patch("/{memory_id}", response_model=Data[PersonalMemoryOut])
def update_personal_memory(
    memory_id: int, payload: PersonalMemoryUpdate, db: Session = Depends(get_db)
) -> dict:
    """Correct an owner memory in place."""
    data = personal_memory_service.update_memory(db, memory_id, payload)
    return {"data": PersonalMemoryOut.model_validate(data)}


@router.delete("/{memory_id}", response_model=Data[DeletedOut])
def delete_personal_memory(memory_id: int, db: Session = Depends(get_db)) -> dict:
    """Forget an owner memory."""
    personal_memory_service.delete_memory(db, memory_id)
    return {"data": DeletedOut(id=memory_id)}
