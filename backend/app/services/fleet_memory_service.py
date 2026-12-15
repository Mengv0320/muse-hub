"""Fleet-wide memory search and workspace Git time-machine services."""

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models import Agent
from app.services import muse_direct_client, workspace_service
from app.services.agent_snapshot import snapshot_agent
from app.services.muse_direct import memory_git
from app.services.muse_direct.errors import MuseDirectError

logger = logging.getLogger(__name__)
_ACTIONS = ("reindex", "consolidate")


def _direct_agents(db: Session, agent_ids: list[int] | None = None) -> list[Agent]:
    """Load logged-in direct Muse agents, optionally limited to selected ids."""
    query = select(Agent).where(Agent.transport == "muse_direct", Agent.muse_cookie_enc.is_not(None))
    if agent_ids:
        query = query.where(Agent.id.in_(agent_ids))
    return list(db.scalars(query.order_by(Agent.id.asc())).all())


def _require_persona(filename: str) -> str:
    """Reject history requests for anything but the five persona files."""
    if filename not in muse_direct_client.WORKSPACE_PERSONA_FILES:
        raise AppError(f"不允许访问工作区文件：{filename}", 400)
    return filename


def _search_one(agent: Agent, query: str, limit: int) -> dict:
    """Search one fleet member without letting its failure abort the fleet."""
    base = {"agent_id": agent.id, "handle": agent.handle, "display_name": agent.display_name}
    try:
        return {**base, "hits": memory_git.search_memory(agent, query, limit), "error": None}
    except Exception as exc:  # noqa: BLE001 - per-agent failures belong in the payload
        logger.warning("fleet memory search failed for agent %s: %s", agent.id, exc)
        return {**base, "hits": [], "error": str(exc)}


def search_fleet_memory(
    db: Session, query: str, agent_ids: list[int] | None = None, limit: int = 8
) -> dict:
    """Fan out one semantic query across every logged-in direct Muse agent."""
    clean = (query or "").strip()
    if not clean:
        raise AppError("搜索关键词不能为空", 400)
    agents = [snapshot_agent(agent) for agent in _direct_agents(db, agent_ids)]
    if not agents:
        return {"query": clean, "agents": []}
    with ThreadPoolExecutor(max_workers=min(6, len(agents))) as pool:
        rows = list(pool.map(lambda item: _search_one(item, clean, limit), agents))
    return {"query": clean, "agents": rows}


def trigger_memory_maintenance(
    db: Session, agent_id: int, action: Literal["reindex", "consolidate"]
) -> dict:
    """Run a reindex or consolidation for one direct agent."""
    if action not in _ACTIONS:
        raise AppError("不支持的记忆维护动作", 400)
    agent = workspace_service.get_direct_agent(db, agent_id)
    handler = memory_git.reindex_memory if action == "reindex" else memory_git.consolidate_memory
    try:
        result = handler(agent)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - normalize unexpected gateway faults to 400
        raise AppError(f"记忆维护失败：{exc}", 400) from exc
    return {"agent_id": agent.id, "handle": agent.handle, "action": action, "result": result}


def list_workspace_history(db: Session, agent_id: int, filename: str, limit: int = 20) -> dict:
    """List Git commits for one whitelisted persona file."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    name = _require_persona(filename)
    return {"agent_id": agent.id, "file": name, "commits": memory_git.git_log(agent, name, limit)}


def preview_workspace_revision(db: Session, agent_id: int, filename: str, commit: str) -> dict:
    """Return the full text of one historical persona revision."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    name = _require_persona(filename)
    content = memory_git.git_show_file(agent, commit, name)
    return {"agent_id": agent.id, "file": name, "commit": commit, "content": content}


def _read_current(agent: Agent, filename: str) -> str:
    """Read the live persona file; a read failure aborts instead of risking data loss."""
    return muse_direct_client.read_workspace_file(agent, filename)


def _best_effort_reindex(agent: Agent) -> bool:
    """Refresh the semantic index after a restore without failing the rollback."""
    try:
        memory_git.reindex_memory(agent)
        return True
    except Exception as exc:  # noqa: BLE001 - restore already succeeded at this point
        logger.warning("reindex after restore failed for agent %s: %s", agent.id, exc)
        return False


def restore_workspace_revision(db: Session, agent_id: int, filename: str, commit: str) -> dict:
    """Back up the live file, write the historical revision back, then reindex."""
    agent = workspace_service.get_direct_agent(db, agent_id)
    name = _require_persona(filename)
    historical = memory_git.git_show_file(agent, commit, name)
    try:
        current = _read_current(agent, name)
    except MuseDirectError as exc:
        raise AppError(f"读取当前版本失败，已取消回滚：{exc}") from exc
    backup_path = workspace_service._backup_vm_file(agent, name, current)
    if (current or "").strip() and not backup_path:
        raise AppError("当前版本备份失败，已取消回滚", 400)
    try:
        workspace_service.write_workspace(db, agent, {name: historical})
    except MuseDirectError as exc:
        raise AppError(f"回滚写入失败：{exc}") from exc
    return {
        "agent_id": agent.id,
        "file": name,
        "commit": commit,
        "backup_path": backup_path,
        "reindexed": _best_effort_reindex(agent),
    }
