"""Sequential group mention rounds: gating, transcript handoff and distillation."""

import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Agent, AgentRun, ContextItem, Message
from app.schemas.bridge import AgentMessageIn
from app.services import bridge_service, discussion_service


def _start_mention_all(client, headers, agent_factory):
    """Create a group with three auto-reply agents and trigger one @all message."""
    suffix = uuid.uuid4().hex[:8]
    agents = [
        agent_factory(handle=f"all-{tag}-{suffix}", display_name=f"群员{tag}", transport="hosted")
        for tag in ("a", "b", "c")
    ]
    created = client.post(
        "/api/channels",
        json={"slug": f"all-{suffix}", "name": f"群组协同 {suffix}", "max_hops": 3},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    channel_id = created.json()["data"]["id"]
    for agent in agents:
        joined = client.post(
            f"/api/channels/{channel_id}/members",
            json={"agent_id": agent["id"], "auto_reply": True},
            headers=headers,
        )
        assert joined.status_code == 201, joined.text
    posted = client.post(
        f"/api/channels/{channel_id}/messages",
        json={"content": "@all 每日任务：给出一个可执行的小方案"},
        headers=headers,
    )
    assert posted.status_code == 201, posted.text
    return channel_id, posted.json()["data"]["id"], agents


def _mention_runs(channel_id: int, message_id: int) -> list[AgentRun]:
    with SessionLocal() as db:
        return list(db.scalars(
            select(AgentRun)
            .where(
                AgentRun.channel_id == channel_id,
                AgentRun.trigger_message_id == message_id,
                AgentRun.trigger_type == "mention",
            )
            .order_by(AgentRun.id.asc())
        ).all())


def test_mention_all_round_waits_for_each_previous_speaker(
    client, admin_headers, agent_factory
):
    """The second and third @all speakers stay queued until the previous one is done."""
    channel_id, message_id, _ = _start_mention_all(client, admin_headers, agent_factory)
    runs = _mention_runs(channel_id, message_id)
    assert len(runs) == 3
    with SessionLocal() as db:
        first, second, third = [db.get(AgentRun, run.id) for run in runs]
        assert discussion_service.discussion_turn_ready(db, first) is True
        assert discussion_service.discussion_turn_ready(db, second) is False
        assert discussion_service.discussion_turn_ready(db, third) is False
        first.status = "done"
        db.commit()
        assert discussion_service.discussion_turn_ready(db, second) is True
        assert discussion_service.discussion_turn_ready(db, third) is False
        second.status = "done"
        db.commit()
        assert discussion_service.discussion_turn_ready(db, third) is True


def test_mention_all_reply_handoff_shows_previous_speaker(client, admin_headers, agent_factory):
    """An @all speaker's prompt carries the previous speaker's reply."""
    channel_id, message_id, agents = _start_mention_all(client, admin_headers, agent_factory)
    runs = _mention_runs(channel_id, message_id)
    with SessionLocal() as db:
        first_agent = db.get(Agent, agents[0]["id"])
        first_run = db.get(AgentRun, runs[0].id)
        second_run = db.get(AgentRun, runs[1].id)
        trigger = db.get(Message, message_id)
        first_run.status = "running"
        db.commit()
        first_block = discussion_service.build_turn_block(db, first_run, trigger)
        assert "第 1/3 位发言" in first_block
        assert "此前发言" not in first_block
        bridge_service.post_message(
            db, first_agent, channel_id,
            AgentMessageIn(content="我建议先做最小可验收版本，再逐轮补充。"),
            run_id=first_run.id,
        )
        db.expire_all()
        second_block = discussion_service.build_turn_block(db, db.get(AgentRun, runs[1].id), trigger)
        assert "第 2/3 位发言" in second_block
        assert "此前发言" in second_block
        assert "最小可验收版本" in second_block


def test_mention_all_last_speaker_creates_single_decision(client, admin_headers, agent_factory):
    """The last @all speaker distills the round once into a low-trust decision item."""
    channel_id, message_id, agents = _start_mention_all(client, admin_headers, agent_factory)
    runs = _mention_runs(channel_id, message_id)
    with SessionLocal() as db:
        for index in (0, 1):
            run = db.get(AgentRun, runs[index].id)
            run.status = "running"
            db.commit()
            bridge_service.post_message(
                db, db.get(Agent, agents[index]["id"]), channel_id,
                AgentMessageIn(content=f"第{index + 1}位观点：先确认目标再动手。"),
                run_id=run.id,
            )
        last_run = db.get(AgentRun, runs[-1].id)
        last_run.status = "running"
        db.commit()
        bridge_service.post_message(
            db, db.get(Agent, agents[-1]["id"]), channel_id,
            AgentMessageIn(content="【本轮结论】先做最小可验收版本。【行动项】明日复盘。"),
            run_id=last_run.id,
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
        assert "本轮结论" in items[0].content
        assert "第1位观点" in items[0].content


def test_single_target_mention_keeps_plain_prompt(client, admin_headers, agent_factory):
    """A one-speaker mention is not a round and gets no turn block or decision item."""
    suffix = uuid.uuid4().hex[:8]
    agent = agent_factory(handle=f"solo-{suffix}", transport="hosted")
    channel = client.post(
        "/api/channels",
        json={"slug": f"solo-{suffix}", "name": f"单人 {suffix}", "max_hops": 3},
        headers=admin_headers,
    )
    channel_id = channel.json()["data"]["id"]
    client.post(
        f"/api/channels/{channel_id}/members",
        json={"agent_id": agent["id"], "auto_reply": True},
        headers=admin_headers,
    )
    posted = client.post(
        f"/api/channels/{channel_id}/messages",
        json={"content": f"@{agent['handle']} 你好"},
        headers=admin_headers,
    )
    message_id = posted.json()["data"]["id"]
    runs = _mention_runs(channel_id, message_id)
    assert len(runs) == 1
    with SessionLocal() as db:
        run = db.get(AgentRun, runs[0].id)
        trigger = db.get(Message, message_id)
        assert discussion_service.discussion_turn_ready(db, run) is True
        assert discussion_service.build_turn_block(db, run, trigger) == ""
