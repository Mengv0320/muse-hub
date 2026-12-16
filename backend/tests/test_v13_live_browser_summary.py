"""Batch 3.1 live-status browser summary sanitisation and truncation tests."""

import json
import time
import uuid

from app.core.db import SessionLocal
from app.models import AgentRunStep
from app.services import vm_screen_service
from app.services.live_status_service import _sanitize_browser_title, _sanitize_browser_url
from app.services.vm_screen_service import VmScreenSession
from tests.e2e_support import add_run, channel, data


def _handle(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _add_progress(run_id: int, detail: dict) -> None:
    with SessionLocal() as db:
        db.add(AgentRunStep(run_id=run_id, step_no=1, kind="progress", detail_json=json.dumps(detail)))
        db.commit()


def _live_item(client, headers, channel_id: int, run_id: int) -> dict:
    body = data(client.get(f"/api/channels/{channel_id}/live-status", headers=headers))
    return next(item for item in body["items"] if item["run_id"] == run_id)


def test_sanitize_browser_url_strips_query_fragment_and_userinfo():
    raw = "https://alice:s3cret@accounts.google.com:8443/oauth/consent?token=SECRET&state=1#frag"
    assert _sanitize_browser_url(raw) == "https://accounts.google.com:8443/oauth/consent"
    assert _sanitize_browser_url("http://example.com/a?b=1") == "http://example.com/a"
    assert _sanitize_browser_url("ftp://example.com/a") == ""
    assert _sanitize_browser_url("not a url") == ""
    assert _sanitize_browser_url(None) == ""


def test_sanitize_browser_url_truncates_and_title_strips_control_chars():
    assert len(_sanitize_browser_url("https://example.com/" + "a" * 300)) == 120
    cleaned = _sanitize_browser_title("登录页\n\t" + "x" * 200 + "\x00")
    assert len(cleaned) == 80
    assert "\n" not in cleaned and "\x00" not in cleaned
    assert _sanitize_browser_title(None) == ""


def test_live_status_uses_run_detail_and_never_leaks_query(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v13-live-url")
    agent = agent_factory(handle=_handle("v13-url"))
    run_id, _ = add_run(target["id"], agent["id"], status="running")
    _add_progress(run_id, {
        "current_url": "https://bob:pw@example.com:9443/step?token=SECRET#frag",
        "page_title": "工作台",
    })
    item = _live_item(client, admin_headers, target["id"], run_id)
    assert item["browser_url"] == "https://example.com:9443/step"
    assert item["browser_title"] == "工作台"
    assert "SECRET" not in json.dumps(item)


def test_live_status_clamps_long_url_and_title(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v13-live-long")
    agent = agent_factory(handle=_handle("v13-long"))
    run_id, _ = add_run(target["id"], agent["id"], status="running")
    _add_progress(run_id, {
        "current_url": "https://example.com/" + "a" * 300 + "?token=SECRET",
        "page_title": "标题" + "b" * 120,
    })
    item = _live_item(client, admin_headers, target["id"], run_id)
    assert len(item["browser_url"]) == 120
    assert len(item["browser_title"]) == 80
    assert item["browser_url"].startswith("https://example.com/")


def test_live_status_without_active_vm_returns_none(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v13-live-none")
    agent = agent_factory(handle=_handle("v13-none"))
    run_id, _ = add_run(target["id"], agent["id"], status="running")
    item = _live_item(client, admin_headers, target["id"], run_id)
    assert item["browser_url"] is None
    assert item["browser_title"] is None


def test_live_status_falls_back_to_active_vm_session(client, admin_headers, agent_factory):
    target = channel(client, admin_headers, name="v13-live-session")
    agent = agent_factory(handle=_handle("v13-session"))
    run_id, _ = add_run(target["id"], agent["id"], status="running")
    now = time.time()
    session = VmScreenSession(
        token=uuid.uuid4().hex, agent_id=agent["id"], handle=agent["handle"],
        task_id="task-live-1", current_url="https://example.com/inbox?token=SECRET",
        page_title="收件箱", created_at=now, last_seen_at=now,
    )
    vm_screen_service._by_agent[agent["id"]] = session
    try:
        item = _live_item(client, admin_headers, target["id"], run_id)
    finally:
        vm_screen_service._by_agent.pop(agent["id"], None)
    assert item["browser_url"] == "https://example.com/inbox"
    assert item["browser_title"] == "收件箱"
    assert "SECRET" not in json.dumps(item)
