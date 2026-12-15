"""v2.2 review handoff: a review verdict releases the parked assignee."""

import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Agent, AgentRun


def _data(response):
    """Return the success payload or fail with the raw response."""
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


def _channel(client, headers):
    slug = f"handoff-{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/channels", json={"slug": slug, "name": slug, "topic": "handoff"}, headers=headers
    )
    return _data(response)


def _task(client, headers, channel_id, assignee_id):
    response = client.post(
        "/api/tasks",
        json={
            "channel_id": channel_id,
            "title": "待验收交付",
            "instruction": "交付一份可分发的验收包",
            "assignee_agent_id": assignee_id,
            "review_mode": "human",
        },
        headers=headers,
    )
    return _data(response)


def _waiting_task(client, headers, task_id):
    _data(client.patch(f"/api/tasks/{task_id}", json={"status": "running"}, headers=headers))
    _data(client.patch(f"/api/tasks/{task_id}", json={"status": "waiting_human"}, headers=headers))


def _park_agent(agent_id, task_id):
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        agent.status = "waiting_human"
        agent.current_task_id = task_id
        db.commit()


def _agent(db, agent_id):
    return db.get(Agent, agent_id)


def test_review_approve_releases_assignee(client, admin_headers, agent_factory):
    agent = agent_factory()
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], agent["id"])
    _waiting_task(client, admin_headers, task["id"])
    _park_agent(agent["id"], task["id"])
    approved = _data(client.post(
        f"/api/tasks/{task['id']}/review", json={"action": "approve"}, headers=admin_headers
    ))
    assert approved["status"] == "done"
    with SessionLocal() as db:
        released = _agent(db, agent["id"])
        assert released.status == "idle"
        assert released.current_task_id is None


def test_review_reject_releases_assignee_and_requeues(client, admin_headers, agent_factory):
    agent = agent_factory()
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], agent["id"])
    _waiting_task(client, admin_headers, task["id"])
    _park_agent(agent["id"], task["id"])
    rejected = _data(client.post(
        f"/api/tasks/{task['id']}/review",
        json={"action": "reject", "note": "补充压测证据"},
        headers=admin_headers,
    ))
    assert rejected["status"] == "pending"
    with SessionLocal() as db:
        released = _agent(db, agent["id"])
        assert released.status == "idle"
        assert released.current_task_id is None
        runs = db.scalars(select(AgentRun).where(AgentRun.task_id == task["id"])).all()
        assert any(run.status == "queued" for run in runs)


def test_cancel_from_waiting_human_releases_assignee(client, admin_headers, agent_factory):
    agent = agent_factory()
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], agent["id"])
    _waiting_task(client, admin_headers, task["id"])
    _park_agent(agent["id"], task["id"])
    cancelled = _data(client.patch(
        f"/api/tasks/{task['id']}", json={"status": "cancelled"}, headers=admin_headers
    ))
    assert cancelled["status"] == "cancelled"
    with SessionLocal() as db:
        released = _agent(db, agent["id"])
        assert released.status == "idle"
        assert released.current_task_id is None


def test_review_does_not_release_an_unrelated_agent(client, admin_headers, agent_factory):
    agent = agent_factory()
    other = agent_factory()
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], agent["id"])
    _waiting_task(client, admin_headers, task["id"])
    _park_agent(agent["id"], task["id"])
    with SessionLocal() as db:
        outsider = db.get(Agent, other["id"])
        outsider.status = "waiting_human"
        db.commit()
    _data(client.post(f"/api/tasks/{task['id']}/review", json={"action": "approve"}, headers=admin_headers))
    with SessionLocal() as db:
        assert db.get(Agent, other["id"]).status == "waiting_human"


def test_scheduler_overview_exposes_waiting_review(client, admin_headers, agent_factory):
    agent = agent_factory()
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], agent["id"])
    _waiting_task(client, admin_headers, task["id"])
    overview = _data(client.get("/api/tasks/scheduler-overview", headers=admin_headers))
    row = next(item for item in overview["channels"] if item["channel_id"] == channel["id"])
    assert overview["total_waiting_review"] >= 1
    assert row["counts"]["waiting_human"] == 1
