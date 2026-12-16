"""Tests for native speech, avatar identity, channel status and diagnostics routes."""

import contextlib
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.security import hash_password
from app.models import User
from app.services.muse_direct import voice_avatar_diag
from app.services.muse_direct.errors import MuseAuthError
from muse_cli.gateway import GatewayError


class V17FakeGateway:
    """Gateway double that records every call and replays canned payloads."""

    def __init__(self, json_by_method=None, raw_by_method=None):
        self.calls: list[dict] = []
        self.json_by_method = json_by_method or {}
        self.raw_by_method = raw_by_method or {}

    def _record(self, method, path_params, body, query, timeout):
        self.calls.append(
            {
                "method": method,
                "path_params": path_params or {},
                "body": body,
                "query": query or {},
                "timeout": timeout,
            }
        )

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query, timeout)
        value = self.json_by_method.get(method, {})
        if isinstance(value, Exception):
            raise value
        return value

    def request(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query, timeout)
        value = self.raw_by_method.get(method, b"")
        if isinstance(value, Exception):
            raise value
        return value

    def called(self, method: str) -> list[dict]:
        return [call for call in self.calls if call["method"] == method]


WAV_BYTES = b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 32
ZIP_BYTES = b"PK\x03\x04diagnostic-bundle"

IDENTITY_SAMPLE = {
    "name": "Nova",
    "tagline": "夜航灯塔",
    "description": "擅长长文档归纳",
    "updated_ms": 1735689600000,
}
AVATAR_SAMPLE = {
    "revision": 12,
    "avatar": {
        "display_id": "display-a",
        "active_id": "display-a",
        "features": {"voice": True, "expressions": True},
    },
    "assets": [{"id": "display-a", "name": "默认形象", "kind": "image", "selected": True}],
    "updated_ms": 1735689600000,
}
CHANNELS_SAMPLE = {
    "channels": [
        {"provider": "whatsapp", "enabled": True, "linked": True, "running": True, "status": "ok"},
        {"provider": "peer", "enabled": False, "linked": False, "running": False, "status": "off"},
    ],
    "updated_ms": 1735689600000,
}
THEMES_SAMPLE = {
    "selected_theme_id": "midnight",
    "order": ["midnight", "sakura"],
    "options": [
        {"id": "midnight", "name": "午夜", "accent": "#3370FF"},
        {"id": "sakura", "name": "樱粉", "accent": "#F769A1"},
    ],
}


@contextlib.contextmanager
def v17_session(gateway):
    """Stand-in for the pooled gateway context manager."""
    yield gateway


@pytest.fixture()
def v17_app():
    """Mount only Subagent D's router on a local app against the shared test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    from app.routes import voice_avatar_diag as routes

    app.include_router(routes.router)
    with TestClient(app) as local_client:
        yield local_client


@pytest.fixture()
def v17_agent(agent_factory):
    """Create one logged-in direct Muse agent for the route tests."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def _patch_gateway(monkeypatch, gateway):
    monkeypatch.setattr(voice_avatar_diag, "_session", lambda *_args, **_kwargs: v17_session(gateway))


def _member_headers(client):
    """Create a member account and return its bearer headers."""
    username = f"member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-password"), role="member"))
        db.commit()
    login = client.post(
        "/api/auth/login", json={"username": username, "password": "member-password"}
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def test_v17_speak_returns_audio_bytes(v17_app, v17_agent, admin_headers, monkeypatch):
    """A normal sentence streams back sniffed audio instead of JSON."""
    gateway = V17FakeGateway(raw_by_method={"voice.speak": WAV_BYTES})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/speak",
        json={"text": "今天的巡检已经完成。"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.content == WAV_BYTES
    assert response.headers["content-type"] == "audio/wav"
    assert response.headers["x-content-type-options"] == "nosniff"
    call = gateway.called("voice.speak")[0]
    assert call["body"] == {"text": "今天的巡检已经完成。"}
    assert call["path_params"] == {}


@pytest.mark.parametrize(
    "payload",
    [{"text": "   "}, {"text": "字" * 1201}],
    ids=["empty", "too-long"],
)
def test_v17_speak_rejects_invalid_text(v17_app, v17_agent, admin_headers, monkeypatch, payload):
    """Empty text and text over 1200 characters are rejected before any call."""
    gateway = V17FakeGateway(raw_by_method={"voice.speak": WAV_BYTES})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/speak", json=payload, headers=admin_headers
    )
    assert response.status_code == 400, response.text
    assert gateway.calls == []


def test_v17_speak_honours_voice_id(v17_app, v17_agent, admin_headers, monkeypatch):
    """The optional voice id is forwarded in the gateway body."""
    gateway = V17FakeGateway(raw_by_method={"voice.speak": WAV_BYTES})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/speak",
        json={"text": "收到", "voice_id": "voice-01"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert gateway.called("voice.speak")[0]["body"] == {"text": "收到", "voice_id": "voice-01"}


def test_v17_dictation_records_sample_rate_and_text(v17_app, v17_agent, admin_headers, monkeypatch):
    """Dictation forwards the whitelisted sample rate and returns the transcript."""
    gateway = V17FakeGateway(json_by_method={"voice.dictation": {"text": "帮我看看日志"}})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/dictation",
        params={"sample_rate_hz": 24000},
        files={"file": ("clip.wav", WAV_BYTES, "audio/wav")},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["text"] == "帮我看看日志"
    assert data["sample_rate_hz"] == 24000
    call = gateway.called("voice.dictation")[0]
    assert call["path_params"] == {"sample_rate_hz": "24000"}
    assert call["body"] == WAV_BYTES


def test_v17_dictation_rejects_bad_sample_rate(v17_app, v17_agent, admin_headers, monkeypatch):
    """A sample rate outside the whitelist never reaches the gateway."""
    gateway = V17FakeGateway()
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/dictation",
        params={"sample_rate_hz": 22050},
        files={"file": ("clip.wav", WAV_BYTES, "audio/wav")},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert "22050" not in response.text
    assert gateway.calls == []


def test_v17_dictation_rejects_audio_over_8mb(v17_app, v17_agent, admin_headers, monkeypatch):
    """Recordings above the 8MB ceiling fail with 413 and no gateway call."""
    gateway = V17FakeGateway()
    _patch_gateway(monkeypatch, gateway)
    oversized = b"\x00" * (voice_avatar_diag.MAX_AUDIO_BYTES + 2)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/voice/dictation",
        files={"file": ("big.wav", oversized, "audio/wav")},
        headers=admin_headers,
    )
    assert response.status_code == 413, response.text
    assert gateway.calls == []


def test_v17_profile_bundle_parses_native_sample(v17_app, v17_agent, admin_headers, monkeypatch):
    """One request returns normalized identity, avatar, channels and themes."""
    gateway = V17FakeGateway(
        json_by_method={
            "identity": IDENTITY_SAMPLE,
            "avatar.assets": AVATAR_SAMPLE,
            "channels.status": CHANNELS_SAMPLE,
            "chat.themes": THEMES_SAMPLE,
        }
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.get(
        f"/api/agents/{v17_agent['id']}/native-profile", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["identity"] == {
        "name": "Nova",
        "tagline": "夜航灯塔",
        "description": "擅长长文档归纳",
        "updated_ms": 1735689600000,
    }
    assert data["avatar"]["revision"] == 12
    assert data["avatar"]["active_id"] == "display-a"
    assert data["avatar"]["features"] == ["voice", "expressions"]
    assert data["avatar"]["assets"][0]["name"] == "默认形象"
    assert [row["provider"] for row in data["channels"]["channels"]] == ["whatsapp", "peer"]
    assert data["channels"]["channels"][0]["label"] == "WhatsApp"
    assert data["themes"]["selected_theme_id"] == "midnight"
    assert data["themes"]["options"][1]["name"] == "樱粉"
    assert data["errors"] == {}
    assert [call["method"] for call in gateway.calls] == [
        "identity",
        "avatar.assets",
        "channels.status",
        "chat.themes",
    ]


def test_v17_profile_bundle_isolates_section_failure(v17_app, v17_agent, admin_headers, monkeypatch):
    """A failing channel read keeps the other sections usable."""
    gateway = V17FakeGateway(
        json_by_method={
            "identity": IDENTITY_SAMPLE,
            "avatar.assets": AVATAR_SAMPLE,
            "channels.status": RuntimeError("channel backend down"),
            "chat.themes": THEMES_SAMPLE,
        }
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.get(
        f"/api/agents/{v17_agent['id']}/native-profile", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["identity"]["name"] == "Nova"
    assert data["channels"]["channels"] == []
    assert "channels" in data["errors"]
    assert set(data["errors"]) == {"channels"}


def test_v17_profile_bundle_surfaces_expired_login(v17_app, v17_agent, admin_headers, monkeypatch):
    """An expired Muse cookie is reported instead of being hidden as partial."""
    gateway = V17FakeGateway(
        json_by_method={"identity": MuseAuthError("Muse 登录已过期，请重新扫码")}
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.get(
        f"/api/agents/{v17_agent['id']}/native-profile", headers=admin_headers
    )
    assert response.status_code == 400, response.text
    assert "登录已过期" in response.json()["detail"]


def test_v17_chat_theme_saves_known_theme(v17_app, v17_agent, admin_headers, monkeypatch):
    """A theme from the official order is validated then saved."""
    gateway = V17FakeGateway(
        json_by_method={
            "chat.themes": THEMES_SAMPLE,
            "chat.themes.set": {"selected_theme_id": "sakura"},
        }
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/chat-theme",
        json={"theme_id": "sakura"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["selected_theme_id"] == "sakura"
    assert response.json()["data"]["saved"] is True
    assert gateway.called("chat.themes.set")[0]["body"] == {"theme_id": "sakura"}


def test_v17_chat_theme_rejects_unknown_theme(v17_app, v17_agent, admin_headers, monkeypatch):
    """A theme id outside the official order never reaches the save call."""
    gateway = V17FakeGateway(json_by_method={"chat.themes": THEMES_SAMPLE})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/chat-theme",
        json={"theme_id": "not-a-theme"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert gateway.called("chat.themes.set") == []


def test_v17_dyi_export_uses_empty_body_and_attachment(v17_app, v17_agent, admin_headers, monkeypatch):
    """The DYI export request body must stay empty and download as an attachment."""
    gateway = V17FakeGateway(raw_by_method={"dyi.export": ZIP_BYTES})
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/diagnostics/dyi-export", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.content == ZIP_BYTES
    assert response.headers["content-type"] == "application/zip"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;")
    assert "muse-dyi-export.zip" in disposition
    assert response.headers["x-content-type-options"] == "nosniff"
    call = gateway.called("dyi.export")[0]
    assert call["body"] is None
    assert call["timeout"] == 180


def test_v17_bug_report_downloads_attachment(v17_app, v17_agent, admin_headers, monkeypatch):
    """Create then stream the diagnostic bundle with safe download headers."""
    gateway = V17FakeGateway(
        json_by_method={"bug_report_logs.create": {"file_id": "abc-123"}},
        raw_by_method={"bug_report_logs.download": ZIP_BYTES},
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.post(
        f"/api/agents/{v17_agent['id']}/diagnostics/bug-report", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.content == ZIP_BYTES
    assert response.headers["x-content-type-options"] == "nosniff"
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;")
    assert "muse-bug-report-abc-123.zip" in disposition
    assert gateway.called("bug_report_logs.create")[0]["body"] == {}
    assert gateway.called("bug_report_logs.download")[0]["path_params"] == {"file_id": "abc-123"}


def test_v17_unknown_agent_returns_404(v17_app, admin_headers):
    """A missing agent id is reported as 404 before any gateway work."""
    response = v17_app.get("/api/agents/999999/native-profile", headers=admin_headers)
    assert response.status_code == 404, response.text


def test_v17_all_routes_require_admin(v17_app, v17_agent, client):
    """Every route rejects anonymous and non-admin callers."""
    agent_id = v17_agent["id"]
    cases = [
        ("post", f"/api/agents/{agent_id}/voice/speak", {"json": {"text": "测试"}}),
        ("post", f"/api/agents/{agent_id}/voice/dictation", {"files": {"file": ("a.wav", WAV_BYTES, "audio/wav")}}),
        ("get", f"/api/agents/{agent_id}/native-profile", {}),
        ("post", f"/api/agents/{agent_id}/chat-theme", {"json": {"theme_id": "midnight"}}),
        ("post", f"/api/agents/{agent_id}/diagnostics/dyi-export", {}),
        ("post", f"/api/agents/{agent_id}/diagnostics/bug-report", {}),
    ]
    member_headers = _member_headers(client)
    for method, url, kwargs in cases:
        anonymous = getattr(v17_app, method)(url, **kwargs)
        assert anonymous.status_code == 401, f"{url}: {anonymous.text}"
        forbidden = getattr(v17_app, method)(url, headers=member_headers, **kwargs)
        assert forbidden.status_code == 403, f"{url}: {forbidden.text}"


# --- Speech failure taxonomy: each upstream class keeps its own status, code and hint ---

SPEAK_URL = "/api/agents/{}/voice/speak"
SPEECH_SENTENCE = "你好，测试朗读"


def _speak(v17_app, agent, headers, monkeypatch, raw, text=SPEECH_SENTENCE, voice_id=None):
    """Post one speech request through a gateway double replaying ``raw``."""
    gateway = V17FakeGateway(raw_by_method={"voice.speak": raw})
    _patch_gateway(monkeypatch, gateway)
    payload: dict = {"text": text}
    if voice_id is not None:
        payload["voice_id"] = voice_id
    response = v17_app.post(SPEAK_URL.format(agent["id"]), json=payload, headers=headers)
    return response, gateway


def _speech_failure(response) -> dict:
    """Assert the speech error contract and return its JSON payload."""
    assert 400 <= response.status_code < 600, response.text
    assert response.headers["content-type"].startswith("application/json"), response.headers
    payload = response.json()
    assert set(payload) == {"detail", "code"}, payload
    assert isinstance(payload["detail"], str) and payload["detail"].strip()
    return payload


@pytest.mark.parametrize(
    ("raw", "status", "code"),
    [
        (GatewayError(400, '{"error":"voice_not_configured"}'), 502, "upstream_rejected"),
        (GatewayError(500, "internal"), 502, "upstream_unavailable"),
        (TimeoutError("no response for voice.speak"), 504, "timeout"),
        (MuseAuthError("Muse 登录已失效，请更新 Cookie"), 401, "muse_auth"),
        (b"", 502, "empty_audio"),
        (b'{"ok":false,"error":"tts quota exceeded"}', 502, "upstream_rejected"),
        (b"<html><body>502 Bad Gateway</body></html>", 502, "not_audio"),
        ({"error": "nope"}, 502, "not_audio"),
    ],
    ids=[
        "muse-4xx",
        "muse-5xx",
        "timeout",
        "expired-login",
        "empty-audio",
        "json-envelope",
        "html-page",
        "mapping-payload",
    ],
)
def test_v17_speak_classifies_upstream_failure(
    v17_app, v17_agent, admin_headers, monkeypatch, raw, status, code
):
    """Every speech failure class maps to its own Hub status and code."""
    response, gateway = _speak(v17_app, v17_agent, admin_headers, monkeypatch, raw)
    payload = _speech_failure(response)
    assert response.status_code == status, response.text
    assert payload["code"] == code
    assert len(gateway.called("voice.speak")) == 1


def test_v17_speak_failure_hints_never_leak_upstream_text(
    v17_app, v17_agent, admin_headers, monkeypatch
):
    """Distinct classes stay distinguishable and never echo the upstream payload."""
    cases = [
        (GatewayError(400, '{"error":"voice_not_configured"}'), ("voice_not_configured", "gateway status")),
        (GatewayError(500, "internal"), ("internal", "gateway status")),
        (TimeoutError("no response for voice.speak"), ("no response",)),
        (MuseAuthError("Muse 登录已失效，请更新 Cookie"), ("hatch_sess",)),
        (b'{"ok":false,"error":"tts quota exceeded"}', ("tts quota", "ok")),
    ]
    seen: dict[str, tuple[int, str]] = {}
    for raw, secrets in cases:
        response, _ = _speak(v17_app, v17_agent, admin_headers, monkeypatch, raw)
        payload = _speech_failure(response)
        for secret in secrets:
            assert secret not in payload["detail"]
        seen[payload["code"]] = (response.status_code, payload["detail"])
    assert len({detail for _status, detail in seen.values()}) == len(seen)
    assert {"upstream_rejected", "upstream_unavailable", "timeout", "muse_auth"} <= set(seen)


def test_v17_speak_returns_wav_for_mutable_buffer(v17_app, v17_agent, admin_headers, monkeypatch):
    """A bytearray gateway payload is normalized to audio instead of being coerced away."""
    response, _ = _speak(v17_app, v17_agent, admin_headers, monkeypatch, bytearray(WAV_BYTES))
    assert response.status_code == 200, response.text
    assert response.content == WAV_BYTES
    assert response.headers["content-type"] == "audio/wav"


def test_v17_speak_rejects_invalid_voice_id_before_call(
    v17_app, v17_agent, admin_headers, monkeypatch
):
    """A voice id that could alter the request is rejected as 400 voice_invalid."""
    response, gateway = _speak(
        v17_app, v17_agent, admin_headers, monkeypatch, WAV_BYTES, voice_id="bad voice/../id"
    )
    payload = _speech_failure(response)
    assert response.status_code == 400, response.text
    assert payload["code"] == "voice_invalid"
    assert gateway.calls == []


def test_v17_speak_unknown_agent_returns_coded_404(v17_app, admin_headers):
    """A missing agent keeps 404 while still carrying a speech code."""
    response = v17_app.post(SPEAK_URL.format(999999), json={"text": SPEECH_SENTENCE}, headers=admin_headers)
    payload = _speech_failure(response)
    assert response.status_code == 404, response.text
    assert payload["code"] == "agent_missing"


@pytest.mark.parametrize("text", ["   ", "字" * 1201], ids=["empty", "too-long"])
def test_v17_speak_text_validation_carries_code(
    v17_app, v17_agent, admin_headers, monkeypatch, text
):
    """Empty and oversized text report which limit failed, before any gateway call."""
    response, gateway = _speak(v17_app, v17_agent, admin_headers, monkeypatch, WAV_BYTES, text=text)
    payload = _speech_failure(response)
    assert response.status_code == 400, response.text
    assert payload["code"] == ("text_empty" if not text.strip() else "text_too_long")
    assert gateway.calls == []


def test_v17_speak_distinguishes_account_voice_disabled_from_auth_expired(
    v17_app, v17_agent, admin_headers, monkeypatch
):
    """Meta 403 voice_calling_not_enabled maps to 403 forbidden, not 401 muse_auth."""
    cause = GatewayError(
        403,
        '{"ok":false,"error":{"code":"voice_calling_not_enabled","message":"This speech feature is not available for this account."}}',
    )
    wrapped = MuseAuthError("Muse 登录已失效，请更新 Cookie")
    wrapped.__cause__ = cause
    response, _ = _speak(v17_app, v17_agent, admin_headers, monkeypatch, wrapped)
    payload = _speech_failure(response)
    assert response.status_code == 403, response.text
    assert payload["code"] == "forbidden"
    assert "未开通" in payload["detail"]
    assert "voice_calling_not_enabled" not in payload["detail"]


def test_v17_avatar_keeps_string_revision_and_exposes_thumbnail(
    v17_app, v17_agent, admin_headers, monkeypatch
):
    """Real avatar payloads use r_ prefixed revisions and path-based still files."""
    preview = "workspace/avatars/avatar-x-call-light-7x12.png"
    sample = {
        "revision": "r_690b01a98f87b2af",
        "avatar": {"display_id": "avatar-x", "active_id": "avatar-x", "source": "custom"},
        "assets": [
            {
                "id": "call.idle@7:12",
                "family": "call",
                "name": "idle",
                "still": {"appearances": {"light": {"files": [{"path": preview}]}}},
            }
        ],
    }
    gateway = V17FakeGateway(
        json_by_method={"avatar.assets": sample}, raw_by_method={"fs.thumbnail": b"\xff\xd8\xff\xe0"}
    )
    _patch_gateway(monkeypatch, gateway)
    response = v17_app.get(f"/api/agents/{v17_agent['id']}/native-profile", headers=admin_headers)
    assert response.status_code == 200, response.text
    avatar = response.json()["data"]["avatar"]
    assert avatar["revision"] == "r_690b01a98f87b2af"
    assert avatar["source"] == "custom"
    assert avatar["asset_count"] == 1
    assert avatar["ready_asset_count"] == 1
    assert avatar["assets"][0]["family"] == "call"
    assert avatar["assets"][0]["preview_path"] == preview

    thumb = v17_app.get(
        f"/api/agents/{v17_agent['id']}/avatar-thumbnail",
        params={"path": preview},
        headers=admin_headers,
    )
    assert thumb.status_code == 200
    assert thumb.headers["content-type"] == "image/jpeg"
    assert gateway.calls[-1]["method"] == "fs.thumbnail"
    assert gateway.calls[-1]["path_params"] == {"*path": preview}

    blocked = v17_app.get(
        f"/api/agents/{v17_agent['id']}/avatar-thumbnail",
        params={"path": "workspace/other/x.png"},
        headers=admin_headers,
    )
    assert blocked.status_code == 400

    stock = v17_app.get(f"/api/agents/{v17_agent['id']}/avatar-thumbnail", params={"path": "assets/avatar/reference/hatch-call-light-reference.png"}, headers=admin_headers)
    assert stock.status_code == 200


def test_v17_avatar_video_fields_and_proxy(v17_app, v17_agent, admin_headers, monkeypatch):
    """Animated avatar videos are exposed as whitelisted paths and streamed via fs.raw."""
    video = "assets/avatar/reference/hatch_rgba_idle_light.mp4"
    sample = {
        "revision": "r_1",
        "assets": [
            {
                "id": "status.idle",
                "name": "idle",
                "video": {
                    "appearances": {"light": {"status": "ready", "files": [{"path": video}]}},
                    "playback": {"loop": True},
                },
            }
        ],
    }
    gateway = V17FakeGateway(
        json_by_method={"avatar.assets": sample},
        raw_by_method={"fs.raw": b"\x00\x00\x00\x20ftypisom"},
    )
    _patch_gateway(monkeypatch, gateway)
    profile = v17_app.get(f"/api/agents/{v17_agent['id']}/native-profile", headers=admin_headers)
    assert profile.status_code == 200, profile.text
    asset = profile.json()["data"]["avatar"]["assets"][0]
    assert asset["video_path"] == video
    assert asset["video_loop"] is True
    response = v17_app.get(
        f"/api/agents/{v17_agent['id']}/avatar-video",
        params={"path": video},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    assert gateway.calls[-1]["method"] == "fs.raw"
    assert gateway.calls[-1]["path_params"] == {"*path": video}
    blocked = v17_app.get(
        f"/api/agents/{v17_agent['id']}/avatar-video",
        params={"path": "workspace/other/x.mp4"},
        headers=admin_headers,
    )
    assert blocked.status_code == 400
