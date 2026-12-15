"""Sequential round-table discussion: turn gating, transcript and distillation."""

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AgentRun, AgentRunStep, ContextItem, Message

PENDING_STATUSES = ("queued", "running", "waiting_approval")
MAX_TRANSCRIPT_MESSAGES = 8
MAX_TRANSCRIPT_CHARS = 3200
ROUND_TRIGGER_TYPES = ("discuss", "mention")


def _round_runs(db: Session, run: AgentRun) -> list[AgentRun]:
    """Return every run of the same round trigger, in speaking order."""
    if run.trigger_type not in ROUND_TRIGGER_TYPES:
        return [run]
    statement = (
        select(AgentRun)
        .where(
            AgentRun.channel_id == run.channel_id,
            AgentRun.trigger_message_id == run.trigger_message_id,
            AgentRun.trigger_type == run.trigger_type,
        )
        .order_by(AgentRun.id.asc())
    )
    return list(db.scalars(statement).all())


def discussion_turn_ready(db: Session, run: AgentRun) -> bool:
    """Only let a round speaker start after every earlier speaker finished."""
    if run.trigger_type not in ROUND_TRIGGER_TYPES or run.task_id is not None:
        return True
    earlier = db.scalar(
        select(AgentRun.id)
        .where(
            AgentRun.channel_id == run.channel_id,
            AgentRun.trigger_message_id == run.trigger_message_id,
            AgentRun.trigger_type == run.trigger_type,
            AgentRun.id < run.id,
            AgentRun.status.in_(PENDING_STATUSES),
        )
        .limit(1)
    )
    return earlier is None


def _run_message_ids(db: Session, runs: list[AgentRun]) -> list[int]:
    """Resolve the posted message of each finished run through its message step."""
    ids: list[int] = []
    for item in runs:
        steps = db.scalars(
            select(AgentRunStep)
            .where(AgentRunStep.run_id == item.id, AgentRunStep.kind == "message")
            .order_by(AgentRunStep.id.asc())
        ).all()
        for step in steps:
            try:
                payload = json.loads(step.detail_json or "{}")
                message_id = int(payload.get("message_id") or 0)
            except (TypeError, ValueError):
                continue
            if message_id and message_id not in ids:
                ids.append(message_id)
    return ids


def _transcript(db: Session, runs: list[AgentRun]) -> list[str]:
    """Render earlier speakers' replies, newest composition capped to a small window."""
    ids = _run_message_ids(db, runs)[-MAX_TRANSCRIPT_MESSAGES:]
    if not ids:
        return []
    rows = db.scalars(select(Message).where(Message.id.in_(ids)).order_by(Message.id.asc())).all()
    lines = [
        f"@{row.sender_name}: {str(row.content or '').strip()[:600]}"
        for row in rows
        if str(row.content or "").strip()
    ]
    return lines


def build_turn_block(db: Session, run: AgentRun, trigger: Message | None) -> str:
    """Build the ordered-discussion prompt block for the current speaker."""
    if run.trigger_type not in ROUND_TRIGGER_TYPES or run.task_id is not None or trigger is None:
        return ""
    runs = _round_runs(db, run)
    if len(runs) < 2:
        return ""
    position = next((idx for idx, item in enumerate(runs) if item.id == run.id), 0)
    turn, total = position + 1, max(len(runs), 1)
    transcript = _transcript(db, runs[:position])
    lines = [
        f"【顺序圆桌讨论 · 第 {turn}/{total} 位发言】",
        "这是频道内的多智能体顺序讨论，不是并行问答；前面的队友已经发言完毕。",
    ]
    if transcript:
        lines.append("【此前发言】\n" + "\n".join(transcript)[:MAX_TRANSCRIPT_CHARS])
    if turn == 1:
        lines.append("你是首位发言者：先界定问题与目标，给出独立判断和可执行建议，并留下后续队友需要回答的问题。")
    else:
        lines.append(
            "先明确回应前面队友的观点（哪里同意、哪里不同意及理由），再补充新信息、风险或行动；"
            "不要复述已经说过的内容，也不要空泛附和。"
        )
    if turn == total:
        lines.append(
            "你是最后一位发言者：综合全场输出「【本轮结论】」与「【行动项】」，给出最终建议；"
            "若形成可复用的结论，请提炼成 2~5 行写入 MEMORY.md，不要记录原始流水账。"
        )
    else:
        lines.append("不要假装已经达成一致；把需要后续队友回答的问题写清楚，并注明你的阶段性结论。")
    lines.append("使用中文，简洁分点，最多约 350 字；不要 @ 其他成员，避免触发额外接力。")
    return "\n".join(lines)[:MAX_TRANSCRIPT_CHARS + 1400]


def _topic(trigger: Message) -> str:
    """Strip the /discuss command and keep a compact topic label."""
    text = re.sub(r"^\s*/discuss\b", "", str(trigger.content or ""), flags=re.IGNORECASE).strip()
    return (text or "群聊讨论")[:200]


def finalize_discussion(
    db: Session, run: AgentRun, agent, message: Message
) -> ContextItem | None:
    """Distill the finished round into one low-trust Tier 1 decision item."""
    if run.trigger_type not in ROUND_TRIGGER_TYPES or run.task_id is not None:
        return None
    runs = _round_runs(db, run)
    if len(runs) < 2 or runs[-1].id != run.id:
        return None
    trigger = db.get(Message, run.trigger_message_id)
    if trigger is None:
        return None
    db.flush()
    ids = _run_message_ids(db, runs)
    if not ids:
        return None
    marker = json.dumps(ids)
    existing = db.scalar(
        select(ContextItem.id).where(
            ContextItem.channel_id == run.channel_id,
            ContextItem.kind == "decision",
            ContextItem.source_message_ids_json == marker,
        )
    )
    if existing is not None:
        return None
    transcript = _transcript(db, runs)
    conclusion = str(message.content or "").strip()[:1200]
    body = "\n".join([
        f"【讨论沉淀】{_topic(trigger)}",
        "\n".join(transcript)[-1600:],
        "【最终结论】",
        conclusion,
    ])
    item = ContextItem(
        channel_id=run.channel_id,
        thread_id=trigger.thread_id,
        agent_id=agent.id,
        kind="decision",
        content=body[:4000],
        trust="low",
        source_message_ids_json=marker,
        pinned=False,
    )
    db.add(item)
    db.flush()
    return item


__all__ = [
    "discussion_turn_ready",
    "build_turn_block",
    "finalize_discussion",
]
