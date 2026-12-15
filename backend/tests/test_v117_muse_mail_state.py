"""Muse Mail state detection and mailbox provisioning endpoints."""

import contextlib
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import fleet_control
from app.services.muse_direct import fleet_control as gateway_control


class GatewayFailure(Exception):
    """Stand-in for a transport HTTP failure that carries a JSON payload."""

    def __init__(self, payload: dict) -> None:
        super().__init__(str(payload))
        self.payload = payload


class MailGateway:
    """Scriptable gateway that answers email routes without network access."""

    def __init__(self) -> None:
        self.mode = "enabled"
        self.handle = "muse-tester"
        self.calls: list[dict] = []

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "body": body})
        if self.mode == "unavailable":
            raise GatewayFailure({"ok": False, "error": {"code": "email_not_enabled"}})
        if self.mode == "creatable" and route != "email.mailbox.create":
            raise GatewayFailure({"ok": False, "error": {"code": "emailMailboxNotFound"}})
        if route == "email.mailbox.get":
            return {"email_address": f"{self.handle}@muse.ai", "handle": self.handle}
        if route == "email.threads.list":
            return {"threads": []}
        if route == "email.mailbox.create":
            self.handle = body["handle"]
            return {"email_address": f"{self.handle}@muse.ai", "handle": self.handle}
        return {"ok": True}


@pytest.fixture()
def fleet_client():
    """Mount the fleet control router on a minimal app with test exception handling."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(fleet_control.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def mail_gateway(monkeypatch):
    """Install a scriptable gateway and expose it for per-test scripting."""
    installed = MailGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield installed

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    return installed


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=mail-state-cookie")


def _row_for(response, agent_id):
    """Return the mailbox row of one agent plus the whole aggregate payload."""
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    row = next(item for item in data["emails"] if item["agent_id"] == agent_id)
    return row, data


def test_fleet_emails_reports_enabled_state(fleet_client, direct_agent, admin_headers, mail_gateway):
    """A mailbox that answers normally is reported as enabled."""
    row, data = _row_for(fleet_client.get("/api/fleet/emails", headers=admin_headers), direct_agent["id"])
    assert row["mail_state"] == "enabled"
    assert row["address"] == "muse-tester@muse.ai"
    assert row["error"] is None
    assert data["ready"] == sum(1 for item in data["emails"] if item["mail_state"] == "enabled")
    assert data["ready"] >= 1


def test_fleet_emails_reports_unavailable_without_error(fleet_client, direct_agent, admin_headers, mail_gateway):
    """A permission denial is a state, not a failure, so no error is raised."""
    mail_gateway.mode = "unavailable"
    row, data = _row_for(fleet_client.get("/api/fleet/emails", headers=admin_headers), direct_agent["id"])
    assert row["mail_state"] == "unavailable"
    assert row["error"] is None
    assert "未由 Meta 开放" in row["mail_hint"]
    assert data["ready"] == sum(1 for item in data["emails"] if item["mail_state"] == "enabled")


def test_fleet_emails_reports_creatable_state(fleet_client, direct_agent, admin_headers, mail_gateway):
    """A missing mailbox on an entitled account is reported as creatable."""
    mail_gateway.mode = "creatable"
    row, _ = _row_for(fleet_client.get("/api/fleet/emails", headers=admin_headers), direct_agent["id"])
    assert row["mail_state"] == "creatable"
    assert row["address"] is None


def test_get_email_inbox_uses_single_gateway_session(monkeypatch, mail_gateway):
    """Mailbox and threads are read over one gateway session, not two handshakes."""
    sessions: list[dict] = []

    @contextlib.contextmanager
    def counting_session(_agent, **kwargs):
        sessions.append(kwargs)
        yield mail_gateway

    monkeypatch.setattr(gateway_control, "_session", counting_session)
    payload = gateway_control.get_email_inbox(SimpleNamespace(id=1, handle="tester", display_name="Tester"))
    assert [call["route"] for call in mail_gateway.calls] == ["email.mailbox.get", "email.threads.list"]
    assert len(sessions) == 1
    assert payload["mailbox"]["handle"] == "muse-tester"


def test_provision_rejects_unentitled_account(fleet_client, direct_agent, admin_headers, mail_gateway):
    """Provisioning on a non-entitled account surfaces the upstream refusal."""
    mail_gateway.mode = "unavailable"
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    response = fleet_client.post(path, json={"handle": "muse-tester"}, headers=admin_headers)
    assert response.status_code == 400
    assert "未由 Meta 开放" in response.json()["detail"]


def test_provision_normalizes_handle(fleet_client, direct_agent, admin_headers, mail_gateway):
    """A handle is lowercased and stripped before it reaches the gateway."""
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    response = fleet_client.post(path, json={"handle": "  My.Mail "}, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["handle"] == "my.mail"
    create_call = [call for call in mail_gateway.calls if call["route"] == "email.mailbox.create"][-1]
    assert create_call["body"]["handle"] == "my.mail"
    assert create_call["body"]["name"]


def test_provision_rejects_invalid_explicit_handle(fleet_client, direct_agent, admin_headers, mail_gateway):
    """An explicit but unusable handle is rejected instead of silently replaced."""
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    response = fleet_client.post(path, json={"handle": "no"}, headers=admin_headers)
    assert response.status_code == 400, response.text
    assert "3~32" in response.json()["detail"]
    assert not [call for call in mail_gateway.calls if call["route"] == "email.mailbox.create"]


def test_provision_rejects_digitless_handle(fleet_client, direct_agent, admin_headers, mail_gateway):
    """A handle without any lowercase letter never reaches the gateway."""
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    response = fleet_client.post(path, json={"handle": "123456"}, headers=admin_headers)
    assert response.status_code == 400, response.text
    assert not [call for call in mail_gateway.calls if call["route"] == "email.mailbox.create"]


def test_provision_derives_handle_when_omitted(fleet_client, direct_agent, admin_headers, mail_gateway):
    """Omitting the handle derives one from the agent handle."""
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    response = fleet_client.post(path, json={}, headers=admin_headers)
    assert response.status_code == 200, response.text
    create_call = [call for call in mail_gateway.calls if call["route"] == "email.mailbox.create"][-1]
    derived = create_call["body"]["handle"]
    assert 3 <= len(derived) <= 32
    assert derived == derived.lower()


def test_proposed_handle_prefixes_numeric_agent_handle():
    """A purely numeric agent handle yields a letter-bearing fallback handle."""
    assert gateway_control._proposed_handle(SimpleNamespace(handle="1211", id=7)) == "muse-1211"


def test_proposed_handle_truncates_to_32():
    """Over-long agent handles are truncated to the gateway limit."""
    derived = gateway_control._proposed_handle(SimpleNamespace(handle="a" * 40, id=7))
    assert derived == "a" * 32


def test_provision_requires_admin(fleet_client, direct_agent, mail_gateway):
    """Provisioning without an admin bearer token is rejected."""
    path = f"/api/fleet/emails/{direct_agent['id']}/provision"
    assert fleet_client.post(path, json={}).status_code in (401, 403)
