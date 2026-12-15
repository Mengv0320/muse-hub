"""Admin playbook endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.realtime.hub import manager
from app.routes.deps import require_admin
from app.schemas.common import Data, DeletedOut
from app.schemas.message import MessageOut
from app.schemas.playbook import PlaybookCreate, PlaybookLaunchIn, PlaybookOut
from app.schemas.task import TaskOut
from app.services import playbook_service, task_service

router = APIRouter(prefix="/api/playbooks", tags=["playbooks"], dependencies=[Depends(require_admin)])


@router.get("", response_model=Data[list[PlaybookOut]])
def list_playbooks(db: Session = Depends(get_db)) -> dict:
    """List built-in and custom playbooks."""
    items = [PlaybookOut.model_validate(item) for item in playbook_service.list_playbooks(db)]
    return {"data": items}


@router.post("", response_model=Data[PlaybookOut], status_code=201)
def create_playbook(
    payload: PlaybookCreate, db: Session = Depends(get_db), user: User = Depends(require_admin),
) -> dict:
    """Create a custom playbook."""
    book = playbook_service.create_playbook(db, payload, user.username)
    return {"data": PlaybookOut.model_validate(book)}


@router.delete("/{playbook_id}", response_model=Data[DeletedOut])
def delete_playbook(playbook_id: int, db: Session = Depends(get_db)) -> dict:
    """Delete a custom playbook; built-ins are protected."""
    playbook_service.delete_playbook(db, playbook_id)
    return {"data": DeletedOut(id=playbook_id)}


@router.post("/{playbook_id}/launch", response_model=Data[list[TaskOut]])
async def launch_playbook(
    playbook_id: int, payload: PlaybookLaunchIn, db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict:
    """Create the playbook task chain and broadcast the new cards."""
    chain = playbook_service.launch_playbook(db, playbook_id, payload, user)
    for task, card, runs in chain:
        await manager.broadcast(task.channel_id, "task.updated", task_service.task_to_dict(task))
        await manager.broadcast(
            task.channel_id, "message.created", MessageOut.model_validate(card).model_dump(mode="json")
        )
        for run in runs:
            await manager.broadcast(task.channel_id, "agent.run", task_service.run_to_dict(run))
    return {"data": [TaskOut.model_validate(task_service.task_to_dict(task)) for task, _c, _r in chain]}
