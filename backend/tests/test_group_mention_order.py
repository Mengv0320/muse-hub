"""Group @all / multi-@mention runs execute in parallel without roundtable boilerplate."""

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
        json={"content": "@all 继续发图"},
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


def test_mention_all_runs_in_parallel_without_roundtable_prompt(client, admin_headers, agent_factory):
    """Ordinary @all mentions run concurrently without injecting roundtable boilerplate."""
    channel_id, message_id, agents = _start_mention_all(client, admin_headers, agent_factory)
    runs = _mention_runs(channel_id, message_id)
    assert len(runs) == 3
    with SessionLocal() as db:
        trigger = db.get(Message, message_id)
        for run in runs:
            row = db.get(AgentRun, run.id)
            assert discussion_service.discussion_turn_ready(db, row) is True
            assert discussion_service.build_turn_block(db, row, trigger) == ""
        last_agent = db.get(Agent, agents[-1]["id"])
        last_run = db.get(AgentRun, runs[-1].id)
        last_reply = bridge_service.post_message(
            db, last_agent, channel_id, AgentMessageIn(content="好的，已发图。"), run_id=last_run.id,
        )
        assert discussion_service.finalize_discussion(db, last_run, last_agent, last_reply) is None
        decisions = db.scalars(
            select(ContextItem).where(ContextItem.channel_id == channel_id, ContextItem.kind == "decision")
        ).all()
        assert decisions == []
