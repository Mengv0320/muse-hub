"""Capability, workload and quota-aware dispatch scoring."""

import re
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Agent, AgentRun, ChannelMember
from app.models.base import utcnow
from app.services import channel_service, notification_service

_EXCLUDED_STATUSES = ("pending_handshake", "offline", "auth_expired")
_STATUS_SCORE = {"idle": 22.0, "thinking": 15.0, "working": 6.0, "waiting_human": 3.0, "discussing": 8.0}
_STATUS_LABELS = {
    "idle": "空闲",
    "thinking": "思考中",
    "working": "执行中",
    "waiting_human": "等待人工",
    "discussing": "讨论中",
    "offline": "离线",
    "auth_expired": "凭据失效",
    "pending_handshake": "待握手",
}
_TAG_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")


def _normalize_tag(value: str) -> str:
    """Normalize one skill tag for stable role/capability matching."""
    return _TAG_RE.sub("-", str(value or "").strip().lower()).strip("-")


def _required_tags(values: list[str] | tuple[str, ...] | None) -> list[str]:
    """Return unique normalized required tags."""
    result: list[str] = []
    for value in values or []:
        tag = _normalize_tag(value)
        if tag and tag not in result:
            result.append(tag)
    return result


def _agent_labels(agent: Agent) -> set[str]:
    """Collect normalized capabilities and role labels advertised by one agent."""
    labels = {_normalize_tag(agent.role)}
    labels.update(_normalize_tag(item) for item in agent.capabilities)
    labels.discard("")
    return labels


def _matched_tags(agent: Agent, required: list[str]) -> list[str]:
    """Return the required tags this agent can satisfy."""
    labels = _agent_labels(agent)
    return [tag for tag in required if tag in labels]


def _transport_ready(agent: Agent) -> bool:
    """Check whether the agent's transport has the credentials it needs."""
    if agent.transport == "muse_direct":
        return bool(agent.muse_cookie_enc)
    return True


def _active_run_counts(db: Session, agent_ids: list[int]) -> dict[int, int]:
    """Batch-count queued and running runs per agent in one indexed query."""
    if not agent_ids:
        return {}
    rows = db.execute(
        select(AgentRun.agent_id, func.count(AgentRun.id))
        .where(AgentRun.agent_id.in_(agent_ids), AgentRun.status.in_(("queued", "running")))
        .group_by(AgentRun.agent_id)
    ).all()
    return {int(agent_id): int(count) for agent_id, count in rows}


def _yield_threshold(db: Session) -> int:
    """Read the low-quota yield threshold from notification settings."""
    try:
        value = int(notification_service.get_settings(db).get("quota_yield_threshold", 15))
    except (TypeError, ValueError):
        return 15
    return max(0, min(50, value))


def _quota_assessment(agent: Agent, yield_threshold: int = 15) -> dict:
    """Convert the cached official quota snapshot into dispatch facts."""
    if agent.transport != "muse_direct":
        return {"eligible": True, "score": 15.0, "state": "not_applicable", "reason": "非直连成员不参与 Muse 额度评分"}
    checked_at = agent.quota_checked_at
    if checked_at is not None and checked_at.tzinfo is None:
        checked_at = checked_at.replace(tzinfo=utcnow().tzinfo)
    stale = checked_at is None or utcnow() - checked_at > timedelta(seconds=settings.quota_stale_seconds)
    used = agent.quota_percent_used
    topup = agent.quota_topup_balance
    has_topup = (topup or 0) > 0
    status = (agent.quota_status or "").upper()
    exhausted = not has_topup and (
        status in ("EXHAUSTED", "DEPLETED") or (used is not None and used >= 100)
    )
    if exhausted:
        return {"eligible": False, "score": 0.0, "state": "exhausted", "stale": stale, "reason": "额度已耗尽"}
    if used is None:
        reason = "周额度已用尽，仍有额外词元" if has_topup else "额度快照未知"
        return {"eligible": True, "score": 11.0 if has_topup else 8.0, "state": "unknown",
                "stale": stale, "reason": reason}
    remaining = max(0.0, 100.0 - float(used))
    score = remaining * 0.22 + (3.0 if has_topup else 0.0) - (4.0 if stale else 0.0)
    state = "healthy" if remaining >= 30 else "warning" if remaining >= 10 else "low"
    reason = f"剩余额度约 {remaining:.0f}%"
    if has_topup and (remaining <= 0 or status in ("EXHAUSTED", "DEPLETED")):
        reason = "周额度已用尽，仍有额外词元"
    yield_penalty = yield_threshold > 0 and not has_topup and remaining < float(yield_threshold)
    final_score = max(0.0, min(25.0, score)) - (18.0 if yield_penalty else 0.0)
    result = {"eligible": True, "score": final_score, "state": state,
              "stale": stale, "reason": reason}
    if yield_penalty:
        result["reasons"] = ["低于让行阈值，优先让给高额度成员"]
    return result


def _member_rows(db: Session, channel_id: int, auto_only: bool) -> list:
    """Load channel members in stable join order."""
    statement = (
        select(Agent, ChannelMember)
        .join(ChannelMember, ChannelMember.agent_id == Agent.id)
        .where(ChannelMember.channel_id == channel_id)
        .order_by(ChannelMember.id.asc())
    )
    if auto_only:
        statement = statement.where(ChannelMember.auto_reply.is_(True))
    return list(db.execute(statement).all())


def _readiness(agent: Agent) -> tuple[float, list[str], bool]:
    """Score transport readiness and current lifecycle status."""
    reasons: list[str] = []
    eligible = True
    score = 0.0
    label = _STATUS_LABELS.get(agent.status, agent.status)
    if agent.status in _EXCLUDED_STATUSES:
        eligible = False
        reasons.append(f"当前{label}，不可派发")
    else:
        score += _STATUS_SCORE.get(agent.status, 0.0)
        reasons.append("空闲可立即执行" if agent.status == "idle" else f"当前{label}，会排队执行")
    if not _transport_ready(agent):
        eligible = False
        reasons.append("缺少 Muse 直连凭据")
    return score, reasons, eligible


def _skill_score(agent: Agent, required: list[str]) -> tuple[float, list[str], bool, list[str]]:
    """Score capability/role coverage for required task tags."""
    matched = _matched_tags(agent, required)
    if not required:
        return 18.0, ["未限定能力标签"], True, matched
    if len(matched) == len(required):
        return 45.0, ["匹配能力标签 " + "、".join(matched)], True, matched
    if matched:
        missing = [tag for tag in required if tag not in matched]
        return 0.0, ["仅匹配 " + "、".join(matched) + "；缺少 " + "、".join(missing)], False, matched
    return 0.0, ["未匹配任务要求的能力标签"], False, matched


def _candidate(agent: Agent, required: list[str], queued: int, yield_threshold: int = 15) -> dict:
    """Score one member and explain every positive or negative factor."""
    score, reasons, eligible = _readiness(agent)
    skill_score, skill_reasons, skill_eligible, matched = _skill_score(agent, required)
    score += skill_score
    reasons.extend(skill_reasons)
    eligible = eligible and skill_eligible
    quota = _quota_assessment(agent, yield_threshold)
    eligible = eligible and bool(quota["eligible"])
    score += float(quota["score"])
    reasons.append(str(quota["reason"]))
    reasons.extend(quota.get("reasons", []))
    if queued:
        score -= min(15.0, queued * 4.0)
        reasons.append(f"已有 {queued} 条进行中/排队任务")
    used = agent.quota_percent_used
    return {
        "agent_id": agent.id,
        "handle": agent.handle,
        "display_name": agent.display_name,
        "role": agent.role,
        "transport": agent.transport,
        "status": agent.status,
        "eligible": eligible,
        "score": round(max(0.0, score), 1),
        "matched_tags": matched,
        "queued_runs": queued,
        "quota_percent_used": used,
        "quota_remaining_percent": None if used is None else round(max(0.0, 100.0 - float(used)), 1),
        "quota_status": agent.quota_status,
        "quota_topup_balance": agent.quota_topup_balance,
        "quota_state": quota["state"],
        "quota_stale": bool(quota.get("stale")),
        "reasons": reasons,
    }


def score_candidates(
    db: Session, channel_id: int, required_tags: list[str] | tuple[str, ...] | None = None,
    auto_only: bool = True,
) -> list[dict]:
    """Rank channel members by skill match, readiness, workload and cached quota."""
    channel_service.get_channel(db, channel_id)
    required = _required_tags(required_tags)
    yield_threshold = _yield_threshold(db)
    rows = _member_rows(db, channel_id, auto_only)
    active_counts = _active_run_counts(db, [agent.id for agent, _member in rows])
    candidates = [
        _candidate(agent, required, active_counts.get(agent.id, 0), yield_threshold)
        for agent, _member in rows
    ]
    candidates.sort(key=lambda item: (item["eligible"], item["score"]), reverse=True)
    return candidates


def preview_dispatch(
    db: Session, channel_id: int, required_tags: list[str] | tuple[str, ...] | None = None,
    auto_only: bool = True,
) -> dict:
    """Build the UI-facing ranked dispatch preview for one prospective task."""
    candidates = score_candidates(db, channel_id, required_tags, auto_only)
    recommended = next((item for item in candidates if item["eligible"]), None)
    return {
        "channel_id": channel_id,
        "required_tags": _required_tags(required_tags),
        "recommended_agent_id": recommended["agent_id"] if recommended else None,
        "candidates": candidates,
    }


def pool_agents(db: Session, channel_id: int, required_tags: list[str] | tuple[str, ...] | None = None) -> list[Agent]:
    """Return the bounded quota-aware pool invited to claim an unassigned task."""
    ranked = score_candidates(db, channel_id, required_tags, auto_only=True)
    selected = [item["agent_id"] for item in ranked if item["eligible"]][: settings.dispatch_pool_fanout]
    if not selected:
        return []
    by_id = {agent.id: agent for agent in db.scalars(select(Agent).where(Agent.id.in_(selected))).all()}
    return [by_id[agent_id] for agent_id in selected if agent_id in by_id]


__all__ = ["score_candidates", "preview_dispatch", "pool_agents"]
