"""Business logic for the interactive Space sandbox, idea cards and goal follow-ups."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models import Agent
from app.services.agent_snapshot import snapshot_agent
from app.services.error_text import _friendly_error
from app.services.muse_direct import spaces_ideas
from app.services.muse_direct.errors import MuseDirectError
from app.services.workspace_service import get_direct_agent

logger = logging.getLogger(__name__)

_MAX_ERROR_CHARS = 200


def _error_text(exc: Exception) -> str:
    """Build one bounded per-agent failure message."""
    return (str(exc).strip() or _friendly_error(exc))[:_MAX_ERROR_CHARS]


def _guard(action: str, func, *args):
    """Translate gateway failures into user-facing AppError."""
    try:
        return func(*args)
    except AppError:
        raise
    except MuseDirectError as exc:
        raise AppError(f"{action}失败：{_error_text(exc)}", 400) from exc
    except Exception as exc:  # noqa: BLE001 - gateway protocol failures are user-visible 400s
        raise AppError(f"{action}失败：{_error_text(exc)}", 400) from exc


async def _run(action: str, func, *args):
    """Run one blocking Meta call off the event loop with unified error mapping."""
    return await asyncio.to_thread(_guard, action, func, *args)


async def render_space(db: Session, agent_id: int, slug: str) -> tuple[bytes, str]:
    """Render one interactive Space document for the sandboxed preview."""
    agent = get_direct_agent(db, agent_id)
    data, media_type = await _run("Space 预览", spaces_ideas.render_space_html, agent, slug)
    logger.info("space render agent_id=%s slug=%s bytes=%s", agent.id, slug, len(data))
    return data, media_type


async def space_asset(db: Session, agent_id: int, slug: str, subpath: str) -> tuple[bytes, str]:
    """Fetch one supporting Space asset through the Hub proxy."""
    agent = get_direct_agent(db, agent_id)
    return await _run("Space 资源", spaces_ideas.get_space_asset, agent, slug, subpath)


async def space_debug(db: Session, agent_id: int, slug: str) -> dict:
    """Read the render diagnostics of one Space."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("Space 调试", spaces_ideas.get_space_debug, agent, slug)
    return {"agent_id": agent.id, **result}


async def space_side_chat(db: Session, agent_id: int, space_id: str) -> dict:
    """Read the side-chat payload bound to one Space."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("读取 Space 侧聊", spaces_ideas.get_space_side_chat, agent, space_id)
    return {"agent_id": agent.id, **result}


async def save_space_side_chat(db: Session, agent_id: int, space_id: str, payload: dict) -> dict:
    """Persist the side-chat payload bound to one Space."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("保存 Space 侧聊", spaces_ideas.set_space_side_chat, agent, space_id, payload)
    return {"agent_id": agent.id, **result}


async def idea_card_detail(db: Session, agent_id: int, card_id: str) -> dict:
    """Read one idea card detail for the hub panel."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("读取灵感卡片", spaces_ideas.get_idea_card_detail, agent, card_id)
    return {"agent_id": agent.id, **result}


async def execute_idea_card(db: Session, agent_id: int, card_id: str) -> dict:
    """Ask Muse to execute one idea card immediately."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("执行灵感卡片", spaces_ideas.execute_idea_card, agent, card_id)
    logger.info("idea card execute agent_id=%s card_id=%s", agent.id, card_id)
    return {"agent_id": agent.id, **result}


async def goal_detail(db: Session, agent_id: int, goal_id: str) -> dict:
    """Read one native goal with its official suggestions."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("读取目标", spaces_ideas.get_goal, agent, goal_id)
    return {"agent_id": agent.id, **result}


async def update_goal(db: Session, agent_id: int, goal_id: str, payload: dict) -> dict:
    """Update one native goal through whitelisted fields."""
    agent = get_direct_agent(db, agent_id)
    result = await _run("更新目标", spaces_ideas.update_goal, agent, goal_id, payload)
    logger.info("goal update agent_id=%s goal_id=%s fields=%s", agent.id, goal_id, sorted(payload))
    return {"agent_id": agent.id, **result}


async def decide_goal_suggestion(
    db: Session,
    agent_id: int,
    goal_id: str,
    suggestion_id: str,
    decision: str,
) -> dict:
    """Accept, dismiss or reject one official goal suggestion."""
    agent = get_direct_agent(db, agent_id)
    result = await _run(
        "处理目标建议",
        spaces_ideas.decide_goal_suggestion,
        agent,
        goal_id,
        suggestion_id,
        decision,
    )
    logger.info("goal suggestion agent_id=%s goal_id=%s decision=%s", agent.id, goal_id, decision)
    return {"agent_id": agent.id, **result}


async def goal_actions(db: Session, agent_id: int, goal_id: str) -> dict:
    """Read the executed action stream of one native goal."""
    agent = get_direct_agent(db, agent_id)
    items = await _run("读取目标流水", spaces_ideas.list_goal_actions, agent, goal_id)
    return {"agent_id": agent.id, "goal_id": goal_id, "items": items}


def _fleet_agents(db: Session, agent_id: int | None) -> list:
    """Snapshot one requested agent or every logged-in direct agent."""
    if agent_id is not None:
        return [snapshot_agent(get_direct_agent(db, agent_id))]
    query = (
        select(Agent)
        .where(Agent.transport == "muse_direct", Agent.muse_cookie_enc.is_not(None), Agent.muse_cookie_enc != "")
        .order_by(Agent.id.asc())
    )
    return [snapshot_agent(agent) for agent in db.scalars(query).all()]


def _fleet_cards(agent) -> list[dict]:
    """Load one agent's idea cards and stamp the owning agent on each row."""
    owner = {"agent_id": agent.id, "handle": agent.handle or "", "display_name": agent.display_name or ""}
    return [{**owner, **row} for row in spaces_ideas.list_idea_cards(agent)]


def list_fleet_idea_cards(db: Session, agent_id: int | None = None) -> dict:
    """Aggregate idea cards across direct agents, isolating offline accounts."""
    agents = _fleet_agents(db, agent_id)
    items: list[dict] = []
    failed: list[dict] = []
    if agents:
        with ThreadPoolExecutor(max_workers=min(5, len(agents))) as pool:
            futures = {pool.submit(_fleet_cards, agent): agent for agent in agents}
            for future, agent in futures.items():
                try:
                    items.extend(future.result())
                except Exception as exc:  # noqa: BLE001 - one offline account must not break the strip
                    failed.append(
                        {"agent_id": agent.id, "handle": agent.handle or "", "error": _error_text(exc)}
                    )
    return {"items": items, "failed": failed, "count": len(items)}


__all__ = [
    "decide_goal_suggestion",
    "execute_idea_card",
    "goal_actions",
    "goal_detail",
    "idea_card_detail",
    "list_fleet_idea_cards",
    "render_space",
    "save_space_side_chat",
    "space_asset",
    "space_debug",
    "space_side_chat",
    "update_goal",
]
