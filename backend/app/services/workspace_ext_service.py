"""Extended VM workspace services: inline editing, folders, hubctl health."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models import Agent
from app.services import hubctl_service, muse_direct_client
from app.services.muse_direct import fs_ops_ext
from app.services.workspace_service import get_direct_agent

logger = logging.getLogger(__name__)

_HUBCTL_HINT = (
    "\n\n## Muse Hub 拉取工具（hubctl）\n"
    "需要查询频道消息、任务或提交灵魂提案时，在虚拟机内运行：\n"
    "`python your_files/.hub/hubctl.py <channels|unread|history|search|dm|tasks|task|fetch|propose-soul>`\n"
)


async def _run(func, *args):
    """Run one blocking Meta call off the event loop and map failures to HTTP errors."""
    try:
        return await asyncio.to_thread(func, *args)
    except fs_ops_ext.VmFileTooLargeError as exc:
        raise AppError(str(exc), 413) from exc
    except Exception as exc:  # noqa: BLE001 - Meta protocol failures are user-visible 400s
        raise AppError(str(exc) or "虚拟机文件操作失败", 400) from exc


def _agent(db: Session, agent_id: int) -> Agent:
    """Load one logged-in direct Muse agent or raise 404/409."""
    return get_direct_agent(db, agent_id)


async def export_vm_path(db: Session, agent_id: int, path: str) -> tuple[bytes, str]:
    """Download one VM file or folder as an attachment payload."""
    agent = _agent(db, agent_id)
    data, filename = await _run(fs_ops_ext.export_vm_path, agent, path)
    logger.info("vm workspace export agent_id=%s path=%s bytes=%s", agent.id, path, len(data))
    return data, filename


async def read_vm_text(db: Session, agent_id: int, path: str) -> dict:
    """Read one VM text file for the in-app preview and editor."""
    agent = _agent(db, agent_id)
    result = await _run(fs_ops_ext.read_vm_text_file, agent, path)
    return {"agent_id": agent.id, **result}


async def write_vm_text(db: Session, agent_id: int, path: str, content: str) -> dict:
    """Save an edited VM text file and log the audited write."""
    agent = _agent(db, agent_id)
    result = await _run(fs_ops_ext.write_vm_text_file, agent, path, content)
    logger.info(
        "vm workspace write agent_id=%s path=%s bytes=%s",
        agent.id, result.get("path"), result.get("size"),
    )
    return {"agent_id": agent.id, **result}


async def create_vm_dir(db: Session, agent_id: int, path: str) -> dict:
    """Create one VM directory inside the current workspace folder."""
    agent = _agent(db, agent_id)
    result = await _run(fs_ops_ext.mkdir_vm_dir, agent, path)
    logger.info("vm workspace mkdir agent_id=%s path=%s", agent.id, result.get("path"))
    return {"agent_id": agent.id, **result}


async def move_vm_path(db: Session, agent_id: int, src_path: str, dst_path: str) -> dict:
    """Rename or move one VM file or directory."""
    agent = _agent(db, agent_id)
    result = await _run(fs_ops_ext.rename_vm_path, agent, src_path, dst_path)
    logger.info(
        "vm workspace rename agent_id=%s src=%s dst=%s",
        agent.id, result.get("src_path"), result.get("dst_path"),
    )
    return {"agent_id": agent.id, **result}


async def get_hubctl_status(db: Session, agent_id: int) -> dict:
    """Return hubctl installation metadata for one Muse."""
    agent = _agent(db, agent_id)
    result = await _run(fs_ops_ext.check_hubctl_health, agent)
    return {"agent_id": agent.id, **result}


def ensure_agents_md_hint(agent: Agent) -> bool:
    """Append the hubctl usage hint to AGENTS.md when it is still missing."""
    existing = muse_direct_client.read_workspace_file(agent, "AGENTS.md")
    if "hubctl.py" in existing:
        return False
    merged = (existing.rstrip() + _HUBCTL_HINT).strip() + "\n"
    muse_direct_client.write_workspace_file(
        agent, "AGENTS.md", merged[: muse_direct_client.MAX_WORKSPACE_FILE_CHARS]
    )
    return True


async def repair_hubctl(db: Session, agent_id: int) -> dict:
    """Reinstall hubctl.py and refresh the AGENTS.md bridge hint."""
    agent = _agent(db, agent_id)
    install = await _run(hubctl_service.install_hubctl_to_vm, agent)
    hint_added = await _run(ensure_agents_md_hint, agent)
    health = await _run(fs_ops_ext.check_hubctl_health, agent)
    logger.info("vm workspace hubctl repair agent_id=%s installed=%s", agent.id, install.get("installed"))
    return {
        "agent_id": agent.id,
        "installed": bool(install.get("installed")),
        "hubctl_path": install.get("hubctl_path"),
        "public_hub": install.get("public_hub"),
        "agents_md_updated": hint_added,
        "health": health,
    }


__all__ = [
    "read_vm_text",
    "write_vm_text",
    "create_vm_dir",
    "move_vm_path",
    "get_hubctl_status",
    "repair_hubctl",
]
