"""Business logic for VM media, fleet gallery and browser previews."""

from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError
from app.models import Agent, User
from app.services import ticket_service
from app.services.agent_snapshot import snapshot_agent
from app.services.muse_direct import vm_media_ops
from app.services.workspace_service import get_direct_agent

_TICKET_TTL_SECONDS = 300.0
_MAX_ERROR_CHARS = 200


def _direct_agents(db: Session) -> list[Agent]:
    """Return all Muse-direct agents that have a stored cookie."""
    query = (
        select(Agent)
        .where(Agent.transport == "muse_direct", Agent.muse_cookie_enc.is_not(None), Agent.muse_cookie_enc != "")
        .order_by(Agent.id.asc())
    )
    return list(db.scalars(query).all())


def _error_text(exc: Exception) -> str:
    return (str(exc) or exc.__class__.__name__)[:_MAX_ERROR_CHARS]


def _download_ticket(user: User) -> str:
    return ticket_service.issue_ticket(user.id, user.role, "download", ttl_seconds=_TICKET_TTL_SECONDS)


def _gallery_item(agent: Agent, entry: dict, ticket: str) -> dict:
    encoded = quote(str(entry.get("path") or ""), safe="")
    base = f"/api/agents/{agent.id}/vm-files"
    return {
        **entry,
        "agent_id": agent.id,
        "handle": agent.handle,
        "thumbnail_url": f"{base}/thumbnail?path={encoded}&ticket={ticket}",
        "download_url": f"{base}/download?path={encoded}&ticket={ticket}",
    }


def _gallery_one(agent: Agent, query: str | None, limit: int, ticket: str) -> list[dict]:
    entries = vm_media_ops.list_vm_library(agent, limit=limit, query=query)
    return [_gallery_item(agent, entry, ticket) for entry in entries]


def get_vm_file_stat(db: Session, agent_id: int, path: str) -> dict:
    """Return normalized fs.stat data, mapping invalid paths to HTTP 400."""
    agent = get_direct_agent(db, agent_id)
    try:
        stat = vm_media_ops.stat_vm_file(agent, path)
    except vm_media_ops.MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc
    if stat is None:
        raise NotFoundError("文件不存在或无法读取")
    return {"agent_id": agent.id, **stat}


def get_vm_thumbnail(db: Session, agent_id: int, path: str) -> tuple[bytes, str]:
    """Fetch a validated VM thumbnail with its sniffed MIME type."""
    agent = get_direct_agent(db, agent_id)
    try:
        return vm_media_ops.get_vm_thumbnail(agent, path)
    except vm_media_ops.MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc


def list_fleet_gallery(db: Session, user: User, query: str | None = None, limit: int = 40) -> dict:
    """Aggregate fs.library/fs.search across every direct Muse concurrently."""
    agents = [snapshot_agent(agent) for agent in _direct_agents(db)]
    if not agents:
        return {"items": [], "failed": [], "count": 0}
    ticket = _download_ticket(user)
    items: list[dict] = []
    failed: list[dict] = []
    with ThreadPoolExecutor(max_workers=min(5, len(agents))) as pool:
        futures = {pool.submit(_gallery_one, agent, query, limit, ticket): agent for agent in agents}
        for future, agent in futures.items():
            try:
                items.extend(future.result())
            except Exception as exc:  # noqa: BLE001 - per-agent isolation
                failed.append({"agent_id": agent.id, "handle": agent.handle, "error": _error_text(exc)})
    items.sort(key=lambda row: str(row.get("modified_at") or ""), reverse=True)
    return {"items": items, "failed": failed, "count": len(items)}


def _preview_row(agent: Agent, task: dict, ticket: str) -> dict:
    task_id = str(task.get("browser_task_id") or "")
    sha = str(task.get("preview_sha256") or "")
    preview_url = ""
    if task_id and sha:
        base = f"/api/agents/{agent.id}/vm-preview/{quote(task_id, safe='')}/{quote(sha, safe='')}"
        preview_url = f"{base}?ticket={ticket}"
    return {
        **task,
        "agent_id": agent.id,
        "handle": agent.handle,
        "preview_url": preview_url,
    }


def _previews_one(agent: Agent, ticket: str) -> list[dict]:
    tasks = vm_media_ops.get_computer_preview_meta(agent)
    return [_preview_row(agent, task, ticket) for task in tasks]


def list_fleet_vm_previews(db: Session, user: User) -> dict:
    """Aggregate active browser-task snapshots across direct Muse agents."""
    agents = [snapshot_agent(agent) for agent in _direct_agents(db)]
    if not agents:
        return {"items": [], "failed": []}
    ticket = _download_ticket(user)
    items: list[dict] = []
    failed: list[dict] = []
    with ThreadPoolExecutor(max_workers=min(5, len(agents))) as pool:
        futures = {pool.submit(_previews_one, agent, ticket): agent for agent in agents}
        for future, agent in futures.items():
            try:
                items.extend(future.result())
            except Exception as exc:  # noqa: BLE001 - per-agent isolation
                failed.append({"agent_id": agent.id, "handle": agent.handle, "error": _error_text(exc)})
    items.sort(key=lambda row: (int(row.get("agent_id") or 0), str(row.get("browser_task_id") or "")))
    return {"items": items, "failed": failed}


def _clipboard_agent(db: Session, agent_id: int) -> Agent:
    return get_direct_agent(db, agent_id)


def paste_clipboard(
    db: Session, agent_id: int, task_id: str, text: str, takeover_id: str | None = None
) -> dict:
    """Validate and forward a browser clipboard paste."""
    agent = _clipboard_agent(db, agent_id)
    try:
        return vm_media_ops.paste_browser_clipboard(agent, task_id, text, takeover_id)
    except vm_media_ops.MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc


def copy_clipboard(db: Session, agent_id: int, task_id: str, takeover_id: str | None = None) -> dict:
    """Validate and forward a browser clipboard copy."""
    agent = _clipboard_agent(db, agent_id)
    try:
        return vm_media_ops.copy_browser_clipboard(agent, task_id, takeover_id)
    except vm_media_ops.MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc


def get_vm_preview_image(db: Session, agent_id: int, task_id: str, sha256: str) -> tuple[bytes, str]:
    """Fetch a validated preview frame and sniff its image MIME type."""
    agent = get_direct_agent(db, agent_id)
    try:
        data = vm_media_ops.fetch_computer_preview_image(agent, task_id, sha256)
    except vm_media_ops.MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc
    return data, vm_media_ops.sniff_image_mime(data)


__all__ = [
    "get_vm_file_stat",
    "get_vm_thumbnail",
    "list_fleet_gallery",
    "list_fleet_vm_previews",
    "paste_clipboard",
    "copy_clipboard",
    "get_vm_preview_image",
]
