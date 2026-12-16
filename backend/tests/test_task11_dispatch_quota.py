"""Quota-aware task dispatch preview and pool fanout."""

import uuid
from datetime import timedelta

import pytest

from sqlalchemy import select, update

from app.core.db import SessionLocal
from app.models import Agent, AgentRun, Message, Task
from app.models.base import utcnow


def _data(response):
    assert set(response.json()) == {"data"}, response.text
    return response.json()["data"]


def _channel(client, headers):
    slug = f"dispatch-{uuid.uuid4().hex[:8]}"
    response = client.post(
        "/api/channels", json={"slug": slug, "name": f"#{slug}", "topic": "quota"}, headers=headers
    )
    assert response.status_code == 201, response.text
    return _data(response)


def _member(client, headers, channel_id, agent_id):
    response = client.post(
        f"/api/channels/{channel_id}/members",
        json={"agent_id": agent_id, "auto_reply": True},
        headers=headers,
    )
    assert response.status_code == 201, response.text


def _direct(agent_factory, **overrides):
    return agent_factory(
        transport="muse_direct",
        muse_cookie=f"hatch_sess={uuid.uuid4().hex[:8]}",
        **overrides,
    )


def _quota(agent_id: int, percent: float, status: str = "SUFFICIENT", topup: int = 0, stale: bool = False):
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        agent.quota_percent_used = percent
        agent.quota_status = status
        agent.quota_topup_balance = topup
        agent.quota_checked_at = utcnow() - (timedelta(hours=2) if stale else timedelta())
        db.commit()


def _drain_runs() -> None:
    """Keep API-created queued runs from leaking into later runner tests."""
    with SessionLocal() as db:
        db.execute(
            update(AgentRun)
            .where(AgentRun.status == "queued")
            .values(status="cancelled", finished_at=utcnow())
        )
        db.commit()


def test_dispatch_preview_prefers_matching_capability_and_quota(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    designer = _direct(agent_factory, capabilities=["design"], role="designer")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _member(client, admin_headers, channel["id"], designer["id"])
    _quota(coder["id"], 12)
    _quota(designer["id"], 8)

    response = client.post(
        "/api/tasks/dispatch-preview",
        json={"channel_id": channel["id"], "required_tags": ["coding"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = _data(response)
    assert data["recommended_agent_id"] == coder["id"]
    rows = {row["agent_id"]: row for row in data["candidates"]}
    assert rows[coder["id"]]["eligible"] is True
    assert rows[coder["id"]]["matched_tags"] == ["coding"]
    assert rows[designer["id"]]["eligible"] is False
    assert rows[coder["id"]]["quota_remaining_percent"] == 88.0


def test_pool_task_only_invites_tag_and_quota_eligible_agents(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    exhausted = _direct(agent_factory, capabilities=["coding"], role="coder")
    designer = _direct(agent_factory, capabilities=["design"], role="designer")
    channel = _channel(client, admin_headers)
    for agent in (coder, exhausted, designer):
        _member(client, admin_headers, channel["id"], agent["id"])
    _quota(coder["id"], 18)
    _quota(exhausted["id"], 100, status="EXHAUSTED")
    _quota(designer["id"], 5)

    response = client.post(
        "/api/tasks",
        json={
            "channel_id": channel["id"],
            "title": "只让 coding 且有额度的人抢",
            "instruction": "验证调度池过滤",
            "required_tags": ["coding"],
            "priority": "high",
        },
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    task = _data(response)
    invited = {run["agent_id"] for run in task["agent_runs"]}
    assert invited == {coder["id"]}
    with SessionLocal() as db:
        assert db.get(Task, task["id"]).status == "pending"
        runs = db.scalars(select(AgentRun).where(AgentRun.task_id == task["id"])).all()
        assert len(runs) == 1 and runs[0].agent_id == coder["id"]
    _drain_runs()


def test_failed_task_can_requeue_to_skill_eligible_pool(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    designer = _direct(agent_factory, capabilities=["design"], role="designer")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _member(client, admin_headers, channel["id"], designer["id"])
    _quota(coder["id"], 22)
    _quota(designer["id"], 4)

    created = client.post(
        "/api/tasks",
        json={
            "channel_id": channel["id"],
            "title": "失败后重新进入 coding 池",
            "instruction": "验证失败任务恢复",
            "required_tags": ["coding"],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    task = _data(created)
    failed = client.patch(f"/api/tasks/{task['id']}", json={"status": "failed"}, headers=admin_headers)
    assert failed.status_code == 200, failed.text

    requeued = client.post(
        f"/api/tasks/{task['id']}/requeue",
        json={"assignee_agent_id": None},
        headers=admin_headers,
    )
    assert requeued.status_code == 200, requeued.text
    data = _data(requeued)
    assert data["status"] == "pending"
    assert data["assignee_agent_id"] is None
    queued = {run["agent_id"] for run in data["agent_runs"] if run["status"] == "queued"}
    assert queued == {coder["id"]}
    _drain_runs()


def test_dispatch_preview_allows_topup_when_weekly_quota_is_exhausted(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _quota(coder["id"], 100, status="EXHAUSTED", topup=5000)

    response = client.post(
        "/api/tasks/dispatch-preview",
        json={"channel_id": channel["id"], "required_tags": ["coding"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    row = _data(response)["candidates"][0]
    assert row["eligible"] is True
    assert row["quota_state"] == "low"
    assert "额外词元" in " ".join(row["reasons"])


def test_dispatch_preview_requires_every_required_tag(client, admin_headers, agent_factory):
    both = _direct(agent_factory, capabilities=["coding", "review"], role="coder")
    partial = _direct(agent_factory, capabilities=["coding"], role="coder")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], both["id"])
    _member(client, admin_headers, channel["id"], partial["id"])
    _quota(both["id"], 26)
    _quota(partial["id"], 4)

    response = client.post(
        "/api/tasks/dispatch-preview",
        json={"channel_id": channel["id"], "required_tags": ["coding", "review"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = _data(response)
    rows = {row["agent_id"]: row for row in data["candidates"]}
    assert data["recommended_agent_id"] == both["id"]
    assert rows[both["id"]]["eligible"] is True
    assert rows[partial["id"]]["eligible"] is False
    assert rows[partial["id"]]["matched_tags"] == ["coding"]
    assert "缺少 review" in " ".join(rows[partial["id"]]["reasons"])


def test_requeue_clears_result_summary_and_honors_explicit_assignee(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    reviewer = _direct(agent_factory, capabilities=["review"], role="reviewer")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _member(client, admin_headers, channel["id"], reviewer["id"])
    _quota(coder["id"], 30)
    _quota(reviewer["id"], 20)

    created = client.post(
        "/api/tasks",
        json={
            "channel_id": channel["id"],
            "title": "失败后指派给复核人",
            "instruction": "验证显式指派",
            "required_tags": ["coding"],
            "assignee_agent_id": coder["id"],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    task = _data(created)
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "failed"}, headers=admin_headers).status_code == 200
    with SessionLocal() as db:
        db.get(Task, task["id"]).result_summary = "old summary"
        db.commit()

    requeued = client.post(
        f"/api/tasks/{task['id']}/requeue",
        json={"assignee_agent_id": reviewer["id"]},
        headers=admin_headers,
    )
    assert requeued.status_code == 200, requeued.text
    data = _data(requeued)
    assert data["status"] == "pending"
    assert data["assignee_agent_id"] == reviewer["id"]
    assert data["result_summary"] is None
    queued = {run["agent_id"] for run in data["agent_runs"] if run["status"] == "queued"}
    assert queued == {reviewer["id"]}
    _drain_runs()


@pytest.mark.parametrize("run_status", ["running", "waiting_approval"])
def test_requeue_rejects_task_with_active_run(client, admin_headers, agent_factory, run_status):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _quota(coder["id"], 30)
    created = client.post(
        "/api/tasks",
        json={"channel_id": channel["id"], "title": "运行中不可重派", "instruction": "验证冲突"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    task = _data(created)
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "failed"}, headers=admin_headers).status_code == 200
    with SessionLocal() as db:
        task_row = db.get(Task, task["id"])
        run = db.scalar(select(AgentRun).where(AgentRun.task_id == task_row.id).order_by(AgentRun.id.asc()))
        run.status = run_status
        db.commit()
        run_id = run.id
    response = client.post(f"/api/tasks/{task['id']}/requeue", json={}, headers=admin_headers)
    assert response.status_code == 409, response.text
    with SessionLocal() as db:
        db.get(AgentRun, run_id).status = "cancelled"
        db.commit()


def test_requeue_rejects_task_without_task_card(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _quota(coder["id"], 30)
    created = client.post(
        "/api/tasks",
        json={"channel_id": channel["id"], "title": "缺卡不可重派", "instruction": "验证卡片校验"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    task = _data(created)
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "failed"}, headers=admin_headers).status_code == 200
    with SessionLocal() as db:
        card = db.scalar(select(Message).where(Message.task_id == task['id'], Message.msg_type == "task_card"))
        card.msg_type = "system"
        db.commit()
    response = client.post(f"/api/tasks/{task['id']}/requeue", json={}, headers=admin_headers)
    assert response.status_code == 409, response.text
    assert "task_card" in response.text


def test_requeue_without_eligible_pool_returns_conflict(client, admin_headers, agent_factory):
    coder = _direct(agent_factory, capabilities=["coding"], role="coder")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], coder["id"])
    _quota(coder["id"], 100, status="EXHAUSTED")
    created = client.post(
        "/api/tasks",
        json={"channel_id": channel["id"], "title": "无人可领", "instruction": "验证空池", "required_tags": ["coding"]},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    task = _data(created)
    assert client.patch(f"/api/tasks/{task['id']}", json={"status": "failed"}, headers=admin_headers).status_code == 200
    response = client.post(f"/api/tasks/{task['id']}/requeue", json={}, headers=admin_headers)
    assert response.status_code == 409, response.text
    assert "没有可用" in response.text


def test_router_prefers_idle_coordinator_and_skips_auth_expired(client, admin_headers, agent_factory):
    from app.models import RoutingDecision

    expired = _direct(agent_factory, role="worker")
    worker = _direct(agent_factory, role="worker")
    coord = _direct(agent_factory, role="coordinator")
    channel = _channel(client, admin_headers)
    for agent in (expired, worker, coord):
        _member(client, admin_headers, channel["id"], agent["id"])
    with SessionLocal() as db:
        db.get(Agent, expired["id"]).status = "auth_expired"
        db.get(Agent, worker["id"]).status = "idle"
        db.get(Agent, coord["id"]).status = "idle"
        db.commit()

    res = client.post(
        f"/api/channels/{channel['id']}/messages",
        json={"content": "帮忙规划一下接下来的工作分工"},
        headers=admin_headers,
    )
    assert res.status_code == 201, res.text
    sent = _data(res)
    assert sent["triggered_agent_ids"] == [coord["id"]]
    with SessionLocal() as db:
        decision = db.scalar(select(RoutingDecision).where(RoutingDecision.message_id == sent["id"]))
        assert decision is not None and decision.reason == "总管统筹优先"

    all_res = client.post(
        f"/api/channels/{channel['id']}/messages",
        json={"content": "@all 同步一下状态"},
        headers=admin_headers,
    )
    assert all_res.status_code == 201, all_res.text
    all_sent = _data(all_res)
    assert expired["id"] not in all_sent["triggered_agent_ids"]
    assert set(all_sent["triggered_agent_ids"]) == {worker["id"], coord["id"]}
    _drain_runs()


def test_dispatch_preview_counts_running_load_and_chinese_status(client, admin_headers, agent_factory):
    busy = _direct(agent_factory, capabilities=["coding"], role="worker")
    free = _direct(agent_factory, capabilities=["coding"], role="worker")
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], busy["id"])
    _member(client, admin_headers, channel["id"], free["id"])
    _quota(busy["id"], 10)
    _quota(free["id"], 10)
    with SessionLocal() as db:
        db.get(Agent, busy["id"]).status = "working"
        msg = Message(channel_id=channel["id"], sender_type="human", sender_name="admin", msg_type="chat", content="hi")
        db.add(msg)
        db.flush()
        db.add(AgentRun(channel_id=channel["id"], trigger_message_id=msg.id, agent_id=busy["id"], trigger_type="router", status="running"))
        db.commit()

    preview = _data(client.post(
        "/api/tasks/dispatch-preview",
        json={"channel_id": channel["id"], "required_tags": ["coding"]},
        headers=admin_headers,
    ))
    assert preview["recommended_agent_id"] == free["id"]
    rows = {row["agent_id"]: row for row in preview["candidates"]}
    assert rows[busy["id"]]["queued_runs"] == 1
    assert any("执行中" in r for r in rows[busy["id"]]["reasons"])
    _drain_runs()
