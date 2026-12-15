"""v2.1 team scheduler plan: ready/blocked buckets and candidate explanation."""

import uuid

from app.core.db import SessionLocal
from app.models import Agent


def _data(response):
    """Return the success payload or fail with the raw response."""
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


def _channel(client, headers):
    slug = f"sched-{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/channels", json={"slug": slug, "name": slug, "topic": "sched"}, headers=headers
    )
    return _data(response)


def _member(client, headers, channel_id, agent_id):
    response = client.post(
        f"/api/channels/{channel_id}/members",
        json={"agent_id": agent_id, "auto_reply": True},
        headers=headers,
    )
    assert response.status_code == 201, response.text


def _idle(agent_id):
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        agent.status = "idle"
        db.commit()


def _task(client, headers, channel_id, title, **extra):
    payload = {"channel_id": channel_id, "title": title, "instruction": f"{title} 的执行说明"}
    payload.update(extra)
    return _data(client.post("/api/tasks", json=payload, headers=headers))


def test_scheduler_plan_ready_and_blocked(client, admin_headers, agent_factory):
    coding = agent_factory(capabilities=["coding"])
    agent_factory(capabilities=["design"])
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coding["id"])
    _idle(coding["id"])
    parent = _task(client, admin_headers, channel["id"], "阻塞上游", priority="urgent", required_tags=["coding"])
    _task(client, admin_headers, channel["id"], "下游任务", depends_on_task_id=parent["id"])
    data = _data(client.get(f"/api/tasks/scheduler-plan?channel_id={channel['id']}", headers=admin_headers))
    assert data["counts"]["pending"] == 2
    assert data["counts"]["ready"] == 1 and data["counts"]["blocked"] == 1
    assert data["next_task"]["id"] == parent["id"]
    assert data["recommended_agent_id"] == coding["id"], data["candidates"][0]["reasons"]
    assert data["candidates"][0]["agent_id"] == coding["id"]
    assert "建议 @" in data["hint"]


def test_scheduler_plan_unblocks_after_dependency_done(client, admin_headers, agent_factory):
    agent = agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], agent["id"])
    _idle(agent["id"])
    parent = _task(client, admin_headers, channel["id"], "先做这个", assignee_agent_id=agent["id"])
    child = _task(client, admin_headers, channel["id"], "再做这个", depends_on_task_id=parent["id"])
    _data(client.patch(f"/api/tasks/{parent['id']}", json={"status": "running"}, headers=admin_headers))
    _data(client.patch(f"/api/tasks/{parent['id']}", json={"status": "done"}, headers=admin_headers))
    data = _data(client.get(f"/api/tasks/scheduler-plan?channel_id={channel['id']}", headers=admin_headers))
    assert data["counts"]["blocked"] == 0
    assert data["next_task"]["id"] == child["id"]
    assert "已指定负责人" not in data["hint"]


def test_scheduler_plan_assigned_task_uses_explicit_owner(client, admin_headers, agent_factory):
    agent = agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    task = _task(client, admin_headers, channel["id"], "指派任务", assignee_agent_id=agent["id"])
    data = _data(client.get(f"/api/tasks/scheduler-plan?channel_id={channel['id']}", headers=admin_headers))
    assert data["next_task"]["id"] == task["id"]
    assert data["recommended_agent_id"] == agent["id"]
    assert "已指定负责人" in data["hint"]


def test_scheduler_plan_empty_and_missing_channel(client, admin_headers):
    channel = _channel(client, admin_headers)
    data = _data(client.get(f"/api/tasks/scheduler-plan?channel_id={channel['id']}", headers=admin_headers))
    assert data["next_task"] is None and data["counts"]["ready"] == 0
    assert "没有待派任务" in data["hint"]
    missing = client.get("/api/tasks/scheduler-plan?channel_id=999999", headers=admin_headers)
    assert missing.status_code == 404


def test_scheduler_plan_blocked_by_walks_the_whole_chain(client, admin_headers, agent_factory):
    agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    first = _task(client, admin_headers, channel["id"], "第一环")
    second = _task(client, admin_headers, channel["id"], "第二环", depends_on_task_id=first["id"])
    third = _task(client, admin_headers, channel["id"], "第三环", depends_on_task_id=second["id"])
    data = _data(client.get(f"/api/tasks/scheduler-plan?channel_id={channel['id']}", headers=admin_headers))
    blocked = {task["id"]: task for task in data["blocked"]}
    assert [item["id"] for item in blocked[third["id"]]["blocked_by"]] == [second["id"], first["id"]]
    assert [item["depth"] for item in blocked[third["id"]]["blocked_by"]] == [1, 2]
    assert blocked[third["id"]]["blocked_by"][0]["status"] == "pending"


def test_task_assign_endpoint_sets_assignee_and_queues_run(client, admin_headers, agent_factory):
    agent = agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], agent["id"])
    _idle(agent["id"])
    task = _task(client, admin_headers, channel["id"], "一键派单", required_tags=["coding"])
    data = _data(
        client.post(
            f"/api/tasks/{task['id']}/assign",
            json={"assignee_agent_id": agent["id"]},
            headers=admin_headers,
        )
    )
    assert data["assignee_agent_id"] == agent["id"]
    assert any(run["agent_id"] == agent["id"] for run in data["agent_runs"])
    assert any(event["event_type"] == "assigned" for event in data["events"])


def test_task_assign_endpoint_rejects_non_pending_task(client, admin_headers, agent_factory):
    agent = agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], agent["id"])
    task = _task(client, admin_headers, channel["id"], "执行中任务")
    _data(client.patch(f"/api/tasks/{task['id']}", json={"status": "running"}, headers=admin_headers))
    response = client.post(
        f"/api/tasks/{task['id']}/assign",
        json={"assignee_agent_id": agent["id"]},
        headers=admin_headers,
    )
    assert response.status_code == 409


def test_scheduler_overview_lists_channels_and_totals(client, admin_headers, agent_factory):
    agent = agent_factory(capabilities=["coding"])
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], agent["id"])
    _idle(agent["id"])
    _task(client, admin_headers, channel["id"], "跨频道队列任务", required_tags=["coding"])
    overview = _data(client.get("/api/tasks/scheduler-overview", headers=admin_headers))
    row = next(item for item in overview["channels"] if item["channel_id"] == channel["id"])
    assert row["counts"]["ready"] == 1
    assert overview["total_ready"] >= 1
    assert "建议 @" in row["hint"]
