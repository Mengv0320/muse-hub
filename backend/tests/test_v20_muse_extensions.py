"""Phase 20f tests: session governance, device nodes and content ecosystem routes.

The router is mounted on a local FastAPI app (same pattern as
test_v16_fleet_control_ext) so these tests do not depend on main.py wiring.
All Meta Muse calls go through an in-memory fake Gateway.
"""

import contextlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import muse_extensions
from app.services.muse_direct import library_content_ext, session_node_ext
from app.services.muse_direct.errors import MuseAuthError


class GatewayError(Exception):
    """Mimic muse_cli.gateway.GatewayError with the fields the mapper reads."""

    def __init__(self, status: int, payload: dict):
        super().__init__(f"gateway status={status} payload={payload}")
        self.status = status
        self.payload = payload


class FakeGateway:
    """Records every call_json invocation and serves canned results."""

    def __init__(self, responses=None):
        self.calls = []
        self.responses = dict(responses or {})

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append(
            {"route": route, "path_params": path_params, "body": body, "query": query, "timeout": timeout}
        )
        value = self.responses.get(route, {})
        if isinstance(value, Exception):
            raise value
        return value

    def routes(self) -> list[str]:
        return [call["route"] for call in self.calls]


@pytest.fixture()
def muse_client(client):
    """Mount only the 20f extension router on a local app backed by the test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(muse_extensions.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=20f-test-cookie")


@pytest.fixture()
def fake_gateway(monkeypatch):
    """Replace both Muse transport sessions with one in-memory gateway."""
    gateway = FakeGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(session_node_ext, "_session", fake_session)
    monkeypatch.setattr(library_content_ext, "_session", fake_session)
    return gateway


def _base(agent) -> str:
    return f"/api/agents/{agent['id']}/muse"


def test_muse_routes_require_authentication(muse_client):
    response = muse_client.get("/api/agents/1/muse/nodes")
    assert response.status_code == 401, response.text


def test_history_window_zero_anchor_returns_400(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/sessions/s1/history-window",
        params={"anchor_seq": 0},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert "anchor_seq" in response.json()["detail"]
    assert fake_gateway.calls == []


def test_history_window_passes_anchor_and_limit(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["chat.history_window"] = {"anchor_seq": 10302, "chat_events": [{"seq": 10302}],
                                                      "has_newer": True, "has_older": False,
                                                      "newest_seq": 10302, "oldest_seq": 1}
    response = muse_client.get(
        f"{_base(direct_agent)}/sessions/s1/history-window",
        params={"anchor_seq": 10302, "limit": 5},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["agent_id"] == direct_agent["id"]
    assert data["anchor_seq"] == 10302
    assert data["chat_events"][0]["seq"] == 10302
    call = fake_gateway.calls[0]
    assert call["route"] == "chat.history_window"
    assert call["query"] == {"session_id": "s1", "anchor_seq": 10302, "limit": 5}


def test_session_state_rejects_unknown_action(muse_client, direct_agent, admin_headers):
    response = muse_client.post(
        f"{_base(direct_agent)}/sessions/s1/state",
        json={"action": "explode"},
        headers=admin_headers,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("action", ["pin", "unpin", "archive", "unarchive"])
def test_session_state_dispatches_to_expected_method(muse_client, direct_agent, admin_headers, fake_gateway, action):
    response = muse_client.post(
        f"{_base(direct_agent)}/sessions/s1/state", json={"action": action}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[0]["route"] == f"session.{action}"
    assert fake_gateway.calls[0]["body"]["session_id"] == "s1"


def test_session_delete_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/sessions/s1/delete", json={"confirm": False}, headers=admin_headers
    )
    assert response.status_code == 400
    assert "confirm" in response.json()["detail"]
    assert fake_gateway.calls == []


def test_session_delete_with_confirmation_calls_gateway(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/sessions/s1/delete", json={"confirm": True}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["deleted"] is True
    assert fake_gateway.calls[0]["route"] == "session.delete"


def test_chat_mark_seen_uses_thread_path_param(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(f"{_base(direct_agent)}/chat/thread-9/seen", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[0]["path_params"] == {"thread_id": "thread-9"}


def test_delete_message_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/chat/delete-message", json={"message_id": "m1"}, headers=admin_headers
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_link_preview_rejects_non_http_scheme(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/link-preview", json={"url": "file:///etc/passwd"}, headers=admin_headers
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_node_list_counts_nodes(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["node.list"] = {"nodes": [{"node_id": "n1"}, {"node_id": "n2"}]}
    response = muse_client.get(f"{_base(direct_agent)}/nodes", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["count"] == 2
    assert data["nodes"][1]["node_id"] == "n2"


def test_node_rename_sends_node_id_and_name(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/nodes/rename",
        json={"node_id": "n1", "name": "书房台式机"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[0]["body"] == {"node_id": "n1", "name": "书房台式机"}


def test_node_unpair_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    url = f"{_base(direct_agent)}/nodes/n1/action"
    denied = muse_client.post(url, json={"action": "unpair"}, headers=admin_headers)
    assert denied.status_code == 400
    allowed = muse_client.post(url, json={"action": "unpair", "confirm": True}, headers=admin_headers)
    assert allowed.status_code == 200, allowed.text
    assert fake_gateway.calls[-1]["route"] == "node.unpair"


def test_ssh_operator_boundary_is_static_read(muse_client, direct_agent, admin_headers):
    response = muse_client.get(f"{_base(direct_agent)}/ssh/operator", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["svc"] == "ssh_access"
    assert data["request_body"] == "empty"
    assert data["methods"] == ["ssh.operator.enable", "ssh.operator.disable"]


def test_ssh_operator_enable_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    url = f"{_base(direct_agent)}/ssh/operator"
    denied = muse_client.post(url, json={"enabled": True}, headers=admin_headers)
    assert denied.status_code == 400
    enabled = muse_client.post(url, json={"enabled": True, "confirm": True}, headers=admin_headers)
    assert enabled.status_code == 200, enabled.text
    assert fake_gateway.calls[-1]["route"] == "ssh.operator.enable"
    disabled = muse_client.post(url, json={"enabled": False}, headers=admin_headers)
    assert disabled.status_code == 200
    assert fake_gateway.calls[-1]["route"] == "ssh.operator.disable"


def test_fs_search_rejects_absolute_path(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search", params={"path": "/etc", "name_contains": "x"}, headers=admin_headers
    )
    assert response.status_code == 400
    assert "相对路径" in response.json()["detail"]


def test_fs_search_requires_name_or_extension(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search", params={"path": "."}, headers=admin_headers
    )
    assert response.status_code == 400


def test_fs_search_shapes_name_contains_object(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["fs.search"] = {"entries": [{"name": "a.md"}], "has_more": False, "total": 1}
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search",
        params={"path": ".", "name_contains": "md", "limit": 5},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["total"] == 1
    assert fake_gateway.calls[0]["body"] == {"path": ".", "name": {"contains": "md"}, "limit": 5}


def test_fs_library_rejects_unknown_preset(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/library", params={"preset": "secret"}, headers=admin_headers
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_memory_get_requires_memory_uri(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/memory/get", params={"memory_uri": "file://x"}, headers=admin_headers
    )
    assert response.status_code == 400


def test_memory_reindex_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/memory/reindex", json={"confirm": False}, headers=admin_headers
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_connector_accounts_turns_single_account_404_into_flag(muse_client, direct_agent, admin_headers,
                                                               fake_gateway):
    fake_gateway.responses["connectors.accounts"] = GatewayError(
        404, {"error": "connector does not support multiple accounts"}
    )
    response = muse_client.get(f"{_base(direct_agent)}/connectors/adobe/accounts", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["supports_multiple_accounts"] is False
    assert data["accounts"] == []


def test_connector_permissions_404_is_preserved(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["connectors.permissions"] = GatewayError(404, {"error": "not found"})
    response = muse_client.get(f"{_base(direct_agent)}/connectors/nope/permissions", headers=admin_headers)
    assert response.status_code == 404


def test_voice_gate_403_returns_chinese_message(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["voice.catalog"] = GatewayError(403, {"error": "voice_calling_not_enabled"})
    response = muse_client.get(f"{_base(direct_agent)}/voice/catalog", headers=admin_headers)
    assert response.status_code == 403
    assert "voice_calling_not_enabled" in response.json()["detail"]


def test_voice_catalog_passes_repeated_filters(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["voice.catalog"] = {"voices": [{"id": "avocado_v2:MAI_01"}], "total": 1}
    response = muse_client.get(
        f"{_base(direct_agent)}/voice/catalog",
        params={"source": "library", "gender": ["Feminine", "Masculine"], "limit": 5},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    query = fake_gateway.calls[0]["query"]
    assert query["gender"] == ["Feminine", "Masculine"]
    assert query["source"] == "library"


def test_feed_search_requires_q_or_category(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(f"{_base(direct_agent)}/feed/search", headers=admin_headers)
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_credentials_catalog_requires_credential_type(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(f"{_base(direct_agent)}/credentials/catalog", headers=admin_headers)
    assert response.status_code == 400
    assert "credential_type" in response.json()["detail"]


def test_spaces_template_publish_requires_confirmation(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/spaces/demo/share/template/publish", json={"confirm": False}, headers=admin_headers
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_fs_search_extension_only_request_calls_gateway(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["fs.search"] = {"entries": [{"name": "a.md"}], "has_more": False, "total": 1}
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search",
        params={"extension": [".md", ".txt"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[0]["body"] == {"path": ".", "extensions": [".md", ".txt"]}


def test_fs_search_accepts_extensions_alias(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["fs.search"] = {"entries": [], "has_more": False, "total": 0}
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search",
        params={"extensions": [".md"]},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[0]["body"] == {"path": ".", "extensions": [".md"]}


def test_fs_search_rejects_backslash_parent_traversal(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/search",
        params={"path": r"a\..\b", "name_contains": "x"},
        headers=admin_headers,
    )
    assert response.status_code == 400
    assert fake_gateway.calls == []


def test_library_service_maps_muse_auth_error_to_401(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["fs.library"] = MuseAuthError("stored Muse cookie is expired")
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/library", params={"preset": "media"}, headers=admin_headers
    )
    assert response.status_code == 401, response.text


def test_session_node_service_maps_muse_auth_error_to_401(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["node.list"] = MuseAuthError("control-plane cookie expired")
    response = muse_client.get(f"{_base(direct_agent)}/nodes", headers=admin_headers)
    assert response.status_code == 401, response.text


def _auth_wrapping_gateway(status: int, payload: dict) -> MuseAuthError:
    """Reproduce transport._translate: MuseAuthError raised from GatewayError."""
    try:
        raise GatewayError(status, payload)
    except GatewayError as gateway:
        error = MuseAuthError("Muse 登录已失效，请更新 Cookie")
        error.__cause__ = gateway
        return error


def test_library_service_maps_wrapped_gateway_403_to_403(muse_client, direct_agent, admin_headers, fake_gateway):
    fake_gateway.responses["fs.library"] = _auth_wrapping_gateway(
        403, {"error": "voice_calling_not_enabled"}
    )
    response = muse_client.get(
        f"{_base(direct_agent)}/fs/library", params={"preset": "media"}, headers=admin_headers
    )
    assert response.status_code == 403, response.text
    assert "voice_calling_not_enabled" in response.text


def test_session_node_service_maps_wrapped_gateway_403_to_403(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["node.list"] = _auth_wrapping_gateway(
        403, {"error": "voice_calling_not_enabled"}
    )
    response = muse_client.get(f"{_base(direct_agent)}/nodes", headers=admin_headers)
    assert response.status_code == 403, response.text
    assert "voice_calling_not_enabled" in response.text


def test_single_account_404_reads_gateway_payload(muse_client, direct_agent, admin_headers, fake_gateway):
    class GatewayError(Exception):
        """Minimal 404 carrying the marker only in .payload, not in str()."""

        def __init__(self, status, payload):
            super().__init__("gateway failed")
            self.status = status
            self.payload = payload

    fake_gateway.responses["connectors.accounts"] = GatewayError(
        404, {"error": "connector does not support multiple accounts: adobe"}
    )
    response = muse_client.get(f"{_base(direct_agent)}/connectors/adobe/accounts", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["supports_multiple_accounts"] is False


@pytest.mark.parametrize(
    "path,payload",
    [
        ("nodes/n1/invoke-ack", {"invocation_id": "inv-1"}),
        ("nodes/n1/invoke-result", {"invocation_id": "inv-1"}),
        ("nodes/n1/sync", {}),
        ("artifacts/slides/rebuild", {"artifact_ref": "artifact:1"}),
        ("voice/active", {"voice_id": "avocado_v2:MAI_01"}),
    ],
)
def test_new_write_routes_require_confirmation(
    muse_client, direct_agent, admin_headers, fake_gateway, path, payload
):
    response = muse_client.post(
        f"{_base(direct_agent)}/{path}", json=payload, headers=admin_headers
    )
    assert response.status_code == 400
    assert "confirm" in response.json()["detail"]
    assert fake_gateway.calls == []


def test_node_invoke_ack_success_sends_node_and_invocation(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["nodes.invoke_ack"] = {"ok": True}
    response = muse_client.post(
        f"{_base(direct_agent)}/nodes/n1/invoke-ack",
        json={"invocation_id": "inv-1", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"ok": True}
    call = fake_gateway.calls[0]
    assert call["route"] == "nodes.invoke_ack"
    assert call["body"] == {"node_id": "n1", "invocation_id": "inv-1"}


def test_node_invoke_result_success_sends_result(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    response = muse_client.post(
        f"{_base(direct_agent)}/nodes/n1/invoke-result",
        json={"invocation_id": "inv-1", "result": {"status": "done"}, "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = fake_gateway.calls[0]
    assert call["route"] == "nodes.invoke_result"
    assert call["body"] == {
        "node_id": "n1",
        "invocation_id": "inv-1",
        "result": {"status": "done"},
    }


def test_node_sync_success_sends_node_id(muse_client, direct_agent, admin_headers, fake_gateway):
    response = muse_client.post(
        f"{_base(direct_agent)}/nodes/n1/sync", json={"confirm": True}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    call = fake_gateway.calls[0]
    assert call["route"] == "nodes.sync"
    assert call["body"] == {"node_id": "n1"}


def test_slides_rebuild_success_sends_artifact_ref(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    response = muse_client.post(
        f"{_base(direct_agent)}/artifacts/slides/rebuild",
        json={"artifact_ref": "space:abc", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = fake_gateway.calls[0]
    assert call["route"] == "artifacts.slides.rebuild"
    assert call["body"] == {"artifact_ref": "space:abc"}
    assert call["timeout"] == 180


def test_voice_active_save_success_sends_voice_id(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["voice.active_voice.save"] = {"voice_id": "avocado_v2:MAI_01"}
    response = muse_client.post(
        f"{_base(direct_agent)}/voice/active",
        json={"voice_id": "avocado_v2:MAI_01", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    call = fake_gateway.calls[0]
    assert call["route"] == "voice.active_voice.save"
    assert call["body"] == {"voice_id": "avocado_v2:MAI_01"}


def test_node_invoke_ack_gateway_403_is_mapped(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["nodes.invoke_ack"] = GatewayError(403, {"error": "forbidden"})
    response = muse_client.post(
        f"{_base(direct_agent)}/nodes/n1/invoke-ack",
        json={"invocation_id": "inv-1", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 403, response.text
    assert "403" in response.json()["detail"]


def test_slides_rebuild_gateway_403_is_mapped(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["artifacts.slides.rebuild"] = GatewayError(403, {"error": "forbidden"})
    response = muse_client.post(
        f"{_base(direct_agent)}/artifacts/slides/rebuild",
        json={"artifact_ref": "space:abc", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 403, response.text


def test_voice_active_save_403_gate_returns_chinese_message(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["voice.active_voice.save"] = GatewayError(
        403, {"error": "voice_calling_not_enabled"}
    )
    response = muse_client.post(
        f"{_base(direct_agent)}/voice/active",
        json={"voice_id": "avocado_v2:MAI_01", "confirm": True},
        headers=admin_headers,
    )
    assert response.status_code == 403, response.text
    assert "voice_calling_not_enabled" in response.json()["detail"]


def test_connectors_list_drops_oversized_consent_and_icon_fields(
    muse_client, direct_agent, admin_headers, fake_gateway
):
    fake_gateway.responses["connectors.list"] = {
        "connectors": [
            {
                "id": "c1",
                "name": "Connector One",
                "state": "connected",
                "needs_reauth": False,
                "description": "d" * 500,
                "icon_url": "data:image/png;base64," + "A" * 5000,
                "consent": [{"text": "x" * 5000}],
            }
        ]
    }
    response = muse_client.get(f"{_base(direct_agent)}/connectors", headers=admin_headers)
    assert response.status_code == 200, response.text
    row = response.json()["data"]["connectors"][0]
    assert row["id"] == "c1" and row["state"] == "connected"
    assert "consent" not in row and "icon_url" not in row
    assert len(row["description"]) == 200
