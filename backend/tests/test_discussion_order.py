"""Sequential discuss turns: gating, transcript handoff and memory distillation."""

import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Agent, AgentRun, ContextItem, Message
from app.schemas.bridge import AgentMessageIn
from app.services import bridge_service, discussion_service


def _start_discussion(client, headers, agent_factory):
    """Create a group with two auto-reply agents and trigger one /discuss round."""
    suffix = uuid.uuid4().hex[:8]
    first = agent_factory(handle=f"disc-a-{suffix}", display_name="讨论甲", transport="hosted")
    second = agent_factory(handle=f"disc-b-{suffix}", display_name="讨论乙", transport="hosted")
    created = client.post(
        "/api/channels",
        json={"slug": f"disc-{suffix}", "name": f"讨论群 {suffix}", "max_hops": 3},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    channel_id = created.json()["data"]["id"]
    for agent in (first, second):
        joined = client.post(
            f"/api/channels/{channel_id}/members",
            json={"agent_id": agent["id"], "auto_reply": True},
            headers=headers,
        )
        assert joined.status_code == 201, joined.text
    posted = client.post(
        f"/api/channels/{channel_id}/messages",
        json={"content": "/discuss 仅讨论：如何把复杂任务拆成可验收的小步"},
        headers=headers,
    )
    assert posted.status_code == 201, posted.text
    message_id = posted.json()["data"]["id"]
    return channel_id, message_id, first, second


def _discuss_runs(channel_id: int, message_id: int) -> list[AgentRun]:
    with SessionLocal() as db:
        return list(db.scalars(
            select(AgentRun)
            .where(
                AgentRun.channel_id == channel_id,
                AgentRun.trigger_message_id == message_id,
                AgentRun.trigger_type == "discuss",
            )
            .order_by(AgentRun.id.asc())
        ).all())


def test_discussion_turn_ready_waits_for_previous_speaker(client, admin_headers, agent_factory):
    """The second discuss speaker stays blocked while the first run is still pending."""
    channel_id, message_id, _, _ = _start_discussion(client, admin_headers, agent_factory)
    runs = _discuss_runs(channel_id, message_id)
    assert len(runs) == 2
    with SessionLocal() as db:
        first, second = db.get(AgentRun, runs[0].id), db.get(AgentRun, runs[1].id)
        assert discussion_service.discussion_turn_ready(db, first) is True
        assert discussion_service.discussion_turn_ready(db, second) is False
        first.status = "done"
        db.commit()
        assert discussion_service.discussion_turn_ready(db, second) is True


def test_discuss_reply_handoff_shows_previous_speaker(client, admin_headers, agent_factory):
    """Speaker two sees speaker one's reply in the ordered discussion prompt."""
    channel_id, message_id, first_agent, second_agent = _start_discussion(
        client, admin_headers, agent_factory
    )
    runs = _discuss_runs(channel_id, message_id)
    assert len(runs) == 2
    with SessionLocal() as db:
        first_agent_db = db.get(Agent, first_agent["id"])
        second_agent_db = db.get(Agent, second_agent["id"])
        first_run = db.get(AgentRun, runs[0].id)
        second_run = db.get(AgentRun, runs[1].id)
        trigger = db.get(Message, message_id)
        first_run.status = "running"
        db.commit()
        first_block = discussion_service.build_turn_block(db, first_run, trigger)
        assert "第 1/2 位发言" in first_block
        assert "此前发言" not in first_block
        bridge_service.post_message(
            db, first_agent_db, channel_id,
            AgentMessageIn(content="我建议先拆成三阶段，并补充每步验收标准。"),
            run_id=first_run.id,
        )
        db.expire_all()
        second_run = db.get(AgentRun, runs[1].id)
        assert discussion_service.discussion_turn_ready(db, second_run) is True
        second_block = discussion_service.build_turn_block(db, second_run, trigger)
        assert "第 2/2 位发言" in second_block
        assert "拆成三阶段" in second_block
        assert "第 1/2 位" not in second_block


def test_discuss_finalize_creates_single_low_trust_memory(client, admin_headers, agent_factory):
    """The last speaker's reply distills the round once into a Tier 1 decision item."""
    channel_id, message_id, first_agent, second_agent = _start_discussion(
        client, admin_headers, agent_factory
    )
    runs = _discuss_runs(channel_id, message_id)
    assert len(runs) == 2
    with SessionLocal() as db:
        first_agent_db = db.get(Agent, first_agent["id"])
        second_agent_db = db.get(Agent, second_agent["id"])
        first_run = db.get(AgentRun, runs[0].id)
        first_run.status = "running"
        db.commit()
        bridge_service.post_message(
            db, first_agent_db, channel_id,
            AgentMessageIn(content="我建议先拆成三阶段，并补充每步验收标准。"),
            run_id=first_run.id,
        )
        second_run = db.get(AgentRun, runs[1].id)
        second_run.status = "running"
        db.commit()
        second_reply, _ = bridge_service.post_message(
            db, second_agent_db, channel_id,
            AgentMessageIn(content="【本轮结论】先做最小可验收版本。【行动项】下周复盘。"),
            run_id=second_run.id,
        )
        db.expire_all()
        items = list(db.scalars(
            select(ContextItem).where(
                ContextItem.channel_id == channel_id, ContextItem.kind == "decision"
            )
        ).all())
        assert len(items) == 1
        assert items[0].trust == "low"
        assert "【讨论沉淀】" in items[0].content
        assert "拆成三阶段" in items[0].content
        assert "本轮结论" in items[0].content
        final_run = db.get(AgentRun, runs[1].id)
        second_reply = db.get(Message, second_reply.id)
        duplicate = discussion_service.finalize_discussion(db, final_run, second_agent_db, second_reply)
        assert duplicate is None
        assert len(db.scalars(select(ContextItem).where(
            ContextItem.channel_id == channel_id, ContextItem.kind == "decision"
        )).all()) == 1
