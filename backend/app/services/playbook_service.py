"""Playbook catalogue and one-click task-chain launch."""

import json
import secrets

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models import Message, Task, User
from app.models.base import utcnow
from app.schemas.playbook import PlaybookCreate, PlaybookLaunchIn
from app.schemas.task import TaskCreate
from app.services import channel_service, task_service
from app.services.playbook_catalog import BUILTIN_PLAYBOOKS

def _row_to_dict(row) -> dict:
    """Normalize one playbook row into the response shape."""
    try:
        steps = json.loads(str(row["steps_json"] or "[]"))
    except (TypeError, ValueError):
        steps = []
    return {
        "id": int(row["id"]), "name": str(row["name"]), "description": str(row["description"]),
        "icon": str(row["icon"]), "builtin": bool(row["builtin"]),
        "steps": steps if isinstance(steps, list) else [],
        "created_by": str(row["created_by"]), "created_at": row["created_at"],
    }


def _insert(db: Session, name: str, description: str, icon: str, builtin: bool, steps: list, created_by: str) -> int:
    """Insert one playbook row and return its id."""
    result = db.execute(text(
        "INSERT INTO playbooks (name, description, icon, builtin, steps_json, created_by, created_at) "
        "VALUES (:name, :description, :icon, :builtin, :steps, :created_by, :created_at)"
    ), {
        "name": name, "description": description, "icon": icon, "builtin": int(builtin),
        "steps": json.dumps(steps, ensure_ascii=False), "created_by": created_by, "created_at": utcnow().isoformat(),
    })
    db.commit()
    return int(result.lastrowid or 0)


def ensure_builtin_playbooks(db: Session) -> None:
    """Seed built-in playbooks keyed by name and refresh outdated built-in rows in place."""
    for seed in BUILTIN_PLAYBOOKS:
        steps = json.dumps(seed["steps"], ensure_ascii=False)
        row = db.execute(text("SELECT id, builtin, icon, description, steps_json FROM playbooks WHERE name = :name"),
                         {"name": seed["name"]}).mappings().first()
        if row is None:
            _insert(db, seed["name"], seed["description"], seed["icon"], True, seed["steps"], "system")
            continue
        current = (str(row["icon"]), str(row["description"]), str(row["steps_json"]))
        if row["builtin"] and current != (seed["icon"], seed["description"], steps):
            db.execute(text("UPDATE playbooks SET icon = :icon, description = :description, steps_json = :steps "
                            "WHERE id = :id"),
                       {"icon": seed["icon"], "description": seed["description"], "steps": steps, "id": row["id"]})
            db.commit()


def list_playbooks(db: Session) -> list[dict]:
    """Return built-ins first, then custom playbooks."""
    ensure_builtin_playbooks(db)
    rows = db.execute(text("SELECT * FROM playbooks ORDER BY builtin DESC, id ASC")).mappings().all()
    return [_row_to_dict(row) for row in rows]


def get_playbook(db: Session, playbook_id: int) -> dict:
    """Fetch one playbook or raise a friendly 404."""
    row = db.execute(text("SELECT * FROM playbooks WHERE id = :id"), {"id": playbook_id}).mappings().first()
    if row is None:
        raise NotFoundError("协作剧本不存在")
    return _row_to_dict(row)


def create_playbook(db: Session, payload: PlaybookCreate, actor: str) -> dict:
    """Create a custom playbook with an ordered step list."""
    ensure_builtin_playbooks(db)
    if db.execute(text("SELECT id FROM playbooks WHERE name = :name"), {"name": payload.name}).scalar() is not None:
        raise ConflictError("同名协作剧本已存在")
    steps = [step.model_dump() for step in payload.steps]
    created_id = _insert(db, payload.name, payload.description, payload.icon, False, steps, actor)
    return get_playbook(db, created_id)


def delete_playbook(db: Session, playbook_id: int) -> None:
    """Delete a custom playbook; built-ins are protected."""
    book = get_playbook(db, playbook_id)
    if book["builtin"]:
        raise ConflictError("内置剧本不可删除")
    db.execute(text("DELETE FROM playbooks WHERE id = :id"), {"id": playbook_id})
    db.commit()


def launch_playbook(
    db: Session, playbook_id: int, payload: PlaybookLaunchIn, creator: User
) -> list[tuple[Task, Message, list]]:
    """Create the playbook task chain in order, linking each step to its predecessor."""
    book = get_playbook(db, playbook_id)
    channel_service.get_channel(db, payload.channel_id)
    run_key = secrets.token_hex(6)
    chain: list[tuple[Task, Message, list]] = []
    previous_id: int | None = None
    for index, step in enumerate(book["steps"], start=1):
        task_payload = TaskCreate(
            channel_id=payload.channel_id,
            title=f"{payload.topic[:120]} · 步骤{index} {step.get('title', '')}"[:200],
            instruction=str(step.get("instruction", "")).replace("{topic}", payload.topic)[:20000],
            required_tags=list(step.get("required_tags") or []),
            review_mode=step.get("review_mode", "auto"),
            depends_on_task_id=previous_id,
            idempotency_key=f"pb{book['id']}-{run_key}-{index}",
        )
        task, card, runs, _created = task_service.create_task(db, task_payload, creator)
        previous_id = task.id
        chain.append((task, card, runs))
    return chain
