"""Regression: waiting-approval runs must not show a stale progress step."""

import json
import uuid

from app.core.db import SessionLocal
from app.models import AgentRunStep
from tests.e2e_support import add_run, channel, data


def _handle(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _live_item(client, headers, channel_id: int, run_id: int) -> dict:
    body = data(client.get(f"/api/channels/{channel_id}/live-status", headers=headers))
    return next(item for item in body["items"] if item["run_id"] == run_id)


def test_waiting_approval_live_status_hides_stale_progress_step(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v22-live-approval")
    agent = agent_factory(handle=_handle("v22-approval"))
    run_id, _ = add_run(target["id"], agent["id"], status="waiting_approval")
    with SessionLocal() as db:
        db.add(AgentRunStep(
            run_id=run_id, step_no=1, kind="progress",
            detail_json=json.dumps({"progress": 80, "current_step": "正在发布回复"}),
        ))
        db.commit()

    item = _live_item(client, admin_headers, target["id"], run_id)
    assert item["current_step"] == "等待人工审批"
    assert item["stalled"] is False


def test_waiting_approval_live_status_reports_approval_without_progress(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v22-live-approval-empty")
    agent = agent_factory(handle=_handle("v22-approval-empty"))
    run_id, _ = add_run(target["id"], agent["id"], status="waiting_approval")

    item = _live_item(client, admin_headers, target["id"], run_id)
    assert item["current_step"] == "等待人工审批"
    assert item["stalled"] is False
