"""Tests for the v1.6 artifact wall, gallery forwarding and Space sharing endpoints."""

import contextlib
import json
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.models import Message
from app.routes import artifacts_spaces
from app.services import artifacts_spaces_service
from app.services.muse_direct import artifacts_spaces as gateway_artifacts
from app.services.muse_direct.artifacts_spaces import _edges

_EDGES = {
    "total_count": 2,
    "edges": [
        {
            "cursor": "cursor-a",
            "node": {
                "id": "art_1",
                "title": "海报设计",
                "kind": "image",
                "updated_at": "2026-12-01T10:00:00Z",
                "pinned": True,
                "share_url": "https://muse.example/art/1",
                "preview_url": "https://muse.example/art/1.png",
            },
        },
        {"cursor": "cursor-b", "node": {"artifact_ref": "art_2", "name": "季度汇报", "type": "slides"}},
    ],
}


@pytest.fixture()
def artifacts_client():
    """Mount only the artifacts/spaces router on a local app backed by the test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(artifacts_spaces.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=artifacts-cookie")


@pytest.fixture()
def member_headers(client):
    """Create a member account and return its bearer headers."""
    from app.core.security import hash_password
    from app.models import User

    username = f"artifacts-member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-test-password"), role="member"))
        db.commit()
    response = client.post("/api/auth/login", json={"username": username, "password": "member-test-password"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


class _FakeGateway:
    """Record gateway calls and answer with canned payloads, never touching the network."""

    def __init__(self):
        self.calls = []
        self.responses = {}

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "path_params": path_params, "body": body})
        return self.responses.get(route, {"ok": True})


@pytest.fixture()
def fake_gateway(monkeypatch):
    """Replace the Muse transport session with an in-memory gateway."""
    gateway = _FakeGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(gateway_artifacts, "_session", fake_session)
    return gateway


def test_edges_helper_accepts_plain_lists_and_node_wrappers():
    nodes = _edges({"data": [{"node": {"id": "1"}}, {"id": "2"}]})
    assert [node["id"] for node in nodes] == ["1", "2"]
    assert _edges(None) == []


def test_artifacts_list_parses_edges_for_one_agent(artifacts_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["artifacts.list"] = _EDGES
    response = artifacts_client.get(
        f"/api/fleet/artifacts?agent_id={direct_agent['id']}&limit=10", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["count"] == 2 and data["failed"] == []
    first, second = data["items"]
    assert first["artifact_ref"] == "art_1" and first["title"] == "海报设计" and first["pinned"] is True
    assert first["agent_id"] == direct_agent["id"] and first["handle"] == direct_agent["handle"]
    assert second["artifact_ref"] == "art_2" and second["kind"] == "slides"

    limited = artifacts_client.get(
        f"/api/fleet/artifacts?agent_id={direct_agent['id']}&limit=1", headers=admin_headers
    )
    assert limited.json()["data"]["count"] == 1


def test_artifacts_prefer_display_name_and_ms_stamps(artifacts_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["artifacts.list"] = {
        "edges": [
            {"node": {"artifact_ref": "art_ms", "display_name": "原生海报", "type": "image", "updated_at_ms": 1700000000000}},
            {"node": {"artifact_ref": "art_act", "name": "旧名字", "last_activity_at_ms": 1700003600000}},
        ]
    }
    response = artifacts_client.get(
        f"/api/fleet/artifacts?agent_id={direct_agent['id']}&limit=10", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    rows = {item["artifact_ref"]: item for item in response.json()["data"]["items"]}
    assert rows["art_ms"]["title"] == "原生海报"
    assert rows["art_ms"]["updated_at"] == "2023-11-14T22:13:20Z"
    assert rows["art_act"]["updated_at"] == "2023-11-14T23:13:20Z"


def test_normalize_space_reads_shared_and_preview_fields():
    from app.services.muse_direct.fleet_control import _normalize_space

    row = _normalize_space(
        {
            "name": "team-space",
            "construction_status": "ready",
            "is_shared": True,
            "preview_image": {"preview_card_url": "https://muse.example/card.png", "icon_url": "x"},
        }
    )
    assert row["slug"] == "team-space"
    assert row["is_shared"] is True
    assert row["construction_status"] == "ready"
    assert row["preview_card_url"] == "https://muse.example/card.png"


def test_artifacts_list_isolates_offline_agent(
    artifacts_client, direct_agent, agent_factory, admin_headers, monkeypatch
):
    offline = agent_factory(
        handle=f"offline-{uuid.uuid4().hex[:6]}", transport="muse_direct", muse_cookie="hatch_sess=offline"
    )
    gateway = _FakeGateway()
    gateway.responses["artifacts.list"] = _EDGES

    @contextlib.contextmanager
    def flaky_session(agent, **_kwargs):
        if agent.handle == offline["handle"]:
            raise RuntimeError("连接超时")
        yield gateway

    monkeypatch.setattr(gateway_artifacts, "_session", flaky_session)
    response = artifacts_client.get("/api/fleet/artifacts", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert any(row["handle"] == offline["handle"] for row in data["failed"])
    assert data["count"] >= 2


def test_pin_and_share_send_artifact_ref_in_body(artifacts_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["artifacts.share"] = {"share_url": "https://muse.example/s/abc"}
    base = f"/api/agents/{direct_agent['id']}/artifacts"
    pinned = artifacts_client.post(
        f"{base}/pin", json={"artifact_ref": "art_1", "pinned": True}, headers=admin_headers
    )
    assert pinned.status_code == 200, pinned.text
    assert pinned.json()["data"]["pinned"] is True
    assert fake_gateway.calls[-1] == {
        "route": "artifacts.pin",
        "path_params": None,
        "body": {"artifact_ref": "art_1", "pinned": True},
    }

    shared = artifacts_client.post(f"{base}/share", json={"artifact_ref": "art_1"}, headers=admin_headers)
    assert shared.status_code == 200, shared.text
    assert shared.json()["data"]["share_url"] == "https://muse.example/s/abc"
    assert fake_gateway.calls[-1]["body"] == {"artifact_ref": "art_1"}

    removed = artifacts_client.post(f"{base}/remove", json={"artifact_ref": "art_1"}, headers=admin_headers)
    assert removed.status_code == 200, removed.text
    assert fake_gateway.calls[-1] == {
        "route": "artifacts.remove",
        "path_params": None,
        "body": {"artifact_ref": "art_1"},
    }


def test_artifact_input_validation(artifacts_client, direct_agent, admin_headers, fake_gateway):
    base = f"/api/agents/{direct_agent['id']}/artifacts"
    assert artifacts_client.post(f"{base}/pin", json={"pinned": True}, headers=admin_headers).status_code == 422
    bad = artifacts_client.post(f"{base}/share", json={"artifact_ref": "art\u0001"}, headers=admin_headers)
    assert bad.status_code == 400 and "标识" in bad.json()["detail"]
    assert fake_gateway.calls == []


def test_rename_space_keeps_slug_in_body(artifacts_client, direct_agent, admin_headers, fake_gateway):
    response = artifacts_client.post(
        f"/api/agents/{direct_agent['id']}/spaces/team-space/rename",
        json={"name": "新空间名称"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["name"] == "新空间名称"
    call = fake_gateway.calls[-1]
    assert call["route"] == "spaces.rename"
    assert call["path_params"] is None
    assert call["body"] == {"slug": "team-space", "name": "新空间名称"}


def test_delete_space_uses_path_params(artifacts_client, direct_agent, admin_headers, fake_gateway):
    response = artifacts_client.delete(f"/api/agents/{direct_agent['id']}/spaces/team-space", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["deleted"] is True
    call = fake_gateway.calls[-1]
    assert call["route"] == "spaces.delete"
    assert call["path_params"] == {"slug": "team-space"}
    assert call["body"] is None


def test_space_share_settings_use_path_params(artifacts_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["spaces.share.settings"] = {"visibility": "public", "audience": []}
    response = artifacts_client.get(
        f"/api/agents/{direct_agent['id']}/spaces/team-space/share-settings", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["settings"]["visibility"] == "public"
    call = fake_gateway.calls[-1]
    assert call["route"] == "spaces.share.settings"
    assert call["path_params"] == {"slug": "team-space"}


def test_share_space_puts_slug_in_path_and_settings_in_body(
    artifacts_client, direct_agent, admin_headers, fake_gateway
):
    response = artifacts_client.post(
        f"/api/agents/{direct_agent['id']}/spaces/team-space/share",
        json={"visibility": "link", "password": "secret"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = fake_gateway.calls[-1]
    assert call["route"] == "spaces.share"
    assert call["path_params"] == {"slug": "team-space"}
    assert call["body"] == {"visibility": "link", "password": "secret"}


def test_space_slug_and_share_payload_validation(artifacts_client, direct_agent, admin_headers, fake_gateway):
    base = f"/api/agents/{direct_agent['id']}/spaces"
    for slug in ("bad slug", "a" * 121, "空格"):
        response = artifacts_client.delete(f"{base}/{slug}", headers=admin_headers)
        assert response.status_code == 400, (slug, response.text)
    oversized = artifacts_client.post(
        f"{base}/team-space/share", json={f"k{index}": index for index in range(31)}, headers=admin_headers
    )
    assert oversized.status_code == 400
    assert fake_gateway.calls == []


def test_gallery_forward_posts_message_with_attachment(
    artifacts_client, client, direct_agent, admin_headers, monkeypatch
):
    channel = client.post(
        "/api/channels",
        json={"slug": f"gallery-{uuid.uuid4().hex[:8]}", "name": "画廊频道"},
        headers=admin_headers,
    )
    assert channel.status_code == 201, channel.text
    channel_id = channel.json()["data"]["id"]
    downloaded = {}

    def fake_download(agent, path, **_kwargs):
        downloaded.update(agent_id=agent.id, path=path)
        return b"\x89PNG\r\n\x1a\n" + b"0" * 64

    monkeypatch.setattr(artifacts_spaces_service, "download_vm_file", fake_download)
    response = artifacts_client.post(
        "/api/fleet/gallery/forward",
        json={
            "agent_id": direct_agent["id"],
            "channel_id": channel_id,
            "path": "your_files/poster.png",
            "caption": "来自画廊",
        },
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert downloaded == {"agent_id": direct_agent["id"], "path": "your_files/poster.png"}
    assert data["filename"] == "poster.png" and data["channel_id"] == channel_id
    assert data["file_id"].endswith(".png")

    with SessionLocal() as db:
        message = db.get(Message, data["message_id"])
        assert message is not None
        assert message.content.startswith("转发作品：poster.png")
        meta = json.loads(message.meta_json)
        assert meta["forwarded_from"] == {
            "agent_id": direct_agent["id"],
            "handle": direct_agent["handle"],
            "path": "your_files/poster.png",
        }
        assert meta["attachments"][0]["file_id"] == data["file_id"]


def test_gallery_forward_rejects_unsafe_paths(artifacts_client, client, direct_agent, admin_headers, monkeypatch):
    channel = client.post(
        "/api/channels",
        json={"slug": f"gallery-bad-{uuid.uuid4().hex[:8]}", "name": "画廊校验"},
        headers=admin_headers,
    )
    channel_id = channel.json()["data"]["id"]
    monkeypatch.setattr(
        artifacts_spaces_service, "download_vm_file", lambda *_args, **_kwargs: pytest.fail("不应下载")
    )
    for path in ("../secret.png", "/etc/passwd", "etc/passwd.png", "your_files/.env"):
        response = artifacts_client.post(
            "/api/fleet/gallery/forward",
            json={"agent_id": direct_agent["id"], "channel_id": channel_id, "path": path},
            headers=admin_headers,
        )
        assert response.status_code == 400, (path, response.text)

    missing = artifacts_client.post(
        "/api/fleet/gallery/forward",
        json={"agent_id": direct_agent["id"], "channel_id": 987654, "path": "your_files/poster.png"},
        headers=admin_headers,
    )
    assert missing.status_code == 404


def test_artifacts_endpoints_reject_non_admin(
    artifacts_client, direct_agent, agent_factory, member_headers, fake_gateway
):
    agent_id = direct_agent["id"]
    cases = [
        ("get", "/api/fleet/artifacts", None),
        ("post", f"/api/agents/{agent_id}/artifacts/pin", {"artifact_ref": "art_1"}),
        ("post", f"/api/agents/{agent_id}/artifacts/share", {"artifact_ref": "art_1"}),
        ("post", f"/api/agents/{agent_id}/artifacts/remove", {"artifact_ref": "art_1"}),
        ("post", f"/api/agents/{agent_id}/spaces/team-space/rename", {"name": "新名字"}),
        ("delete", f"/api/agents/{agent_id}/spaces/team-space", None),
        ("get", f"/api/agents/{agent_id}/spaces/team-space/share-settings", None),
        ("post", f"/api/agents/{agent_id}/spaces/team-space/share", {"visibility": "public"}),
        ("post", "/api/fleet/gallery/forward", {"agent_id": agent_id, "channel_id": 1, "path": "your_files/a.png"}),
    ]
    for method, path, payload in cases:
        response = getattr(artifacts_client, method)(
            path, json=payload, headers=member_headers
        ) if payload is not None else getattr(artifacts_client, method)(path, headers=member_headers)
        assert response.status_code in (401, 403), (method, path, response.status_code)
    assert fake_gateway.calls == []


def test_append_download_flag_contract_in_frontend_api():
    source = Path(__file__).resolve().parents[2] / "frontend" / "src" / "api" / "artifactsSpaces.ts"
    text = source.read_text(encoding="utf-8")
    assert "export function appendDownloadFlag(url: string): string" in text
    assert "base.includes('?') ? '&' : '?'" in text
    assert "/[?&]$/.test(base)" in text
    assert "${url}&download=1" not in text
    assert "download=1" in text
