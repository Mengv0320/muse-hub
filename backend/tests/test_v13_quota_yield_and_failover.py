"""Batch 4.3 low-quota yield and auth-expired task failover coverage."""

import uuid

import pytest
from sqlalchemy import inspect, select, update

from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import Agent, AgentRun, Task, TaskEvent, User, utcnow
from app.services.dispatch_service import _quota_assessment


def _data(response):
    assert set(response.json()) == {"data"}, response.text
    return response.json()["data"]


def _set_threshold(client, headers, value):
    response = client.put("/api/settings", json={"quota_yield_threshold": value}, headers=headers)
    assert response.status_code == 200, response.text
    assert _data(response)["quota_yield_threshold"] == value


def _channel(client, headers):
    slug = f"yield-{uuid.uuid4().hex[:8]}"
    response = client.post("/api/channels", json={"slug": slug, "name": f"#{slug}"}, headers=headers)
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


def _quota(agent_id: int, used: float, status: str = "SUFFICIENT", topup: int = 0) -> None:
    with SessionLocal() as db:
        agent = db.get(Agent, agent_id)
        agent.quota_percent_used = used
        agent.quota_status = status
        agent.quota_topup_balance = topup
        agent.quota_checked_at = utcnow()
        db.commit()


def _create_task(client, headers, channel_id, agent_id=None):
    payload = {
        "channel_id": channel_id,
        "title": f"任务-{uuid.uuid4().hex[:6]}",
        "instruction": "处理待办任务",
        "assignee_agent_id": agent_id,
        "priority": "normal",
    }
    response = client.post("/api/tasks", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return _data(response)


def _failover(client, headers, agent_id):
    response = client.post(f"/api/agents/{agent_id}/failover-tasks", headers=headers)
    assert response.status_code == 200, response.text
    return _data(response)


def _preview(client, headers, channel_id):
    response = client.post(
        "/api/tasks/dispatch-preview",
        json={"channel_id": channel_id, "required_tags": []},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return _data(response)


def _drain_runs():
    with SessionLocal() as db:
        db.execute(
            update(AgentRun).where(AgentRun.status == "queued").values(status="cancelled", finished_at=utcnow())
        )
        db.commit()


def _agent_for_unit():
    return Agent(
        handle=f"unit-{uuid.uuid4().hex[:8]}",
        display_name="额度单元",
        transport="muse_direct",
        status="idle",
        token_hash=uuid.uuid4().hex,
        quota_percent_used=90.0,
        quota_status="SUFFICIENT",
        quota_topup_balance=0,
        quota_checked_at=utcnow(),
    )


def test_quota_assessment_applies_eighteen_point_penalty_and_reason():
    agent = _agent_for_unit()
    baseline = _quota_assessment(agent, 0)
    penalized = _quota_assessment(agent, 15)
    assert baseline["eligible"] is True and penalized["eligible"] is True
    assert round(baseline["score"] - penalized["score"], 1) == 18.0
    assert "低于让行阈值，优先让给高额度成员" in penalized["reasons"]
    assert "reasons" not in baseline


def test_quota_assessment_keeps_topup_agents_unpenalized():
    agent = _agent_for_unit()
    agent.quota_topup_balance = 5
    result = _quota_assessment(agent, 15)
    assert result["eligible"] is True
    assert "reasons" not in result


def test_threshold_setting_roundtrip_and_range_validation(client, admin_headers):
    original = _data(client.get("/api/settings", headers=admin_headers))["quota_yield_threshold"]
    try:
        _set_threshold(client, admin_headers, 0)
        _set_threshold(client, admin_headers, 50)
        assert client.put("/api/settings", json={"quota_yield_threshold": 51}, headers=admin_headers).status_code == 422
        assert client.put("/api/settings", json={"quota_yield_threshold": -1}, headers=admin_headers).status_code == 422
    finally:
        _set_threshold(client, admin_headers, original)


def test_dispatch_preview_penalizes_low_quota_and_prefers_peer(client, admin_headers, agent_factory):
    low = _direct(agent_factory)
    peer = _direct(agent_factory)
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], low["id"])
    _member(client, admin_headers, channel["id"], peer["id"])
    _quota(low["id"], 90)
    _quota(peer["id"], 40)
    _set_threshold(client, admin_headers, 15)
    penalized = _preview(client, admin_headers, channel["id"])
    rows = {row["agent_id"]: row for row in penalized["candidates"]}
    assert penalized["recommended_agent_id"] == peer["id"]
    assert rows[low["id"]]["eligible"] is True
    assert "低于让行阈值，优先让给高额度成员" in rows[low["id"]]["reasons"]
    _set_threshold(client, admin_headers, 0)
    plain_preview = _preview(client, admin_headers, channel["id"])
    plain = {row["agent_id"]: row for row in plain_preview["candidates"]}
    assert round(plain[low["id"]]["score"] - rows[low["id"]]["score"], 1) == 18.0
    assert "低于让行阈值，优先让给高额度成员" not in plain[low["id"]]["reasons"]


def test_dispatch_preview_falls_back_when_no_higher_quota_peer(client, admin_headers, agent_factory):
    low = _direct(agent_factory)
    peer = _direct(agent_factory)
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], low["id"])
    _member(client, admin_headers, channel["id"], peer["id"])
    _quota(low["id"], 90)
    _quota(peer["id"], 100, status="EXHAUSTED")
    _set_threshold(client, admin_headers, 15)
    preview = _preview(client, admin_headers, channel["id"])
    rows = {row["agent_id"]: row for row in preview["candidates"]}
    assert preview["recommended_agent_id"] == low["id"]
    assert rows[low["id"]]["eligible"] is True
    assert rows[peer["id"]]["eligible"] is False


def test_failover_reassigns_only_pending_tasks(client, admin_headers, agent_factory):
    failed = _direct(agent_factory)
    replacement = _direct(agent_factory)
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], failed["id"])
    _member(client, admin_headers, channel["id"], replacement["id"])
    _quota(failed["id"], 100, status="EXHAUSTED")
    _quota(replacement["id"], 20)
    pending = _create_task(client, admin_headers, channel["id"], failed["id"])
    running = _create_task(client, admin_headers, channel["id"], failed["id"])
    started = client.patch(f"/api/tasks/{running['id']}", json={"status": "running"}, headers=admin_headers)
    assert started.status_code == 200, started.text
    try:
        result = _failover(client, admin_headers, failed["id"])
        assert result["reassigned_count"] == 1
        assert result["skipped_count"] == 0
        assert result["task_ids"] == [pending["id"]]
        with SessionLocal() as db:
            assert db.get(Task, pending["id"]).assignee_agent_id == replacement["id"]
            assert db.get(Task, running["id"]).assignee_agent_id == failed["id"]
            events = db.scalars(select(TaskEvent).where(TaskEvent.task_id == pending["id"])).all()
            assert any(event.event_type == "failover_reassigned" for event in events)
    finally:
        _drain_runs()


def test_failover_skips_dependency_blocked_task_until_dependency_done(client, admin_headers, agent_factory):
    failed = _direct(agent_factory)
    replacement = _direct(agent_factory)
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], failed["id"])
    _member(client, admin_headers, channel["id"], replacement["id"])
    _quota(failed["id"], 100, status="EXHAUSTED")
    _quota(replacement["id"], 20)
    with SessionLocal() as db:
        columns = {column["name"] for column in inspect(db.get_bind()).get_columns("tasks")}
    if "depends_on_task_id" not in columns:
        pytest.skip("Task.depends_on_task_id 尚未由 Batch 4.1 落地")
    predecessor = _create_task(client, admin_headers, channel["id"])
    blocked = _create_task(client, admin_headers, channel["id"], failed["id"])
    with SessionLocal() as db:
        db.get(Task, blocked["id"]).depends_on_task_id = predecessor["id"]
        db.commit()
    try:
        first = _failover(client, admin_headers, failed["id"])
        assert first["reassigned_count"] == 0 and first["skipped_count"] == 1
        client.patch(f"/api/tasks/{predecessor['id']}", json={"status": "running"}, headers=admin_headers)
        client.patch(f"/api/tasks/{predecessor['id']}", json={"status": "done"}, headers=admin_headers)
        second = _failover(client, admin_headers, failed["id"])
        assert second["reassigned_count"] == 1 and second["skipped_count"] == 0
        assert second["task_ids"] == [blocked["id"]]
    finally:
        _drain_runs()


def test_failover_skips_when_no_peer_available(client, admin_headers, agent_factory):
    failed = _direct(agent_factory)
    channel = _channel(client, admin_headers)
    _member(client, admin_headers, channel["id"], failed["id"])
    _quota(failed["id"], 100, status="EXHAUSTED")
    task = _create_task(client, admin_headers, channel["id"], failed["id"])
    try:
        result = _failover(client, admin_headers, failed["id"])
        assert result["reassigned_count"] == 0 and result["skipped_count"] == 1
        with SessionLocal() as db:
            assert db.get(Task, task["id"]).assignee_agent_id == failed["id"]
    finally:
        _drain_runs()


def test_failover_requires_admin(client, admin_headers):
    assert client.post("/api/agents/1/failover-tasks").status_code == 401
    username = f"member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-password"), role="member"))
        db.commit()
    login = client.post("/api/auth/login", json={"username": username, "password": "member-password"})
    headers = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
    assert client.post("/api/agents/1/failover-tasks", headers=headers).status_code == 403
