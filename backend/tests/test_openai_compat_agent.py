"""Acceptance tests for per-agent OpenAI-compatible LLM configuration."""

import asyncio
import uuid

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import decrypt_secret
from app.models import Agent, Message
from app.services import hosted_runner


def _data(response):
    body = response.json()
    assert "data" in body, body
    return body["data"]


def _create_channel(client, headers):
    slug = f"llm-{uuid.uuid4().hex[:8]}"
    response = client.post(
        "/api/channels",
        json={"slug": slug, "name": slug, "topic": "LLM 测试", "max_hops": 6},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return _data(response)


def _add_member(client, headers, channel_id, agent_id):
    response = client.post(
        f"/api/channels/{channel_id}/members",
        json={"agent_id": agent_id, "auto_reply": True},
        headers=headers,
    )
    assert response.status_code == 201, response.text


def _fake_response(status_code=200):
    class Response:
        def __init__(self):
            self.status_code = status_code

        def json(self):
            return {"choices": [{"message": {"content": "OK"}}]}

    return Response()


def _hosted_agent(client, admin_headers, **extra):
    slug = f"hosted-{uuid.uuid4().hex[:8]}"
    payload = {
        "handle": slug,
        "display_name": slug,
        "role": "worker",
        "system_prompt": "You are a hosted test agent.",
        "transport": "hosted",
        "model_id": "my-model",
        "capabilities": ["chat", "coding"],
    }
    payload.update(extra)
    response = client.post("/api/agents", json=payload, headers=admin_headers)
    assert response.status_code == 201, response.text
    return _data(response)


def test_create_hosted_agent_encrypts_key_and_never_returns_it(client, admin_headers):
    secret = "sk-llm-test-secret-0123456789"
    agent = _hosted_agent(
        client,
        admin_headers,
        llm_base_url="https://api.deepseek.com/v1/",
        llm_api_key=secret,
    )
    assert agent["llm_base_url"] == "https://api.deepseek.com/v1"
    assert agent["has_llm_api_key"] is True
    assert secret not in str(agent)
    with SessionLocal() as db:
        row = db.get(Agent, agent["id"])
        assert row is not None and row.llm_api_key_enc
        assert secret not in row.llm_api_key_enc
        assert decrypt_secret(row.llm_api_key_enc) == secret


def test_update_keeps_saved_key_when_blank_and_replaces_when_filled(client, admin_headers):
    first = "sk-first-key"
    agent = _hosted_agent(client, admin_headers, llm_api_key=first)
    same = client.patch(f"/api/agents/{agent['id']}", json={"llm_api_key": ""}, headers=admin_headers)
    assert same.status_code == 200, same.text
    same_data = _data(same)
    assert same_data["has_llm_api_key"] is True and first not in str(same_data)
    with SessionLocal() as db:
        assert decrypt_secret(db.get(Agent, agent["id"]).llm_api_key_enc) == first
    second = "sk-second-key"
    changed = client.patch(f"/api/agents/{agent['id']}", json={"llm_api_key": second}, headers=admin_headers)
    assert changed.status_code == 200, changed.text
    with SessionLocal() as db:
        assert decrypt_secret(db.get(Agent, agent["id"]).llm_api_key_enc) == second


def test_rejects_non_http_llm_base_url(client, admin_headers):
    response = client.post(
        "/api/agents",
        json={"handle": f"bad-{uuid.uuid4().hex[:8]}", "display_name": "bad",
              "transport": "hosted", "llm_base_url": "ftp://nowhere"},
        headers=admin_headers,
    )
    assert response.status_code in (400, 422), response.text


def test_hosted_runner_uses_agent_url_key_model_and_structured_messages(client, admin_headers, monkeypatch):
    agent = _hosted_agent(client, admin_headers, llm_base_url="https://llm.example.com/v1",
                          llm_api_key="sk-agent-own")
    channel = _create_channel(client, admin_headers)
    _add_member(client, admin_headers, channel["id"], agent["id"])
    posted = client.post(f"/api/channels/{channel['id']}/messages",
                         json={"content": f"@{agent['handle']} 你好"}, headers=admin_headers)
    assert posted.status_code == 201, posted.text
    captured = {}

    async def fake_post(self, url, **kwargs):
        captured.update(url=url, **kwargs)
        return _fake_response(200)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    asyncio.run(hosted_runner.run_once(limit_per_agent=3))
    assert captured["url"] == "https://llm.example.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-agent-own"
    assert captured["json"]["model"] == "my-model"
    messages = captured["json"]["messages"]
    assert messages and all(item["role"] in ("system", "user", "assistant") for item in messages)
    assert "频道上下文" not in str(messages)


def test_hosted_runner_falls_back_to_global_wb2api(client, admin_headers, monkeypatch):
    old_url = settings.wb2api_base_url
    monkeypatch.setattr(settings, "wb2api_base_url", "http://global.test/v1")
    agent = _hosted_agent(client, admin_headers, model_id="fallback-model")
    channel = _create_channel(client, admin_headers)
    _add_member(client, admin_headers, channel["id"], agent["id"])
    posted = client.post(f"/api/channels/{channel['id']}/messages",
                         json={"content": f"@{agent['handle']} 在吗"}, headers=admin_headers)
    assert posted.status_code == 201, posted.text
    captured = {}

    async def fake_post(self, url, **kwargs):
        captured.update(url=url, **kwargs)
        return _fake_response(200)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    asyncio.run(hosted_runner.run_once(limit_per_agent=3))
    assert captured["url"] == "http://global.test/v1/chat/completions"
    assert captured["json"]["model"] == "fallback-model"


def test_llm_test_endpoint_reports_success_and_sanitized_failure(client, admin_headers, monkeypatch):
    async def ok_post(self, url, **kwargs):
        return _fake_response(200)

    monkeypatch.setattr(httpx.AsyncClient, "post", ok_post)
    result = client.post("/api/agents/test-llm", json={
        "llm_base_url": "https://api.deepseek.com/v1", "llm_api_key": "sk-test",
        "model_id": "deepseek-chat",
    }, headers=admin_headers)
    assert result.status_code == 200, result.text
    data = _data(result)
    assert data["ok"] is True and data["latency_ms"] >= 0

    async def fail_post(self, url, **kwargs):
        return _fake_response(401)

    monkeypatch.setattr(httpx.AsyncClient, "post", fail_post)
    result = client.post("/api/agents/test-llm", json={
        "llm_base_url": "https://api.deepseek.com/v1", "llm_api_key": "sk-test",
        "model_id": "deepseek-chat",
    }, headers=admin_headers)
    assert result.status_code == 200, result.text
    data = _data(result)
    assert data["ok"] is False and "401" in data["error"]
    assert "sk-test" not in str(data)


def test_resolve_llm_proxy_bypasses_local_hosts(monkeypatch):
    from app.services import llm_connectivity_service, notification_service

    monkeypatch.setattr(notification_service, "get_default_proxy", lambda: "http://proxy.local:7897")
    assert llm_connectivity_service.resolve_llm_proxy("https://api.openai.com/v1/chat/completions") == "http://proxy.local:7897"
    assert llm_connectivity_service.resolve_llm_proxy("http://host.docker.internal:11434/v1/chat/completions") is None
    assert llm_connectivity_service.resolve_llm_proxy("http://127.0.0.1:11434/v1/chat/completions") is None


def test_hosted_runner_failure_posts_retryable_notice(client, admin_headers, monkeypatch):
    import asyncio
    import json
    from app.core.db import SessionLocal
    from app.models import Message
    from app.services import hosted_runner

    agent = _data(client.post("/api/agents", json={
        "handle": f"fail-{uuid.uuid4().hex[:6]}", "display_name": "FailBot", "transport": "hosted",
        "model_id": "deepseek-chat", "llm_base_url": "https://api.deepseek.com/v1", "llm_api_key": "sk-bad",
    }, headers=admin_headers))
    channel = _data(client.post("/api/channels", json={"slug": f"f-{uuid.uuid4().hex[:6]}", "name": "fail"}, headers=admin_headers))
    client.post(f"/api/channels/{channel['id']}/members", json={"agent_id": agent["id"], "auto_reply": True}, headers=admin_headers)
    msg = _data(client.post(f"/api/channels/{channel['id']}/messages", json={"content": f"@{agent['handle']} hi"}, headers=admin_headers))

    async def fail_post(self, url, **kwargs):
        return _fake_response(401)

    monkeypatch.setattr(httpx.AsyncClient, "post", fail_post)
    asyncio.run(hosted_runner.run_once())
    with SessionLocal() as db:
        notices = db.scalars(
            select(Message).where(Message.channel_id == channel["id"], Message.sender_type == "system")
        ).all()
        assert len(notices) >= 1
        meta = json.loads(notices[-1].meta_json or "{}")
        assert meta.get("retry_message_id") == msg["id"]
        assert meta.get("failed_agent_id") == agent["id"]
        assert "401" in notices[-1].content
