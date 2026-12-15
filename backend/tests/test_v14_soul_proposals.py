"""V1.4: SOUL.md / AGENTS.md evolution proposals with CAS approval."""

import uuid

from sqlalchemy import text

from app.core.db import SessionLocal
from app.main import app
from app.routes import soul_proposals
from app.services import muse_direct_client


def _register_soul_routes(application) -> None:
    """Mount this router before the SPA fallback while main.py is not wired yet."""
    if any(getattr(route, "path", "") == "/api/soul-proposals" for route in application.routes):
        return
    start = len(application.router.routes)
    application.include_router(soul_proposals.router)
    added = application.router.routes[start:]
    del application.router.routes[start:]
    fallback = next(
        (
            index for index, route in enumerate(application.router.routes)
            if getattr(route, "path", "") == "/{full_path:path}"
        ),
        len(application.router.routes),
    )
    application.router.routes[fallback:fallback] = added


_register_soul_routes(app)

OLD_SOUL = "# 旧灵魂\n旧内容"
NEW_SOUL = "# 新灵魂\n新内容"


def _data(response):
    assert set(response.json()) == {"data"}, response.text
    return response.json()["data"]


def _agent_headers(agent):
    return {"Authorization": f"Bearer {agent['agent_token']}"}


def _submit(client, agent, **overrides):
    payload = {
        "target_file": "SOUL.md",
        "title": "把语气调得更冷静",
        "reason": "最近回复过于情绪化",
        "proposed_content": NEW_SOUL,
    }
    payload.update(overrides)
    return client.post(
        "/api/agent-bridge/soul-proposals", json=payload, headers=_agent_headers(agent)
    )


def _row(proposal_id):
    with SessionLocal() as db:
        result = db.execute(
            text("SELECT * FROM soul_proposals WHERE id = :id"), {"id": proposal_id}
        ).one()
        return dict(result._mapping)


def _direct_agent(agent_factory):
    return agent_factory(
        transport="muse_direct", muse_cookie=f"hatch_sess={uuid.uuid4().hex}"
    )


def test_agent_submit_builds_diff(client, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(
        muse_direct_client, "read_workspace_file", lambda _agent, _name: OLD_SOUL
    )
    response = _submit(client, agent)
    assert response.status_code == 201, response.text
    data = _data(response)
    assert data["status"] == "pending" and data["target_file"] == "SOUL.md"
    assert data["agent_id"] == agent["id"] and data["agent_handle"] == agent["handle"]
    assert "-旧内容" in data["diff_preview"] and "+新内容" in data["diff_preview"]
    assert 0 < len(data["diff_preview"]) <= 8000
    assert _row(data["id"])["status"] == "pending"


def test_invalid_target_file_is_rejected(client, agent_factory):
    agent = _direct_agent(agent_factory)
    for bad_target in ("../etc/passwd", "MEMORY.md"):
        response = _submit(client, agent, target_file=bad_target)
        assert response.status_code == 422, (bad_target, response.text)


def test_list_requires_admin(client):
    response = client.get("/api/soul-proposals")
    assert response.status_code == 401, response.text


def test_admin_approve_backs_up_then_writes_vm(client, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(
        muse_direct_client, "read_workspace_file", lambda _agent, _name: OLD_SOUL
    )
    created = _data(_submit(client, agent))
    calls = []

    def fake_read(_agent, name):
        calls.append(("read", name))
        return OLD_SOUL

    def fake_upload(_agent, name, data, subdir="your_files"):
        calls.append(("backup", name, data, subdir))
        return {"ok": True, "path": f"workspace/your_files/backups/{name}"}

    def fake_write(_agent, name, body):
        calls.append(("write", name, body))

    monkeypatch.setattr(muse_direct_client, "read_workspace_file", fake_read)
    monkeypatch.setattr(muse_direct_client, "upload_workspace_bytes", fake_upload)
    monkeypatch.setattr(muse_direct_client, "write_workspace_file", fake_write)
    response = client.post(
        f"/api/soul-proposals/{created['id']}/review",
        json={"action": "approve", "note": "同意"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert [call[0] for call in calls] == ["read", "backup", "write"]
    assert calls[1][3] == "your_files/backups" and calls[1][2] == OLD_SOUL.encode("utf-8")
    assert calls[2][1:] == ("SOUL.md", NEW_SOUL)
    approved = _row(created["id"])
    assert approved["status"] == "approved" and approved["reviewed_by"] == "admin"
    assert _data(response)["reviewed_at"]
    duplicate = client.post(
        f"/api/soul-proposals/{created['id']}/review",
        json={"action": "approve", "note": "再来一次"},
        headers=admin_headers,
    )
    assert duplicate.status_code == 409, duplicate.text


def test_admin_reject_never_touches_vm(client, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(
        muse_direct_client, "read_workspace_file", lambda _agent, _name: OLD_SOUL
    )
    created = _data(_submit(client, agent))

    def forbidden(*_args, **_kwargs):
        raise AssertionError("reject must not touch the VM")

    monkeypatch.setattr(muse_direct_client, "read_workspace_file", forbidden)
    monkeypatch.setattr(muse_direct_client, "upload_workspace_bytes", forbidden)
    monkeypatch.setattr(muse_direct_client, "write_workspace_file", forbidden)
    response = client.post(
        f"/api/soul-proposals/{created['id']}/review",
        json={"action": "reject", "note": "暂不修改"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    rejected = _row(created["id"])
    assert rejected["status"] == "rejected" and rejected["review_note"] == "暂不修改"
    assert rejected["reviewed_at"]


def test_failed_vm_write_restores_pending(client, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(
        muse_direct_client, "read_workspace_file", lambda _agent, _name: OLD_SOUL
    )
    created = _data(_submit(client, agent))
    monkeypatch.setattr(
        muse_direct_client, "upload_workspace_bytes",
        lambda _agent, name, _data, subdir="your_files": {"ok": True, "path": name},
    )

    def explode(_agent, _name, _body):
        raise RuntimeError("VM write exploded")

    monkeypatch.setattr(muse_direct_client, "write_workspace_file", explode)
    response = client.post(
        f"/api/soul-proposals/{created['id']}/review",
        json={"action": "approve", "note": "写入"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "写入人格文件失败" in response.json()["detail"]
    restored = _row(created["id"])
    assert restored["status"] == "pending"
    assert restored["reviewed_by"] is None and restored["reviewed_at"] is None
