"""Tests for VM files, browser clipboard passthrough and fleet preview aggregation."""

import contextlib
import threading
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.services import vm_media_ops_service
from app.services.muse_direct import vm_media_ops
from app.services.muse_direct.errors import MuseDirectError


class V15bFakeGateway:
    """Minimal gateway double that records every call."""

    def __init__(self, result=None, binary=b"", error=None):
        self.calls: list[tuple[str, dict]] = []
        self.result = result if result is not None else {}
        self.binary = binary
        self.error = error

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self.calls.append((method, {"path_params": path_params or {}, "body": body or {}, "query": query or {}}))
        if self.error:
            raise self.error
        return self.result

    def request(self, method, path_params=None, body=None, query=None, timeout=None):
        self.calls.append((method, {"path_params": path_params or {}, "body": body or {}, "query": query or {}}))
        if self.error:
            raise self.error
        return self.binary


@contextlib.contextmanager
def v15b_session(gateway):
    yield gateway


@pytest.fixture()
def v15b_app_client(client, admin_headers):
    """Mount only Subagent B's router on a local app against the shared test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    from app.routes import vm_media_ops as routes

    app.include_router(routes.router)
    with TestClient(app) as local_client:
        yield local_client


@pytest.fixture()
def v15b_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def _patch_gateway(monkeypatch, gateway):
    monkeypatch.setattr(vm_media_ops, "_session", lambda *_args, **_kwargs: v15b_session(gateway))


def test_v15b_stat_normal_and_traversal_rejected(monkeypatch):
    agent = type("Agent", (), {"id": 1, "muse_cookie_enc": "enc", "muse_proxy_url": None})()
    gateway = V15bFakeGateway(result={"kind": "file", "size": 42})
    _patch_gateway(monkeypatch, gateway)

    assert vm_media_ops.stat_vm_file(agent, "your_files/report.pdf") == {"kind": "file", "size": 42}
    assert gateway.calls[0][0] == "fs.stat"
    assert gateway.calls[0][1]["body"] == {"path": "your_files/report.pdf"}

    with pytest.raises(MuseDirectError):
        vm_media_ops.stat_vm_file(agent, "../etc/passwd")
    assert len(gateway.calls) == 1


def test_v15b_thumbnail_mime_and_traversal_guard(monkeypatch):
    agent = type("Agent", (), {"id": 1, "muse_cookie_enc": "enc", "muse_proxy_url": None})()
    gateway = V15bFakeGateway(binary=b"\x89PNG\r\n\x1a\nimage")
    _patch_gateway(monkeypatch, gateway)

    data, mime = vm_media_ops.get_vm_thumbnail(agent, "your_files/cover.png")
    assert data.startswith(b"\x89PNG")
    assert mime == "image/png"
    assert gateway.calls[0][1]["path_params"] == {"*path": "your_files/cover.png"}

    with pytest.raises(MuseDirectError):
        vm_media_ops.get_vm_thumbnail(agent, "../../secret.png")
    assert len(gateway.calls) == 1


def test_v15b_thumbnail_endpoint_headers_and_path_guard(v15b_app_client, v15b_agent, admin_headers, monkeypatch):
    gateway = V15bFakeGateway(binary=b"\xff\xd8\xffjpeg")
    _patch_gateway(monkeypatch, gateway)
    url = f"/api/agents/{v15b_agent['id']}/vm-files/thumbnail"

    response = v15b_app_client.get(url, params={"path": "your_files/cover.jpg"}, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "private, max-age=300"
    assert response.headers["x-content-type-options"] == "nosniff"

    blocked = v15b_app_client.get(url, params={"path": "../../etc/passwd"}, headers=admin_headers)
    assert blocked.status_code == 400
    assert len(gateway.calls) == 1


def test_v15b_paste_rejects_text_over_16kb(v15b_app_client, v15b_agent, admin_headers):
    response = v15b_app_client.post(
        f"/api/agents/{v15b_agent['id']}/vm-screen/clipboard/paste",
        json={"task_id": "task-1", "text": "x" * 16385},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert "16384" in response.json()["detail"]


def test_v15b_paste_forwards_operation_and_takeover(v15b_app_client, v15b_agent, admin_headers, monkeypatch):
    gateway = V15bFakeGateway(result={"ok": True})
    _patch_gateway(monkeypatch, gateway)

    response = v15b_app_client.post(
        f"/api/agents/{v15b_agent['id']}/vm-screen/clipboard/paste",
        json={"task_id": "task-9", "text": "你好 Muse", "takeover_id": "takeover-9"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["ok"] is True
    uuid.UUID(data["operation_id"])

    method, call = gateway.calls[0]
    assert method == "browser_task.clipboard.paste"
    assert call["path_params"] == {"task_id": "task-9"}
    assert call["body"]["expected_takeover_id"] == "takeover-9"
    assert call["body"]["text"] == "你好 Muse"
    assert call["body"]["operation_id"] == data["operation_id"]


def test_v15b_copy_returns_clipboard_text(v15b_app_client, v15b_agent, admin_headers, monkeypatch):
    gateway = V15bFakeGateway(result={"outcome": "copied", "text": "来自 Muse 的文本"})
    _patch_gateway(monkeypatch, gateway)

    response = v15b_app_client.post(
        f"/api/agents/{v15b_agent['id']}/vm-screen/clipboard/copy",
        json={"task_id": "task-9", "takeover_id": "takeover-9"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"outcome": "copied", "text": "来自 Muse 的文本"}
    method, call = gateway.calls[0]
    assert method == "browser_task.clipboard.copy"
    assert call["body"]["expected_takeover_id"] == "takeover-9"


def test_v15b_vm_previews_aggregate_concurrently(v15b_app_client, agent_factory, admin_headers, monkeypatch):
    first = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=first")
    second = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=second")
    barrier = threading.Barrier(2)

    def fake_meta(agent):
        if agent.id not in (first["id"], second["id"]):
            return []
        barrier.wait(timeout=3)
        return [{
            "browser_task_id": f"task-{agent.id}",
            "domain": "example.com",
            "page_title": "Example",
            "preview_sha256": "a" * 16,
            "step_count": 3,
            "display_status": "运行中",
        }]

    monkeypatch.setattr(vm_media_ops, "get_computer_preview_meta", fake_meta)
    monkeypatch.setattr(
        vm_media_ops_service,
        "_direct_agents",
        lambda _db: [SimpleNamespace(id=first["id"], handle=first["handle"]), SimpleNamespace(id=second["id"], handle=second["handle"])],
    )
    response = v15b_app_client.get("/api/fleet/vm-previews", headers=admin_headers)
    assert response.status_code == 200, response.text
    items = response.json()["data"]["items"]
    by_agent = {item["agent_id"]: item for item in items}
    assert set(by_agent) >= {first["id"], second["id"]}
    assert by_agent[first["id"]]["preview_url"].startswith(
        f"/api/agents/{first['id']}/vm-preview/task-{first['id']}/"
    )
    assert "ticket=" in by_agent[first["id"]]["preview_url"]
    assert response.json()["data"]["failed"] == []


def test_v15b_gallery_aggregates_and_builds_media_urls(v15b_app_client, agent_factory, admin_headers, monkeypatch):
    first = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=gallery-first")
    second = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=gallery-second")

    def fake_library(agent, limit=40, query=None):
        return [{
            "name": f"{agent.handle}.png",
            "path": f"your_files/{agent.handle}.png",
            "size": 12,
            "kind": "image",
            "modified_at": "2026-01-01T00:00:00Z",
        }]

    monkeypatch.setattr(vm_media_ops, "list_vm_library", fake_library)
    monkeypatch.setattr(
        vm_media_ops_service,
        "_direct_agents",
        lambda _db: [SimpleNamespace(id=first["id"], handle=first["handle"]), SimpleNamespace(id=second["id"], handle=second["handle"])],
    )
    response = v15b_app_client.get("/api/fleet/gallery", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["failed"] == []
    assert {item["agent_id"] for item in data["items"]} == {first["id"], second["id"]}
    for item in data["items"]:
        assert item["thumbnail_url"].startswith(f"/api/agents/{item['agent_id']}/vm-files/thumbnail?path=")
        assert "ticket=" in item["thumbnail_url"]
        assert item["download_url"].startswith(f"/api/agents/{item['agent_id']}/vm-files/download?path=")


def test_v15b_library_uses_media_preset_and_relative_paths(monkeypatch):
    agent = type("Agent", (), {"id": 1, "muse_cookie_enc": "enc", "muse_proxy_url": None})()
    gateway = V15bFakeGateway(result={"entries": [{
        "name": "a.webp",
        "path": "/workspace/your_files/a.webp",
        "size": 9,
        "modified_ms": 1767225600000,
        "media": {"kind": "image"},
    }]})
    _patch_gateway(monkeypatch, gateway)

    rows = vm_media_ops.list_vm_library(agent, limit=5, query=None)
    assert gateway.calls[0][1]["body"] == {"preset": "media", "limit": 5}
    assert rows == [{
        "name": "a.webp",
        "path": "workspace/your_files/a.webp",
        "size": 9,
        "kind": "image",
        "modified_at": "2026-01-01T00:00:00+00:00",
    }]

    vm_media_ops.list_vm_library(agent, limit=5, query="a")
    assert gateway.calls[1][0] == "fs.search"
    assert gateway.calls[1][1]["body"] == {"path": ".", "name": {"contains": "a"}, "limit": 5}


def test_v15b_preview_rejects_invalid_sha256(v15b_app_client, v15b_agent, admin_headers):
    response = v15b_app_client.get(
        f"/api/agents/{v15b_agent['id']}/vm-preview/task-1/not-a-hash",
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert "哈希" in response.json()["detail"]
