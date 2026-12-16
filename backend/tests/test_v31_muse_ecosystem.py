"""Tests for the read-only Muse account ecosystem overview route."""

import contextlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import muse_extensions
from app.services.muse_direct import library_content_ext


class GatewayError(Exception):
    """Mimic muse_cli.gateway.GatewayError with status/payload fields."""

    def __init__(self, status: int, payload: dict):
        super().__init__(f"gateway status={status} payload={payload}")
        self.status = status
        self.payload = payload


class FakeGateway:
    """Record call_json routes and serve canned responses."""

    def __init__(self, responses=None):
        self.calls = []
        self.responses = dict(responses or {})

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append(route)
        value = self.responses.get(route, {})
        if isinstance(value, Exception):
            raise value
        return value


@pytest.fixture()
def muse_client(client):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(muse_extensions.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=v31-test-cookie")


@pytest.fixture()
def fake_gateway(monkeypatch):
    gateway = FakeGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(library_content_ext, "_session", fake_session)
    return gateway


def _base(agent) -> str:
    return f"/api/agents/{agent['id']}/muse"


def test_ecosystem_overview_summarizes_sections(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses.update({
        "identity": {"name": "1211", "name_set": True, "tagline": "lead", "avatar": {"image_exists": True}},
        "wallet.get": {"payment_methods": [{"display_name": "Stripe Link"}]},
        "announcements.get": None,
        "onboarding.state": {"bootstrap_mode": False, "questions": []},
        "onboarding.questions": {"questions": [{"id": "busy", "question": "Are you busy?"}]},
        "onboarding.tasks": {"tasks": [{"id": "inbox_triage", "title": "Triage"}]},
        "onboarding.variants": {"variants": ["a", "b"]},
        "onboarding.identity": {"assistant_names": ["Phoenix"] * 65, "vibes": ["Warm"], "avatars": [{}, {}]},
        "feed.prompt.get": {"prompt": {"free_text": "Make me a feed", "enabled": True}},
    })
    response = muse_client.get(f"{_base(direct_agent)}/ecosystem", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["identity"]["name"] == "1211"
    assert data["wallet"]["payment_methods"][0]["display_name"] == "Stripe Link"
    assert not data["announcements"]
    assert data["onboarding_identity"]["avatar_count"] == 2
    assert "avatars" not in data["onboarding_identity"]
    assert data["onboarding_tasks"]["tasks"][0]["id"] == "inbox_triage"
    assert data["feed_prompt"]["prompt"]["enabled"] is True
    assert data["errors"] == {}
    assert "onboarding.identity" in fake_gateway.calls


def test_ecosystem_overview_isolates_section_errors(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["wallet.get"] = GatewayError(403, {"error": "forbidden"})
    response = muse_client.get(f"{_base(direct_agent)}/ecosystem", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert "wallet" in data["errors"] and "403" in data["errors"]["wallet"]
    assert data["identity"] == {}
