"""Tests for Subagent A native firewall adapters, service and admin routes."""

import contextlib
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.security import hash_password
from app.models import User
from app.services import firewall_native_service as firewall_service
from app.services.muse_direct import firewall_native as firewall_gateway
from app.services.muse_direct.errors import MuseDirectError


class V17FakeGateway:
    """Gateway double keyed by Sentinel route name."""

    def __init__(self, json_by_method: dict | None = None) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.json_by_method = json_by_method or {}

    def _record(self, method, path_params, body, query) -> None:
        self.calls.append(
            (method, {"path_params": path_params or {}, "body": body or {}, "query": query or {}})
        )

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query)
        value = self.json_by_method.get(method, {})
        if isinstance(value, Exception):
            raise value
        return value

    def request(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query)
        return self.json_by_method.get(method, b"")


@contextlib.contextmanager
def _fake_session(gateway):
    yield gateway


def _patch_gateway(monkeypatch, gateway) -> None:
    """Route every firewall adapter call through the fake gateway."""
    monkeypatch.setattr(firewall_gateway, "_session", lambda *_args, **_kwargs: _fake_session(gateway))


@pytest.fixture()
def firewall_client():
    """Mount only Subagent A's router on a local app against the shared test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    from app.routes import firewall_native as routes

    app.include_router(routes.router)
    with TestClient(app) as local_client:
        yield local_client


@pytest.fixture()
def firewall_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def _member_headers(client):
    username = f"member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-password"), role="member"))
        db.commit()
    login = client.post("/api/auth/login", json={"username": username, "password": "member-password"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


EDITABLE_PAYLOAD = {
    "editable_message": {
        "subject": "周报",
        "body": {"text": "原始正文"},
        "recipients": [{"name": "张三", "email": "zhangsan@example.com"}],
        "editable": True,
    }
}


def test_v17_editable_then_edit_decide_keeps_path_params(firewall_client, firewall_agent, admin_headers, monkeypatch):
    fake = V17FakeGateway(
        {
            "egress.approval.editable_message": EDITABLE_PAYLOAD,
            "egress.approval.edit_message": {"ok": True},
            "egress.approval.decide": {"ok": True, "result": {"status": "approved"}},
        }
    )
    _patch_gateway(monkeypatch, fake)
    base = f"/api/agents/{firewall_agent['id']}/approvals/appr-1"
    editable = firewall_client.get(f"{base}/editable", headers=admin_headers)
    assert editable.status_code == 200
    assert editable.json()["data"]["subject"] == "周报"
    assert editable.json()["data"]["recipients"] == ["张三 <zhangsan@example.com>"]
    posted = firewall_client.post(
        f"{base}/edit-decide",
        json={"subject": "周报（修订）", "body": "已核对", "recipients": ["zhangsan@example.com"]},
        headers=admin_headers,
    )
    assert posted.status_code == 200, posted.text
    assert [call[0] for call in fake.calls] == [
        "egress.approval.editable_message",
        "egress.approval.edit_message",
        "egress.approval.decide",
    ]
    assert all(call[1]["path_params"] == {"approval_id": "appr-1"} for call in fake.calls)
    assert fake.calls[1][1]["body"] == {
        "subject": "周报（修订）",
        "body": "已核对",
        "recipients": ["zhangsan@example.com"],
    }
    assert fake.calls[2][1]["body"] == {"decision": "approve"}
    assert posted.json()["data"]["approved"] is True


def test_v17_edit_decide_rejects_empty_recipients(firewall_client, firewall_agent, admin_headers, monkeypatch):
    fake = V17FakeGateway({"egress.approval.edit_message": {"ok": True}})
    _patch_gateway(monkeypatch, fake)
    url = f"/api/agents/{firewall_agent['id']}/approvals/appr-2/edit-decide"
    response = firewall_client.post(url, json={"recipients": [], "approve": False}, headers=admin_headers)
    assert response.status_code == 400
    assert "收件人" in response.json()["detail"]
    assert fake.calls == []


HUB_RULE = {"host": "hub.example.com", "port": 8910, "note": "Muse Hub 回连"}


def test_v17_allow_hub_parses_public_base_url_and_merges_rules(
    firewall_client, firewall_agent, admin_headers, monkeypatch
):
    fake = V17FakeGateway(
        {
            "egress.permissions": {"network_rules": [{"host": "api.example.com", "port": 443}]},
            "egress.permissions.network_rules": {
                "network_rules": [{"host": "api.example.com", "port": 443}, HUB_RULE]
            },
        }
    )
    _patch_gateway(monkeypatch, fake)
    monkeypatch.setattr(firewall_service.settings, "public_base_url", "http://hub.example.com:8910")
    url = f"/api/agents/{firewall_agent['id']}/firewall/allow-hub"
    response = firewall_client.post(url, headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["added"] is True
    assert data["rule"] == HUB_RULE
    sent = fake.calls[-1][1]["body"]["network_rules"]
    assert HUB_RULE in sent
    assert {"host": "api.example.com", "port": 443} in sent

    fake.json_by_method["egress.permissions"] = {"network_rules": [HUB_RULE]}
    again = firewall_client.post(url, headers=admin_headers)
    assert again.status_code == 200
    assert again.json()["data"]["added"] is False


@pytest.mark.parametrize("bad_host", ["", "bad host", "evil.com/path", "http://evil.com", "*.*.com", "*.com", "a\x00b"])
def test_v17_network_rules_reject_invalid_hosts(
    firewall_client, firewall_agent, admin_headers, monkeypatch, bad_host
):
    fake = V17FakeGateway({"egress.permissions.network_rules": {"ok": True}})
    _patch_gateway(monkeypatch, fake)
    url = f"/api/agents/{firewall_agent['id']}/firewall/network-rules"
    response = firewall_client.patch(url, json={"rules": [{"host": bad_host}]}, headers=admin_headers)
    assert response.status_code == 400, response.text
    assert fake.calls == []


def test_v17_network_rules_normalize_and_dedupe(firewall_client, firewall_agent, admin_headers, monkeypatch):
    fake = V17FakeGateway({"egress.permissions.network_rules": {"ok": True}})
    _patch_gateway(monkeypatch, fake)
    url = f"/api/agents/{firewall_agent['id']}/firewall/network-rules"
    payload = {
        "rules": [
            {"host": "API.Example.com.", "port": 443},
            {"host": "api.example.com", "port": 443},
            {"host": "[2001:db8::1]"},
            {"host": "*.example.org", "port": 8443, "note": "测试"},
        ]
    }
    response = firewall_client.patch(url, json=payload, headers=admin_headers)
    assert response.status_code == 200, response.text
    sent = fake.calls[-1][1]["body"]["network_rules"]
    assert sent == [
        {"host": "api.example.com", "port": 443},
        {"host": "2001:db8::1"},
        {"host": "*.example.org", "port": 8443, "note": "测试"},
    ]
    assert response.json()["data"]["count"] == 3


PROTOCOL_SETTINGS = {
    "protocols": [
        {"key": "ssh", "title": "SSH 直连", "ports": [22], "mode": "ask", "mode_options": ["deny", "ask"]}
    ]
}


def test_v17_protocol_mode_rejects_option_outside_gateway_whitelist(
    firewall_client, firewall_agent, admin_headers, monkeypatch
):
    fake = V17FakeGateway({"permissions.settings": PROTOCOL_SETTINGS})
    _patch_gateway(monkeypatch, fake)
    url = f"/api/agents/{firewall_agent['id']}/firewall/protocols/ssh"
    rejected = firewall_client.patch(url, json={"mode": "allow"}, headers=admin_headers)
    assert rejected.status_code == 400, rejected.text
    assert "仅支持" in rejected.json()["detail"]
    assert [call[0] for call in fake.calls] == ["permissions.settings"]
    accepted = firewall_client.patch(url, json={"mode": "ask"}, headers=admin_headers)
    assert accepted.status_code == 200, accepted.text
    assert fake.calls[-1][1]["body"] == {"protocols": {"ssh": "ask"}}


OVERVIEW_GATEWAY = {
    "permissions.inventory": {
        "sections": [
            {
                "category": "文件与工作区",
                "item_count": 2,
                "permission_count": 3,
                "entries": [
                    {"id": "fs.read", "name": "读取文件", "status": "granted"},
                    {"id": "fs.write", "title": "写入文件"},
                ],
            },
            {"category": "邮件", "entries": [{"name": "发送邮件"}]},
        ]
    },
    "egress.permissions": {"network_rules": [{"host": "api.example.com", "port": 443}]},
    "permissions.settings": {
        "protocols": PROTOCOL_SETTINGS["protocols"],
        "tproxy_mode": "ask",
        "mitm": {"mode": "deny"},
        "sni_rejection": {"mode": "allow"},
    },
}


def test_v17_overview_aggregates_inventory_rules_and_modes(
    firewall_client, firewall_agent, admin_headers, monkeypatch
):
    _patch_gateway(monkeypatch, V17FakeGateway(OVERVIEW_GATEWAY))
    url = f"/api/agents/{firewall_agent['id']}/firewall/overview"
    response = firewall_client.get(url, headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    inventory = data["inventory"]["data"]
    assert [section["category"] for section in inventory["sections"]] == ["文件与工作区", "邮件"]
    assert inventory["sections"][0]["entries"][0]["label"] == "读取文件"
    assert inventory["sections"][0]["permission_count"] == 3
    assert inventory["total_items"] == 3
    assert data["network_rules"][0]["host"] == "api.example.com"
    assert data["protocols"][0]["mode_options"] == ["deny", "ask"]
    assert data["tproxy_mode"] == "ask"
    assert data["mitm_mode"] == "deny"
    assert data["sni_rejection_mode"] == "allow"
    assert data["ok"] is True


def test_v17_overview_degrades_when_egress_route_fails(firewall_client, firewall_agent, admin_headers, monkeypatch):
    fake = V17FakeGateway(
        {
            "permissions.inventory": {"sections": []},
            "egress.permissions": MuseDirectError("egress offline"),
            "permissions.settings": {"protocols": []},
        }
    )
    _patch_gateway(monkeypatch, fake)
    response = firewall_client.get(f"/api/agents/{firewall_agent['id']}/firewall/overview", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["errors"]["permissions"] == "egress offline"
    assert data["ok"] is False


def test_v17_routes_require_admin(firewall_client, firewall_agent, client):
    base = f"/api/agents/{firewall_agent['id']}"
    endpoints = [
        ("GET", f"{base}/approvals/appr-1/editable"),
        ("POST", f"{base}/approvals/appr-1/edit-decide"),
        ("GET", f"{base}/firewall/overview"),
        ("PATCH", f"{base}/firewall/network-rules"),
        ("POST", f"{base}/firewall/allow-hub"),
        ("PATCH", f"{base}/firewall/protocols/ssh"),
        ("DELETE", f"{base}/firewall/connectors/github"),
    ]
    for method, path in endpoints:
        assert firewall_client.request(method, path).status_code == 401, (method, path)
    member = _member_headers(client)
    for method, path in endpoints:
        assert firewall_client.request(method, path, headers=member).status_code == 403, (method, path)


def test_v17_reset_connector_uses_path_param(firewall_client, firewall_agent, admin_headers, monkeypatch):
    fake = V17FakeGateway({"egress.permissions.connector.reset": {"ok": True}})
    _patch_gateway(monkeypatch, fake)
    url = f"/api/agents/{firewall_agent['id']}/firewall/connectors/github"
    response = firewall_client.delete(url, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert fake.calls[0][1]["path_params"] == {"connector": "github"}
    assert response.json()["data"]["reset"] is True
