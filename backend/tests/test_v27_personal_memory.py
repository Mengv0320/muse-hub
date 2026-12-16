"""v2.7 owner-level personal memory: one profile shared by every agent."""

import uuid
from types import SimpleNamespace

from app.services.muse_direct_runtime import prompting


def _channel(client, headers):
    slug = f"pmem-{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/channels", json={"slug": slug, "name": slug, "topic": "personal memory"}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_personal_memory_crud_and_channel_context(client, admin_headers):
    created = client.post(
        "/api/personal-memories", headers=admin_headers,
        json={"category": "preference", "content": "所有回复先给结论，再给依据。", "pinned": True},
    )
    assert created.status_code == 201, created.text
    memory = created.json()["data"]
    assert memory["category"] == "preference"

    listed = client.get("/api/personal-memories", headers=admin_headers)
    assert listed.status_code == 200, listed.text
    assert any(row["id"] == memory["id"] for row in listed.json()["data"]["items"])

    channel = _channel(client, admin_headers)
    bundle = client.get(f"/api/channels/{channel['id']}/context", headers=admin_headers)
    assert bundle.status_code == 200, bundle.text
    assert any(row["content"] == "所有回复先给结论，再给依据。" for row in bundle.json()["data"]["personal_memory"])

    updated = client.patch(
        f"/api/personal-memories/{memory['id']}", headers=admin_headers,
        json={"content": "所有回复先给结论，并使用北京时间。", "pinned": False},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["pinned"] is False
    assert "北京时间" in updated.json()["data"]["content"]

    deleted = client.delete(f"/api/personal-memories/{memory['id']}", headers=admin_headers)
    assert deleted.status_code == 200, deleted.text
    remaining = client.get("/api/personal-memories", headers=admin_headers).json()["data"]["items"]
    assert all(row["id"] != memory["id"] for row in remaining)


def _prompt_context(channel_type: str) -> dict:
    return {
        "channel_type": channel_type, "channel_id": 1, "channel_name": "测试频道",
        "summary": None, "tier1": [], "tier2": [], "tier3": [],
        "personal_memory": [{"category": "rule", "content": "永远用中文回答，先给结论。"}],
    }


def test_personal_memory_is_injected_into_every_prompt(monkeypatch):
    from app.core.config import settings

    agent = SimpleNamespace(
        id=7, handle="muse", display_name="Muse", role="worker", transport="muse_direct",
        persona_synced_at=object(), system_prompt=None,
    )
    trigger = SimpleNamespace(id=1, content="在吗", sender_name="主人")
    task = SimpleNamespace(id=None, title="", instruction="")
    # When context_pull_enabled=True and synced, zero extra memory is repeated per message
    monkeypatch.setattr(settings, "context_pull_enabled", True)
    assert prompting._build_prompt(agent, task, trigger, _prompt_context("dm")) == "在吗"
    assert prompting._build_prompt(agent, task, trigger, _prompt_context("group")) == "[测试频道·1] 主人：在吗"
    # When context_pull_enabled=False, legacy personal memory injection still works
    monkeypatch.setattr(settings, "context_pull_enabled", False)
    for channel_type in ("group", "dm"):
        prompt = prompting._build_prompt(agent, task, trigger, _prompt_context(channel_type))
        assert "【主人长期记忆（所有 Agent 共用）】" in prompt
        assert "永远用中文回答，先给结论。" in prompt


def test_personal_memory_also_in_zero_persona_fallback_prompt():
    agent = SimpleNamespace(
        id=7, handle="muse", display_name="Muse", role="worker", transport="muse_direct",
        persona_synced_at=None, system_prompt="",
    )
    trigger = SimpleNamespace(id=1, content="在吗", sender_name="主人")
    task = SimpleNamespace(id=None, title="", instruction="")
    prompt = prompting._build_prompt(agent, task, trigger, _prompt_context("group"))
    assert "【主人长期记忆（所有 Agent 共用）】" in prompt
    assert prompt.count("【主人长期记忆（所有 Agent 共用）】") == 1
