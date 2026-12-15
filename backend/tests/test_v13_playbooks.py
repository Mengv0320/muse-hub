"""v1.3 playbook catalogue and one-click launch tests."""

import uuid


def _data(response):
    """Return the success payload or fail with the raw response."""
    assert response.status_code in (200, 201), response.text
    return response.json()["data"]


def _channel(client, headers):
    slug = f"playbook-{uuid.uuid4().hex[:10]}"
    response = client.post(
        "/api/channels",
        json={"slug": slug, "name": slug, "topic": "playbook", "max_hops": 3},
        headers=headers,
    )
    return _data(response)


def _playbooks(client, headers):
    return _data(client.get("/api/playbooks", headers=headers))


def test_builtin_playbooks_are_seeded_once(client, admin_headers):
    from app.services.playbook_catalog import BUILTIN_PLAYBOOKS

    names = {item["name"] for item in _playbooks(client, admin_headers)}
    assert {"研发→审计闭环", "深度调研→结构化简报", "故障排查→运维复核", "需求→上线全流程", "Bug 修复闭环"} <= names
    builtin = [item for item in _playbooks(client, admin_headers) if item["builtin"]]
    assert len(builtin) == len(BUILTIN_PLAYBOOKS)
    assert all(len(item["steps"]) >= 2 for item in builtin)


def test_builtin_playbooks_use_icon_keys_and_role_tags():
    from app.services.playbook_catalog import BUILTIN_PLAYBOOKS

    known_roles = {"pm", "architect", "developer", "auditor", "qa", "ops", "researcher", "writer"}
    for book in BUILTIN_PLAYBOOKS:
        assert book["icon"].isascii() and book["icon"].isalpha(), book["icon"]
        for step in book["steps"]:
            assert set(step["required_tags"]) <= known_roles, step
            assert "{topic}" in step["instruction"], step


def test_outdated_builtin_row_is_refreshed(client, admin_headers):
    from sqlalchemy import text

    from app.core.db import SessionLocal

    with SessionLocal() as db:
        db.execute(text("UPDATE playbooks SET icon = '🛠️' WHERE name = '研发→审计闭环'"))
        db.commit()
    book = next(item for item in _playbooks(client, admin_headers) if item["name"] == "研发→审计闭环")
    assert book["icon"] == "code"


def test_custom_playbook_create_list_delete(client, admin_headers):
    name = f"自定义剧本-{uuid.uuid4().hex[:6]}"
    payload = {
        "name": name, "description": "两步自定义链", "icon": "book",
        "steps": [
            {"title": "第一步", "instruction": "先做 {topic}", "required_tags": ["developer"]},
            {"title": "第二步", "instruction": "再验 {topic}", "required_tags": ["auditor"], "review_mode": "human"},
        ],
    }
    created = _data(client.post("/api/playbooks", json=payload, headers=admin_headers))
    assert created["builtin"] is False
    assert [step["title"] for step in created["steps"]] == ["第一步", "第二步"]
    assert created["steps"][1]["review_mode"] == "human"
    duplicate = client.post("/api/playbooks", json=payload, headers=admin_headers)
    assert duplicate.status_code == 409
    assert name in {item["name"] for item in _playbooks(client, admin_headers)}
    deleted = _data(client.delete(f"/api/playbooks/{created['id']}", headers=admin_headers))
    assert deleted["deleted"] is True
    assert name not in {item["name"] for item in _playbooks(client, admin_headers)}
    assert client.delete(f"/api/playbooks/{created['id']}", headers=admin_headers).status_code == 404


def test_builtin_playbook_cannot_be_deleted(client, admin_headers):
    builtin = next(item for item in _playbooks(client, admin_headers) if item["builtin"])
    response = client.delete(f"/api/playbooks/{builtin['id']}", headers=admin_headers)
    assert response.status_code == 409


def test_launch_builds_dependency_chain(client, admin_headers):
    channel = _channel(client, admin_headers)
    book = next(item for item in _playbooks(client, admin_headers) if item["name"] == "研发→审计闭环")
    chain = _data(client.post(
        f"/api/playbooks/{book['id']}/launch",
        json={"channel_id": channel["id"], "topic": "支付回调幂等修复"},
        headers=admin_headers,
    ))
    assert len(chain) == 2
    first, second = chain
    assert first["depends_on_task_id"] is None
    assert second["depends_on_task_id"] == first["id"]
    assert first["status"] == "pending"
    assert second["status"] == "pending"
    assert second["required_tags"] == ["auditor"]
    assert "支付回调幂等修复" in second["title"]
    detail = _data(client.get(f"/api/tasks/{second['id']}", headers=admin_headers))
    assert "blocked_by_dependency" in [event["event_type"] for event in detail["events"]]


def test_launch_ops_playbook_marks_human_review(client, admin_headers):
    channel = _channel(client, admin_headers)
    book = next(item for item in _playbooks(client, admin_headers) if item["name"] == "故障排查→运维复核")
    chain = _data(client.post(
        f"/api/playbooks/{book['id']}/launch",
        json={"channel_id": channel["id"], "topic": "数据库连接池耗尽"},
        headers=admin_headers,
    ))
    assert chain[1]["review_mode"] == "human"
    assert chain[1]["depends_on_task_id"] == chain[0]["id"]


def test_launch_unknown_playbook_returns_404(client, admin_headers):
    channel = _channel(client, admin_headers)
    response = client.post(
        "/api/playbooks/999999/launch",
        json={"channel_id": channel["id"], "topic": "不存在"},
        headers=admin_headers,
    )
    assert response.status_code == 404
