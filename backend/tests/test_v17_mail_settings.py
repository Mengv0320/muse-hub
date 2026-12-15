"""Mailbox settings persistence and handle availability checks."""

import contextlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import fleet_control, native_extras
from app.services.muse_direct import fleet_control as gateway_control
from app.services.muse_direct import native_extras as gateway_extras


class SettingsGateway:
    """Scriptable gateway covering mail settings and handle availability."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.availability = {"status": "AVAILABLE"}

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "body": body, "path_params": path_params})
        if route == "email.settings.get":
            return {"include_signature": True, "background_sync": False, "signature": "旧签名"}
        if route == "email.settings.update":
            merged = {"include_signature": True, "background_sync": False, "signature": ""}
            merged.update(body or {})
            return merged
        if route == "email.owners.list":
            return {"owners": []}
        if route == "email.mailbox.address_availability":
            return self.availability
        return {"ok": True}


@pytest.fixture()
def settings_gateway(monkeypatch):
    """Install one gateway for both router modules."""
    installed = SettingsGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield installed

    monkeypatch.setattr(gateway_extras, "_session", fake_session)
    monkeypatch.setattr(gateway_control, "_session", fake_session)
    return installed


@pytest.fixture()
def settings_client():
    """Mount both routers on a minimal app."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(native_extras.router)
    app.include_router(fleet_control.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=settings-cookie")


def test_update_email_settings_persists_supplied_fields(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """Only the fields sent by the client reach the gateway."""
    path = f"/api/agents/{direct_agent['id']}/email-settings"
    resp = settings_client.patch(
        path, json={"signature": "梦桑", "background_sync": True}, headers=admin_headers
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["saved"] is True
    assert data["settings"]["signature"] == "梦桑"
    call = next(item for item in settings_gateway.calls if item["route"] == "email.settings.update")
    assert call["body"] == {"signature": "梦桑", "background_sync": True}


def test_update_email_settings_rejects_empty_payload(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """An empty patch is a client error, not a silent success."""
    path = f"/api/agents/{direct_agent['id']}/email-settings"
    resp = settings_client.patch(path, json={}, headers=admin_headers)
    assert resp.status_code == 400
    assert "没有需要保存" in resp.json()["detail"]
    assert not any(item["route"] == "email.settings.update" for item in settings_gateway.calls)


def test_update_email_settings_rejects_overlong_signature(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """The API caps signature length before reaching Meta."""
    path = f"/api/agents/{direct_agent['id']}/email-settings"
    resp = settings_client.patch(path, json={"signature": "x" * 2001}, headers=admin_headers)
    assert resp.status_code == 422


def test_handle_availability_reports_available(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """An available prefix is reported as claimable."""
    path = f"/api/fleet/emails/{direct_agent['id']}/handle-availability"
    resp = settings_client.get(path, params={"handle": "Muse-Tester"}, headers=admin_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["handle"] == "muse-tester"
    assert data["available"] is True
    call = next(
        item for item in settings_gateway.calls
        if item["route"] == "email.mailbox.address_availability"
    )
    assert call["path_params"] == {"handle": "muse-tester"}


def test_handle_availability_reports_taken(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """A refusal from Meta surfaces as unavailable plus its reason."""
    settings_gateway.availability = {"status": "TAKEN", "message": "已被占用"}
    path = f"/api/fleet/emails/{direct_agent['id']}/handle-availability"
    resp = settings_client.get(path, params={"handle": "muse-tester"}, headers=admin_headers)
    data = resp.json()["data"]
    assert data["available"] is False
    assert data["reason"] == "已被占用"


def test_handle_availability_rejects_invalid_prefix(
    settings_client, direct_agent, admin_headers, settings_gateway
):
    """An invalid prefix is refused locally without a gateway call."""
    path = f"/api/fleet/emails/{direct_agent['id']}/handle-availability"
    resp = settings_client.get(path, params={"handle": "!!"}, headers=admin_headers)
    data = resp.json()["data"]
    assert data["available"] is False
    assert "3~32" in data["reason"]
    assert not any(
        item["route"] == "email.mailbox.address_availability" for item in settings_gateway.calls
    )
