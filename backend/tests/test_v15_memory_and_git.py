"""V1.5: fleet semantic memory search and workspace Git time machine."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import AppError, register_exception_handlers
from app.routes import fleet_memory
from app.services import fleet_memory_service, muse_direct_client, workspace_service
from app.services.muse_direct import memory_git
from app.services.muse_direct.errors import MuseDirectError


@pytest.fixture(scope="module")
def memory_app(client):
    """Mount only this router locally until main.py wires it in."""
    application = FastAPI()
    register_exception_handlers(application)
    application.include_router(fleet_memory.router)
    with TestClient(application) as test_client:
        yield test_client


def _direct_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie=f"hatch_sess={uuid.uuid4().hex}")


def _data(response):
    assert set(response.json()) == {"data"}, response.text
    return response.json()["data"]


def test_fleet_memory_search_isolates_failing_agent(memory_app, admin_headers, agent_factory, monkeypatch):
    good = _direct_agent(agent_factory)
    bad = _direct_agent(agent_factory)

    def fake_search(agent, query, limit=10):
        if agent.id == bad["id"]:
            raise MuseDirectError("该 Muse VM 已离线")
        return [{"id": "m1", "path": "MEMORY.md", "snippet": f"命中 {query}", "score": 0.91, "updated_at": None}]

    monkeypatch.setattr(fleet_memory_service.memory_git, "search_memory", fake_search)
    response = memory_app.get(
        "/api/fleet/memory/search", params={"q": "部署", "limit": 5}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = _data(response)
    rows = {row["agent_id"]: row for row in data["agents"]}
    assert data["query"] == "部署"
    assert rows[good["id"]]["error"] is None
    assert rows[good["id"]]["hits"][0]["snippet"] == "命中 部署"
    assert rows[bad["id"]]["hits"] == [] and rows[bad["id"]]["error"]


def test_memory_maintenance_requires_admin(memory_app, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    calls = []
    monkeypatch.setattr(fleet_memory_service.memory_git, "reindex_memory", lambda item: calls.append(item.id))
    monkeypatch.setattr(fleet_memory_service.memory_git, "consolidate_memory", lambda item: calls.append(item.id))
    for action in ("reindex", "consolidate"):
        response = memory_app.post(f"/api/agents/{agent['id']}/memory/{action}")
        assert response.status_code == 401, response.text
    assert calls == []


def test_memory_maintenance_invokes_gateway(memory_app, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    calls = []

    def fake_reindex(item):
        calls.append(("reindex", item.id))
        return {"reindexed": 3}

    def fake_consolidate(item):
        calls.append(("consolidate", item.id))
        return {"merged": 2}

    monkeypatch.setattr(fleet_memory_service.memory_git, "reindex_memory", fake_reindex)
    monkeypatch.setattr(fleet_memory_service.memory_git, "consolidate_memory", fake_consolidate)
    reindexed = memory_app.post(f"/api/agents/{agent['id']}/memory/reindex", headers=admin_headers)
    consolidated = memory_app.post(f"/api/agents/{agent['id']}/memory/consolidate", headers=admin_headers)
    assert reindexed.status_code == 200, reindexed.text
    assert _data(reindexed)["result"] == {"reindexed": 3}
    assert consolidated.status_code == 200, consolidated.text
    assert _data(consolidated)["result"] == {"merged": 2}
    assert calls == [("reindex", agent["id"]), ("consolidate", agent["id"])]


def test_git_show_file_rejects_traversal_and_bad_commit():
    agent = SimpleNamespace(id=1, handle="probe", muse_cookie_enc="enc", transport="muse_direct")
    for bad_path in ("../etc/passwd", "/etc/passwd", "notes.txt", ""):
        with pytest.raises(AppError) as caught:
            memory_git.git_show_file(agent, "abcdef", bad_path)
        assert caught.value.status_code == 400
    for bad_commit in ("", "HEAD", "abc", "abc123; rm -rf /", "../abcdef", "a" * 65):
        with pytest.raises(AppError) as caught:
            memory_git.git_show_file(agent, bad_commit, "SOUL.md")
        assert caught.value.status_code == 400


def test_workspace_history_list_and_preview(memory_app, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(
        fleet_memory_service.memory_git,
        "git_log",
        lambda item, path, limit: [{"commit": "abcdef1", "message": "调整灵魂", "author": "muse", "timestamp": None}],
    )
    monkeypatch.setattr(
        fleet_memory_service.memory_git, "git_show_file", lambda item, commit, path: "# 历史灵魂\n旧内容"
    )
    listed = memory_app.get(
        f"/api/agents/{agent['id']}/workspace-history",
        params={"file": "SOUL.md"}, headers=admin_headers,
    )
    assert listed.status_code == 200, listed.text
    assert _data(listed)["commits"][0]["commit"] == "abcdef1"
    preview = memory_app.get(
        f"/api/agents/{agent['id']}/workspace-history/abcdef1",
        params={"file": "SOUL.md"}, headers=admin_headers,
    )
    assert preview.status_code == 200, preview.text
    assert _data(preview)["content"] == "# 历史灵魂\n旧内容"
    rejected = memory_app.get(
        f"/api/agents/{agent['id']}/workspace-history",
        params={"file": "../etc/passwd"}, headers=admin_headers,
    )
    assert rejected.status_code == 400, rejected.text


def test_restore_backs_up_current_before_writing_history(memory_app, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    order = []
    monkeypatch.setattr(
        fleet_memory_service.memory_git,
        "git_show_file",
        lambda item, commit, path: "# 历史版本\nold soul",
    )
    monkeypatch.setattr(
        muse_direct_client, "read_workspace_file", lambda item, name: "# 当前版本\nnew soul"
    )

    def fake_backup(item, filename, existing):
        order.append(("backup", filename, existing))
        return "workspace/your_files/backups/SOUL.md.bak.md"

    def fake_write(db, item, files):
        order.append(("write", tuple(files), files["SOUL.md"]))
        return list(files)

    monkeypatch.setattr(workspace_service, "_backup_vm_file", fake_backup)
    monkeypatch.setattr(workspace_service, "write_workspace", fake_write)
    monkeypatch.setattr(fleet_memory_service.memory_git, "reindex_memory", lambda item: {"ok": True})
    response = memory_app.post(
        f"/api/agents/{agent['id']}/workspace-history/abcdef1/restore",
        json={"file": "SOUL.md"}, headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = _data(response)
    assert [step[0] for step in order] == ["backup", "write"]
    assert order[0][2] == "# 当前版本\nnew soul"
    assert order[1][2] == "# 历史版本\nold soul"
    assert data["backup_path"].endswith("SOUL.md.bak.md")
    assert data["reindexed"] is True


def test_restore_aborts_when_backup_fails(memory_app, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    writes = []
    monkeypatch.setattr(
        fleet_memory_service.memory_git, "git_show_file", lambda item, commit, path: "history"
    )
    monkeypatch.setattr(muse_direct_client, "read_workspace_file", lambda item, name: "current")
    monkeypatch.setattr(workspace_service, "_backup_vm_file", lambda item, name, existing: None)
    monkeypatch.setattr(
        workspace_service, "write_workspace", lambda db, item, files: writes.append(files) or list(files)
    )
    response = memory_app.post(
        f"/api/agents/{agent['id']}/workspace-history/abcdef1/restore",
        json={"file": "SOUL.md"}, headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "备份失败" in response.json()["detail"]
    assert writes == []


def test_restore_aborts_when_current_read_fails(memory_app, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    writes = []
    monkeypatch.setattr(
        fleet_memory_service.memory_git, "git_show_file", lambda item, commit, path: "history"
    )
    def fail_read(item, name):
        raise MuseDirectError("fs.raw failed")

    monkeypatch.setattr(muse_direct_client, "read_workspace_file", fail_read)
    monkeypatch.setattr(workspace_service, "_backup_vm_file", lambda item, name, existing: "backup")
    monkeypatch.setattr(
        workspace_service, "write_workspace", lambda db, item, files: writes.append(files) or list(files)
    )
    response = memory_app.post(
        f"/api/agents/{agent['id']}/workspace-history/abcdef1/restore",
        json={"file": "SOUL.md"}, headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "读取当前版本失败" in response.json()["detail"]
    assert writes == []
