"""SOUL.md / AGENTS.md evolution proposal lifecycle and approval writes."""

import difflib

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models import Agent
from app.models.base import utcnow
from app.schemas.soul_proposal import SoulProposalCreate, SoulProposalReview
from app.services import muse_direct_client, workspace_service

ALLOWED_TARGET_FILES = frozenset({"SOUL.md", "AGENTS.md"})
DIFF_PREVIEW_LIMIT = 8000
_SELECT_SQL = (
    "SELECT p.*, a.handle AS agent_handle, a.display_name AS agent_name "
    "FROM soul_proposals p LEFT JOIN agents a ON a.id = p.agent_id"
)
_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS soul_proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id INTEGER NOT NULL,
    channel_id INTEGER,
    target_file VARCHAR(32) NOT NULL DEFAULT 'SOUL.md',
    title VARCHAR(160) NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    proposed_content TEXT NOT NULL,
    diff_preview TEXT NOT NULL DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    reviewed_by VARCHAR(64),
    review_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    reviewed_at TEXT
)
"""


def ensure_soul_proposals_table(db: Session) -> None:
    """Create the proposals table idempotently so isolated tests never 500."""
    db.execute(text(_CREATE_TABLE_SQL))
    db.commit()


def _row_to_dict(row) -> dict:
    """Normalise one joined SQLite row into the public DTO shape."""
    item = dict(row._mapping)
    for key in ("reason", "diff_preview", "review_note", "agent_handle", "agent_name"):
        item[key] = item.get(key) or ""
    return item


def _fetch_proposal(db: Session, proposal_id: int) -> dict:
    """Return one proposal with agent fields or raise a 404."""
    row = db.execute(text(f"{_SELECT_SQL} WHERE p.id = :id"), {"id": proposal_id}).first()
    if row is None:
        raise NotFoundError("提案不存在")
    return _row_to_dict(row)


def _read_existing(agent: Agent, target_file: str) -> str:
    """Best-effort read of the current VM file for a usable diff."""
    if agent.transport != "muse_direct" or not agent.muse_cookie_enc:
        return ""
    try:
        return muse_direct_client.read_workspace_file(agent, target_file)
    except Exception:  # noqa: BLE001 - a diff still works when the VM is unreachable
        return ""


def _build_diff(target_file: str, old_content: str, new_content: str) -> str:
    """Build a unified diff capped for safe display in the approval center."""
    diff = difflib.unified_diff(
        (old_content or "").splitlines(),
        (new_content or "").splitlines(),
        fromfile=target_file,
        tofile=f"{target_file} (proposed)",
        lineterm="",
    )
    return "\n".join(diff)[:DIFF_PREVIEW_LIMIT]


def create_proposal(db: Session, agent: Agent, payload: SoulProposalCreate) -> dict:
    """Persist a pending evolution proposal with a generated unified diff."""
    ensure_soul_proposals_table(db)
    old_content = _read_existing(agent, payload.target_file)
    result = db.execute(text(
        "INSERT INTO soul_proposals "
        "(agent_id, channel_id, target_file, title, reason, proposed_content, "
        "diff_preview, status, review_note, created_at) "
        "VALUES (:agent_id, :channel_id, :target_file, :title, :reason, "
        ":proposed_content, :diff_preview, 'pending', '', :created_at)"
    ), {
        "agent_id": agent.id,
        "channel_id": payload.channel_id,
        "target_file": payload.target_file,
        "title": payload.title,
        "reason": payload.reason,
        "proposed_content": payload.proposed_content,
        "diff_preview": _build_diff(payload.target_file, old_content, payload.proposed_content),
        "created_at": utcnow().isoformat(),
    })
    db.commit()
    return _fetch_proposal(db, int(result.lastrowid))


def list_proposals(
    db: Session, *, status: str | None = None, agent_id: int | None = None,
) -> list[dict]:
    """List proposals with pending first, optionally filtered by status/agent."""
    ensure_soul_proposals_table(db)
    filters: list[str] = []
    params: dict[str, object] = {}
    if status:
        filters.append("p.status = :status")
        params["status"] = status
    if agent_id:
        filters.append("p.agent_id = :agent_id")
        params["agent_id"] = agent_id
    where = f" WHERE {' AND '.join(filters)}" if filters else ""
    query = (
        f"{_SELECT_SQL}{where} "
        "ORDER BY CASE WHEN p.status = 'pending' THEN 0 ELSE 1 END, p.id DESC"
    )
    return [_row_to_dict(row) for row in db.execute(text(query), params).all()]


def _cas_review(db: Session, proposal_id: int, next_status: str, note: str, reviewer: str) -> None:
    """Atomically claim a pending proposal; a lost race raises a conflict."""
    result = db.execute(text(
        "UPDATE soul_proposals SET status = :status, reviewed_by = :reviewer, "
        "review_note = :note, reviewed_at = :reviewed_at "
        "WHERE id = :id AND status = 'pending'"
    ), {
        "id": proposal_id,
        "status": next_status,
        "reviewer": reviewer,
        "note": note,
        "reviewed_at": utcnow().isoformat(),
    })
    db.commit()
    if result.rowcount == 0:
        raise ConflictError("该提案已处理，无法重复审批")


def _restore_pending(db: Session, proposal_id: int, reviewer: str) -> None:
    """Compensate a claimed approval when the downstream write failed."""
    db.execute(text(
        "UPDATE soul_proposals SET status = 'pending', reviewed_by = NULL, "
        "review_note = '', reviewed_at = NULL "
        "WHERE id = :id AND status = 'approved' AND reviewed_by = :reviewer"
    ), {"id": proposal_id, "reviewer": reviewer})
    db.commit()


def _backup_current_file(agent: Agent, target_file: str) -> None:
    """Save the current VM file into your_files/backups before overwriting it."""
    try:
        existing = muse_direct_client.read_workspace_file(agent, target_file)
    except Exception:  # noqa: BLE001 - backup is best-effort before the write
        existing = ""
    workspace_service._backup_vm_file(agent, target_file, existing)


def _apply_approval(db: Session, proposal: dict) -> None:
    """Write approved content into the VM or the external agent's prompt."""
    target_file = proposal["target_file"]
    if target_file not in ALLOWED_TARGET_FILES:
        raise AppError(f"不允许写入目标文件：{target_file}")
    agent = db.get(Agent, int(proposal["agent_id"]))
    if agent is None:
        raise NotFoundError("Agent 不存在")
    if agent.transport == "muse_direct" and agent.muse_cookie_enc:
        _backup_current_file(agent, target_file)
        workspace_service.write_workspace(db, agent, {target_file: proposal["proposed_content"]})
        return
    if target_file != "SOUL.md":
        raise AppError("外部 Agent 仅支持把 SOUL.md 同步到 system_prompt")
    agent.system_prompt = proposal["proposed_content"]
    db.commit()


def review_proposal(
    db: Session, proposal_id: int, payload: SoulProposalReview, reviewer: str,
) -> dict:
    """CAS-review a proposal; a failed approval write restores pending."""
    ensure_soul_proposals_table(db)
    _fetch_proposal(db, proposal_id)
    next_status = "approved" if payload.action == "approve" else "rejected"
    _cas_review(db, proposal_id, next_status, payload.note, reviewer)
    if payload.action == "approve":
        proposal = _fetch_proposal(db, proposal_id)
        try:
            _apply_approval(db, proposal)
        except Exception as exc:  # noqa: BLE001 - never leave a fake approved row
            db.rollback()
            _restore_pending(db, proposal_id, reviewer)
            if isinstance(exc, AppError):
                raise
            raise AppError(f"写入人格文件失败：{exc}") from exc
    return _fetch_proposal(db, proposal_id)
