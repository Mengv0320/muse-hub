"""Tests for the v1.6 native extras gateway adapters and admin routes."""

import base64
import contextlib
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import AppError, register_exception_handlers
from app.routes import native_extras as native_routes
from app.services.muse_direct import native_extras


@pytest.fixture()
def native_client(client):
    """Mount only the native extras router on a local app backed by the test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(native_routes.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=extras-test-cookie")


@pytest.fixture()
def member_headers(client):
    """Create a member account and return its bearer headers."""
    from app.core.db import SessionLocal
    from app.core.security import hash_password
    from app.models import User

    username = f"extras-member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(
            User(
                username=username,
                password_hash=hash_password("member-test-password"),
                role="member",
            )
        )
        db.commit()
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "member-test-password"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


class _FakeGateway:
    """Record gateway calls and return canned route payloads."""

    def __init__(self, results=None):
        self.calls = []
        self.results = results or {}

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append(
            {
                "route": route,
                "path_params": path_params,
                "body": body,
                "query": query,
                "timeout": timeout,
            }
        )
        return self.results.get(route, {"ok": True})


@pytest.fixture()
def fake_gateway(monkeypatch):
    """Replace the Muse transport session with an in-memory gateway."""

    def install(results=None):
        gateway = _FakeGateway(results)

        @contextlib.contextmanager
        def fake_session(_agent, **_kwargs):
            yield gateway

        monkeypatch.setattr(native_extras, "_session", fake_session)
        return gateway

    return install


def _agent(direct_agent):
    from app.core.db import SessionLocal
    from app.models import Agent

    with SessionLocal() as db:
        return db.get(Agent, direct_agent["id"])


def test_email_settings_and_owners_are_aggregated(native_client, direct_agent, admin_headers, fake_gateway):
    gateway = fake_gateway(
        {
            "email.settings.get": {
                "settings": {
                    "include_signature": True,
                    "background_sync": False,
                    "signature": "--\nMuse",
                    "custom_flag": "kept",
                }
            },
            "email.owners.list": {
                "owners": [
                    {
                        "id": "own-1",
                        "email_address": "owner@example.com",
                        "confirmed_at": "2026-01-01T00:00:00Z",
                        "created_at": "2025-12-01T00:00:00Z",
                    }
                ]
            },
        }
    )
    path = f"/api/agents/{direct_agent['id']}/email-settings"
    response = native_client.get(path, headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["settings"]["include_signature"] is True
    assert data["settings"]["background_sync"] is False
    assert data["settings"]["signature"] == "--\nMuse"
    assert data["settings"]["custom_flag"] == "kept"
    assert data["owners"] == [
        {
            "id": "own-1",
            "email_address": "owner@example.com",
            "confirmed_at": "2026-01-01T00:00:00Z",
            "created_at": "2025-12-01T00:00:00Z",
        }
    ]
    assert [call["route"] for call in gateway.calls] == [
        "email.settings.get",
        "email.owners.list",
    ]


def test_email_owner_revoke_uses_path_param_not_body(fake_gateway, direct_agent):
    gateway = fake_gateway({"email.owners.revoke": {"owner_id": "own-9"}})
    result = native_extras.revoke_email_owner(_agent(direct_agent), "own-9")
    assert result == {"revoked": True, "owner_id": "own-9"}
    call = gateway.calls[0]
    assert call["route"] == "email.owners.revoke"
    assert call["path_params"] == {"owner_id": "own-9"}
    assert call["body"] is None


def test_email_delete_uses_path_param_not_body(fake_gateway, direct_agent):
    gateway = fake_gateway({"email.messages.delete": {"message_id": "msg-7"}})
    result = native_extras.delete_email_message(_agent(direct_agent), "msg-7")
    assert result == {"deleted": True, "message_id": "msg-7"}
    call = gateway.calls[0]
    assert call["path_params"] == {"message_id": "msg-7"}
    assert call["body"] is None


def test_attachment_download_forces_disposition_and_sanitizes_filename(
    native_client, direct_agent, admin_headers, fake_gateway
):
    encoded = base64.b64encode(b"hello world").decode()
    gateway = fake_gateway(
        {
            "email.attachment.get": {
                "content_base64": encoded,
                "metadata": {
                    "filename": '季度报告\r\nX-Injected: yes".pdf',
                    "mime_type": "application/pdf",
                },
            }
        }
    )
    path = f"/api/agents/{direct_agent['id']}/email-messages/msg-1/attachments/0"
    response = native_client.get(path, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.content == b"hello world"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;")
    assert "filename*=UTF-8''" in disposition
    assert "\r" not in disposition and "\n" not in disposition
    assert "x-injected" not in response.headers
    assert response.headers["content-type"].startswith("application/pdf")
    call = gateway.calls[0]
    assert call["path_params"] == {"message_id": "msg-1", "index": "0"}
    assert call["body"] is None


def test_attachment_rejects_negative_index(direct_agent, fake_gateway):
    gateway = fake_gateway()
    with pytest.raises(AppError) as error:
        native_extras.download_email_attachment(_agent(direct_agent), "msg-1", -1)
    assert error.value.status_code == 400
    assert gateway.calls == []


def test_node_list_normalizes_commands_and_capabilities(fake_gateway, direct_agent):
    gateway = fake_gateway(
        {
            "node.list": {
                "nodes": [
                    {
                        "node_id": "node-1",
                        "display_name": "iPhone 17",
                        "platform": "ios",
                        "model_id": "iPhone18,1",
                        "online": True,
                        "last_seen_at": "2026-12-14T00:00:00Z",
                        "capabilities": {"camera": True, "screen": True, "sms": False},
                        "commands_v2": {
                            "commands": [
                                {"name": "open_url"},
                                {"name": "send_sms"},
                                {"name": "open_url"},
                            ]
                        },
                    }
                ]
            }
        }
    )
    nodes = native_extras.list_paired_nodes(_agent(direct_agent))
    assert nodes == [
        {
            "id": "node-1",
            "name": "iPhone 17",
            "platform": "ios",
            "model": "iPhone18,1",
            "state": "",
            "online": True,
            "last_seen_at": "2026-12-14T00:00:00Z",
            "capabilities": ["camera", "screen"],
            "commands": ["open_url", "send_sms"],
        }
    ]
    call = gateway.calls[0]
    assert call["route"] == "node.list"
    assert call["path_params"] is None
    assert call["body"] == {}


def test_node_commands_accept_dictionary_form(fake_gateway, direct_agent):
    fake_gateway(
        {
            "node.list": {
                "nodes": [
                    {
                        "node_id": "node-2",
                        "display_name": "Pixel",
                        "commands_v2": {"tap": {"params": []}, "swipe": {"params": []}},
                    }
                ]
            }
        }
    )
    nodes = native_extras.list_paired_nodes(_agent(direct_agent))
    assert nodes[0]["commands"] == ["tap", "swipe"]
    assert nodes[0]["online"] is False


def test_voice_profile_parses_active_and_catalog(fake_gateway, direct_agent):
    gateway = fake_gateway(
        {
            "voice.active_voice": {
                "voice_id": "avocado_v2:MAI_01",
                "voice_name": "Aria",
                "sample_line": "你好，我是 Aria。",
            },
            "voice.available_voices": {
                "voices": [
                    {
                        "voice_id": "avocado_v2:MAI_01",
                        "voice_name": "Aria",
                        "sample_line": "你好",
                        "is_selected": True,
                    },
                    {
                        "voice_id": "avocado_v2:MAI_02",
                        "voice_name": "Milo",
                        "sample_line": "嗨",
                        "gender": "M",
                        "accent": "US",
                    },
                ]
            },
        }
    )
    profile = native_extras.get_voice_profile(_agent(direct_agent))
    assert profile["voice_id"] == "avocado_v2:MAI_01"
    assert profile["voice_name"] == "Aria"
    assert profile["sample_line"] == "你好，我是 Aria。"
    assert [voice["id"] for voice in profile["available"]] == [
        "avocado_v2:MAI_01",
        "avocado_v2:MAI_02",
    ]
    assert profile["available"][0]["selected"] is True
    assert profile["available"][1]["selected"] is False
    assert profile["errors"] == {}
    assert [call["route"] for call in gateway.calls] == [
        "voice.active_voice",
        "voice.available_voices",
    ]


def test_set_voice_sends_voice_id_in_body(
    native_client, direct_agent, admin_headers, fake_gateway
):
    gateway = fake_gateway(
        {
            "voice.active_voice.save": {
                "voice_id": "avocado_v2:MAI_02",
                "voice_name": "Milo",
            }
        }
    )
    path = f"/api/agents/{direct_agent['id']}/voice"
    response = native_client.post(
        path, json={"voice_id": "avocado_v2:MAI_02"}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {
        "voice_id": "avocado_v2:MAI_02",
        "voice_name": "Milo",
        "saved": True,
    }
    call = gateway.calls[0]
    assert call["route"] == "voice.active_voice.save"
    assert call["path_params"] is None
    assert call["body"] == {"voice_id": "avocado_v2:MAI_02"}


def test_browser_calls_use_path_task_id(fake_gateway, direct_agent):
    gateway = fake_gateway(
        {
            "browser.cookies.clear": {"detail": "已清空"},
            "browser_task.refresh_environment": {"ok": True},
        }
    )
    agent = _agent(direct_agent)
    assert native_extras.clear_browser_cookies(agent) == {
        "cleared": True,
        "detail": "已清空",
    }
    refreshed = native_extras.refresh_browser_environment(agent, "task-1")
    assert refreshed["task_id"] == "task-1"
    assert refreshed["refreshed"] is True
    assert gateway.calls[0]["route"] == "browser.cookies.clear"
    assert gateway.calls[0]["path_params"] is None
    assert gateway.calls[0]["body"] == {}
    assert gateway.calls[1]["path_params"] == {"task_id": "task-1"}
    assert gateway.calls[1]["body"] == {}


@pytest.mark.parametrize(
    ("method", "suffix", "payload"),
    [
        ("GET", "email-settings", None),
        ("DELETE", "email-owners/own-1", None),
        ("DELETE", "email-messages/msg-1", None),
        ("GET", "email-messages/msg-1/attachments/0", None),
        ("GET", "device-voice", None),
        ("POST", "voice", {"voice_id": "avocado_v2:MAI_01"}),
        ("POST", "browser/clear-cookies", None),
        ("POST", "browser-tasks/task-1/refresh-env", None),
    ],
)
def test_admin_gate_blocks_anonymous_and_member(
    native_client, direct_agent, member_headers, method, suffix, payload
):
    path = f"/api/agents/{direct_agent['id']}/{suffix}"
    assert native_client.request(method, path, json=payload).status_code == 401
    assert (
        native_client.request(method, path, json=payload, headers=member_headers).status_code
        == 403
    )
