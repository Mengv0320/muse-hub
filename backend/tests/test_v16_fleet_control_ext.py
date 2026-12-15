"""Tests for the v1.6 fleet capability, security and custom connector endpoints."""

import contextlib
import json
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import fleet_control_ext
from app.services import fleet_control_ext_service
from app.services.muse_direct import fleet_control_ext as gateway_ext

_REASONING_PAYLOAD = {
    "llm": {"reasoning": {"root_agent": {"effort": "high"}, "subagent": {"effort": "high"}}}
}
_DIRTY_CREDENTIALS = {
    "credentials": [
        {
            "name": "github-main",
            "domains": ["github.com", "api.github.com"],
            "source": "oauth",
            "has_auth_file": True,
            "secret": "top-secret-value",
            "password": "hunter2",
            "cookie": "session-cookie-value",
            "token": "ghp_example",
        }
    ]
}
_SECURITY_RESPONSES = {
    "permissions.settings": {
        "settings": {
            "connector_default": "ask",
            "network_default": "allow",
            "hitl_mode": "standard",
            "hitl_modes": ["full", "standard", "off"],
        }
    },
    "egress.permissions.active": {
        "permissions": [
            {"permission_id": "perm-1", "kind": "network", "lifetime": "forever", "label": "固定放行", "scope": "api.example.com"}
        ]
    },
    "credentials.list": _DIRTY_CREDENTIALS,
}


@pytest.fixture()
def fleet_client(client):
    """Mount only the v1.6 extension router on a local app backed by the test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(fleet_control_ext.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=ext-test-cookie")


@pytest.fixture()
def member_headers(client):
    """Create a member account and return its bearer headers."""
    from app.core.db import SessionLocal
    from app.core.security import hash_password
    from app.models import User

    username = f"ext-member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-test-password"), role="member"))
        db.commit()
    response = client.post("/api/auth/login", json={"username": username, "password": "member-test-password"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


class _FakeGateway:
    """Records gateway calls and serves canned responses without network access."""

    def __init__(self, responses=None):
        self.calls = []
        self.responses = dict(responses or {})

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "path_params": path_params, "body": body, "query": query})
        value = self.responses.get(route, {})
        if isinstance(value, Exception):
            raise value
        return value

    def routes(self) -> list[str]:
        return [call["route"] for call in self.calls]


@pytest.fixture()
def fake_gateway(monkeypatch):
    """Replace the Muse transport session with an in-memory gateway."""
    gateway = _FakeGateway(_SECURITY_RESPONSES)

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(gateway_ext, "_session", fake_session)
    return gateway


def test_reasoning_config_parses_real_gateway_payload(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["config.get"] = _REASONING_PAYLOAD
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/reasoning-config", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["root_effort"] == "high"
    assert data["subagent_effort"] == "high"
    assert data["efforts"] == ["low", "medium", "high"]
    assert data["available"] is True


def test_reasoning_update_rejects_invalid_effort(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["config.get"] = _REASONING_PAYLOAD
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/reasoning-config",
        json={"root_effort": "ultra"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "config.update" not in fake_gateway.routes()


def test_reasoning_update_sends_nested_llm_patch(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["config.get"] = _REASONING_PAYLOAD
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/reasoning-config",
        json={"subagent_effort": "low"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    update = next(call for call in fake_gateway.calls if call["route"] == "config.update")
    assert update["body"] == {"llm": {"reasoning": {"subagent": {"effort": "low"}}}}
    assert update["path_params"] is None
    assert response.json()["data"]["updated"] == ["subagent"]


def test_security_advanced_strips_credential_secrets(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/security-advanced", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    credential = body["credentials"]["data"][0]
    assert set(credential) == {"name", "domains", "source", "has_auth_file"}
    dumped = json.dumps(response.json(), ensure_ascii=False)
    for secret in ("top-secret-value", "hunter2", "session-cookie-value", "ghp_example"):
        assert secret not in dumped
    assert body["permissions"]["data"]["hitl_mode"] == "standard"
    grants = body["active_permissions"]["data"]
    assert [grant["permission_id"] for grant in grants] == ["perm-1"]


def test_security_advanced_isolates_failed_section(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["credentials.list"] = RuntimeError("凭据服务连接失败")
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/security-advanced", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["ok"] is False
    assert body["credentials"]["data"] is None
    assert body["credentials"]["error"]
    assert body["permissions"]["error"] is None
    assert body["active_permissions"]["data"][0]["permission_id"] == "perm-1"


def test_connector_connect_info_uses_path_params(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["connectors.connect_info"] = {"connect_info": {"status": "ready", "scopes": ["repo"]}}
    response = fleet_client.get(
        f"/api/agents/{direct_agent['id']}/connectors/github/connect-info", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "connectors.connect_info")
    assert call["path_params"] == {"id": "github"}
    assert call["body"] is None
    assert response.json()["data"]["connect_info"]["status"] == "ready"


def test_connector_disconnect_uses_path_params(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/connectors/github/disconnect", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "connectors.disconnect")
    assert call["path_params"] == {"id": "github"}
    assert call["body"] is None


def test_custom_connector_register_blocks_private_endpoint(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/custom-connectors",
        json={"name": "内网探针", "endpoint": "http://127.0.0.1:8080/mcp"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "内网" in response.json()["detail"]
    assert "custom_connectors.register" not in fake_gateway.routes()


def test_custom_connector_register_passes_public_endpoint(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["custom_connectors.list"] = {"connectors": [{"id": "demo", "endpoint": "https://a.example"}]}
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/custom-connectors",
        json={"name": "团队知识库", "endpoint": "https://mcp.example.com/sse", "description": "只读检索"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "custom_connectors.register")
    assert call["body"] == {
        "name": "团队知识库",
        "endpoint": "https://mcp.example.com/sse",
        "description": "只读检索",
    }
    assert response.json()["data"]["ok"] is True


def test_custom_connector_register_rejects_empty_name(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/custom-connectors",
        json={"name": "   ", "endpoint": "https://mcp.example.com/sse"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "名称" in response.json()["detail"]


def test_hitl_mode_rejects_unknown_value(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/egress-hitl-v2",
        json={"hitl_mode": "yolo"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "egress.permissions.hitl" not in fake_gateway.routes()


def test_hitl_mode_sends_real_field_name(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/egress-hitl-v2",
        json={"hitl_mode": "full"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "egress.permissions.hitl")
    assert call["body"] == {"hitl_mode": "full"}
    assert "mode" not in call["body"]


def test_permission_defaults_rejects_unknown_policy(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/permission-defaults",
        json={"connector_default": "always"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "permissions.settings.update" not in fake_gateway.routes()


def test_permission_defaults_sends_reported_key(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/permission-defaults",
        json={"connector_default": "deny", "network_default": "ask"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "permissions.settings.update")
    assert call["body"] == {"connector_default": "deny", "network_default": "ask"}
    assert response.json()["data"]["applied"] == call["body"]


_REAL_PERMISSION_SETTINGS = {
    "settings": {
        "connector_default": "auto_allow",
        "network_default": "always_ask",
        "hitl_mode": "standard",
        "default_content": {
            "connector": {
                "options": [
                    {"value": "auto_allow", "label": "部分操作询问"},
                    {"value": "always_ask", "label": "每次操作都询问"},
                ]
            },
            "network": {
                "options": [
                    {"value": "auto_allow", "label": "部分操作询问"},
                    {"value": "always_ask", "label": "每次操作都询问"},
                ]
            },
        },
    }
}


def test_permission_defaults_reads_real_option_blocks(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["permissions.settings"] = _REAL_PERMISSION_SETTINGS
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/security-advanced", headers=admin_headers)
    assert response.status_code == 200, response.text
    section = response.json()["data"]["permissions"]["data"]
    assert section["policies"] == ["auto_allow", "always_ask"]
    assert section["connector_default"] == "auto_allow"
    assert section["network_default"] == "always_ask"
    assert section["hitl_modes"] == ["full", "standard", "off"]


def test_permission_defaults_accepts_real_option_values(fleet_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["permissions.settings"] = _REAL_PERMISSION_SETTINGS
    response = fleet_client.patch(
        f"/api/agents/{direct_agent['id']}/permission-defaults",
        json={"connector_default": "auto_allow"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "permissions.settings.update")
    assert call["body"] == {"connector_default": "auto_allow"}


def test_revoke_permission_sends_body_permission_id(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/permissions/revoke",
        json={"permission_id": "perm-1"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = next(call for call in fake_gateway.calls if call["route"] == "egress.permissions.revoke")
    assert call["body"] == {"permission_id": "perm-1"}
    assert call["path_params"] is None


def test_delete_endpoints_send_body_identifiers(fleet_client, direct_agent, admin_headers, fake_gateway):
    agent_id = direct_agent["id"]
    credential = fleet_client.request(
        "DELETE", f"/api/agents/{agent_id}/credentials/github-main", headers=admin_headers
    )
    connector = fleet_client.request(
        "DELETE", f"/api/agents/{agent_id}/custom-connectors/demo-connector", headers=admin_headers
    )
    assert credential.status_code == 200, credential.text
    assert connector.status_code == 200, connector.text
    credential_call = next(call for call in fake_gateway.calls if call["route"] == "credentials.delete")
    connector_call = next(call for call in fake_gateway.calls if call["route"] == "custom_connectors.delete")
    assert credential_call["body"] == {"name": "github-main"}
    assert connector_call["body"] == {"id": "demo-connector"}


def test_non_admin_is_blocked_on_every_new_route(fleet_client, direct_agent, member_headers):
    agent_id = direct_agent["id"]
    probes = [
        ("GET", f"/api/agents/{agent_id}/reasoning-config", None),
        ("PATCH", f"/api/agents/{agent_id}/reasoning-config", {"root_effort": "high"}),
        ("GET", f"/api/agents/{agent_id}/security-advanced", None),
        ("PATCH", f"/api/agents/{agent_id}/permission-defaults", {"connector_default": "ask"}),
        ("POST", f"/api/agents/{agent_id}/permissions/revoke", {"permission_id": "perm-1"}),
        ("PATCH", f"/api/agents/{agent_id}/egress-hitl-v2", {"hitl_mode": "full"}),
        ("GET", f"/api/agents/{agent_id}/custom-connectors", None),
        ("POST", f"/api/agents/{agent_id}/custom-connectors", {"name": "x", "endpoint": "https://example.com"}),
        ("DELETE", f"/api/agents/{agent_id}/custom-connectors/demo", None),
        ("DELETE", f"/api/agents/{agent_id}/credentials/name", None),
        ("GET", f"/api/agents/{agent_id}/connectors/demo/connect-info", None),
        ("POST", f"/api/agents/{agent_id}/connectors/demo/disconnect", None),
    ]
    for method, path, body in probes:
        response = fleet_client.request(method, path, json=body, headers=member_headers)
        assert response.status_code in (401, 403), f"{method} {path} -> {response.status_code}"


def test_anonymous_is_rejected(fleet_client, direct_agent):
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/security-advanced")
    assert response.status_code == 401, response.text
