"""v2.7 task checkpoint: long tasks survive failure and requeue."""

import uuid

from sqlalchemy import select

from app.core.db import SessionLocal
from app.models import Task
from app.services.muse_direct_runtime.prompting import _task_prompt


def _channel(client, headers):
    slug = f"ckpt-{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/channels", json={"slug": slug, "name": slug, "topic": "checkpoint"}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _create_task(client, headers, channel_id, assignee_agent_id=None):
    payload = {
        "channel_id": channel_id, "title": "长任务续跑",
        "instruction": "先做大纲，再逐节写长文。", "required_tags": [],
    }
    if assignee_agent_id is not None:
        payload["assignee_agent_id"] = assignee_agent_id
    response = client.post("/api/tasks", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_checkpoint_is_persisted_and_returned(client, admin_headers):
    task = _create_task(client, admin_headers, _channel(client, admin_headers)["id"])
    saved = client.post(
        f"/api/tasks/{task['id']}/checkpoint", headers=admin_headers,
        json={"summary": "已完成第 1-3 节，从第 4 节继续。", "progress": 60, "current_step": "写第4节"},
    )
    assert saved.status_code == 200, saved.text
    data = saved.json()["data"]
    assert data["checkpoint"]["summary"] == "已完成第 1-3 节，从第 4 节继续。"
    assert data["progress"] == 60
    assert data["current_step"] == "写第4节"


def test_checkpoint_survives_requeue_and_enters_task_prompt(client, admin_headers, agent_factory):
    agent = agent_factory()
    channel = _channel(client, admin_headers)
    added = client.post(
        f"/api/channels/{channel['id']}/members", headers=admin_headers,
        json={"agent_id": agent["id"], "auto_reply": True},
    )
    assert added.status_code == 201, added.text
    task = _create_task(client, admin_headers, channel["id"], agent["id"])
    client.post(
        f"/api/tasks/{task['id']}/checkpoint", headers=admin_headers,
        json={"summary": "已完成第 1-3 节，从第 4 节继续。"},
    )
    failed = client.patch(f"/api/tasks/{task['id']}", headers=admin_headers, json={"status": "failed"})
    assert failed.status_code == 200, failed.text
    requeued = client.post(
        f"/api/tasks/{task['id']}/requeue", headers=admin_headers,
        json={"assignee_agent_id": agent["id"]},
    )
    assert requeued.status_code == 200, requeued.text
    assert requeued.json()["data"]["attempt_count"] == 1

    with SessionLocal() as db:
        row = db.scalar(select(Task).where(Task.id == task["id"]))
        assert "已完成第 1-3 节" in _task_prompt(row)


def test_checkpoint_rejects_terminal_task(client, admin_headers):
    task = _create_task(client, admin_headers, _channel(client, admin_headers)["id"])
    client.patch(f"/api/tasks/{task['id']}", headers=admin_headers, json={"status": "cancelled"})
    response = client.post(
        f"/api/tasks/{task['id']}/checkpoint", headers=admin_headers,
        json={"summary": "不该保存"},
    )
    assert response.status_code == 409, response.text
