"""Tests for Reading a direct Muse account's remaining allowance."""

from app.services import muse_direct_client

SAMPLE = {
    "subscriptionType": "FREE",
    "tier": {"tierId": "hatch_free", "name": "Muse 免费版", "tierCode": "HATCH_FREE", "isPaid": False, "rank": 0},
    "usage": {"state": "METERED", "percentUsed": 1, "resetsAt": 1797472137, "quotaStatus": "SUFFICIENT"},
    "statusSubtitle": "周限额重置时间：12月17日",
    "usageRowLabel": "免费版",
    "usageRowValueLabel": "已使用 1%",
    "topupBalance": 40000000,
    "topupTotal": 40000000,
    "topupRowLabel": "额外的使用额度",
    "topupRowValueLabel": "已使用 0%（剩余 10 亿个词元）",
    "entryPointCtaLabel": "升级",
}


def _direct_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=test-session", model_id=None)


def test_parse_subscription_action_extracts_usage():
    text = '0:{"a":"$@1","q":"","i":false}\n1:' + __import__("json").dumps(
        {"success": True, "subscription": SAMPLE}, ensure_ascii=False
    )
    parsed = muse_direct_client._parse_subscription_action(text)
    assert parsed["usage"]["percentUsed"] == 1
    assert parsed["topupBalance"] == 40000000


def test_muse_quota_route_returns_normalized_allowance(client, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)
    monkeypatch.setattr(muse_direct_client, "fetch_subscription", lambda _agent: SAMPLE)
    response = client.get(f"/api/agents/{agent['id']}/muse-quota", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["tier_name"] == "Muse 免费版"
    assert data["percent_used"] == 1
    assert data["resets_at"] == 1797472137
    assert data["topup_balance"] == 40000000
    assert data["topup_row_value_label"].startswith("已使用 0%")


def test_muse_quota_route_rejects_non_direct_agent(client, admin_headers, agent_factory):
    agent = agent_factory()
    response = client.get(f"/api/agents/{agent['id']}/muse-quota", headers=admin_headers)
    assert response.status_code == 409
    assert "Muse 直连" in response.json()["detail"]


def test_muse_quota_route_maps_expired_cookie(client, admin_headers, agent_factory, monkeypatch):
    agent = _direct_agent(agent_factory)

    def expired(_agent):
        raise muse_direct_client.MuseAuthError("expired")

    monkeypatch.setattr(muse_direct_client, "fetch_subscription", expired)
    response = client.get(f"/api/agents/{agent['id']}/muse-quota", headers=admin_headers)
    assert response.status_code == 401
    assert "Cookie" in response.json()["detail"]


def test_muse_quota_bulk_returns_rows_for_direct_agents(client, admin_headers, agent_factory, monkeypatch):
    first = _direct_agent(agent_factory)
    second = _direct_agent(agent_factory)
    agent_factory()
    monkeypatch.setattr(muse_direct_client, "fetch_subscription", lambda _agent: SAMPLE)
    response = client.get("/api/agents/muse-quotas", headers=admin_headers)
    assert response.status_code == 200, response.text
    rows = response.json()["data"]
    created = [row for row in rows if row["agent_id"] in {first["id"], second["id"]}]
    assert {row["agent_id"] for row in created} == {first["id"], second["id"]}
    assert all(row["ok"] and row["error_code"] is None for row in created)
    assert created[0]["quota"]["tier_name"] == "Muse 免费版"
    assert created[0]["quota"]["percent_used"] == 1


def test_muse_quota_bulk_keeps_cookie_failure_per_account(client, admin_headers, agent_factory, monkeypatch):
    expired_agent = _direct_agent(agent_factory)
    expired_id = expired_agent["id"]

    def expired(_agent):
        raise muse_direct_client.MuseAuthError("expired")

    monkeypatch.setattr(muse_direct_client, "fetch_subscription", expired)
    response = client.get("/api/agents/muse-quotas", headers=admin_headers)
    assert response.status_code == 200, response.text
    rows = response.json()["data"]
    row = next(item for item in rows if item["agent_id"] == expired_id)
    assert row["ok"] is False
    assert row["error_code"] == "cookie_expired"
    assert row["quota"] is None


def test_extract_action_id_from_js_finds_subscription_reference():
    chunk = (
        'let c=(0,b.createServerReference)('
        '"40c985ea28ddf1a46e03882544f090568fddef8571",'
        'b.callServer,void 0,b.findSourceMapURL,"fetchSubscriptionAction");'
    )
    assert muse_direct_client._extract_action_id_from_js(chunk) == "40c985ea28ddf1a46e03882544f090568fddef8571"
    assert muse_direct_client._extract_action_id_from_js("unrelated js") is None


def test_subscription_headers_avoid_headless_chrome():
    headers = muse_direct_client._subscription_headers("abc123")
    assert headers["Next-Action"] == "abc123"
    assert "HeadlessChrome" not in headers["sec-ch-ua"]


def test_fetch_subscription_recovers_from_stale_action_409(monkeypatch):
    from types import SimpleNamespace
    import httpx
    from app.core.security import encrypt_secret
    from app.services.muse_direct import subscription as sub_mod

    sub_mod._set_cached_action_id("0000000000000000000000000000000000000000")
    new_id = "40c985ea28ddf1a46e03882544f090568fddef8571"
    rsc = '1:' + __import__("json").dumps({"success": True, "subscription": SAMPLE}, ensure_ascii=False)
    calls: list[str] = []

    def fake_post(url, *, headers, cookies, content, timeout, follow_redirects):
        calls.append(headers["Next-Action"])
        if headers["Next-Action"] != new_id:
            return httpx.Response(409, text="Server Action unavailable.", headers={"x-nextjs-action-not-found": "1"})
        return httpx.Response(200, text=rsc)

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(sub_mod, "_discover_subscription_action_id", lambda _pairs: new_id)
    agent = SimpleNamespace(muse_cookie_enc=encrypt_secret("hatch_sess=ok"), muse_proxy_url=None)
    try:
        result = sub_mod.fetch_subscription(agent)
        assert result["usage"]["percentUsed"] == 1
        assert calls == ["0000000000000000000000000000000000000000", new_id]
        assert sub_mod._active_action_id() == new_id
    finally:
        sub_mod._set_cached_action_id(None)


def test_discover_subscription_action_id_scans_next_chunks(monkeypatch):
    import httpx
    from app.services.muse_direct import subscription as sub_mod

    html = (
        '<script src="/_next/static/immutable/chunks/aaa.js"></script>'
        '<script src="/_next/static/immutable/chunks/bbb.js"></script>'
    )
    target = "40c985ea28ddf1a46e03882544f090568fddef8571"
    chunk_hit = f'(0,b.createServerReference)("{target}",b.callServer,void 0,b.findSourceMapURL,"fetchSubscriptionAction")'

    def fake_get(url, **_kwargs):
        return httpx.Response(200, text=html)

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, url, **_kwargs):
            return httpx.Response(200, text=chunk_hit if url.endswith("bbb.js") else "console.log(1)")

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(httpx, "Client", FakeClient)
    assert sub_mod._discover_subscription_action_id({"hatch_sess": "ok"}) == target


def test_fetch_subscription_maps_forbidden_and_missing_cookie(monkeypatch):
    from types import SimpleNamespace
    import httpx
    import pytest
    from app.core.security import encrypt_secret
    from app.services.muse_direct import subscription as sub_mod

    with pytest.raises(muse_direct_client.MuseAuthError):
        sub_mod.fetch_subscription(SimpleNamespace(muse_cookie_enc=None, muse_proxy_url=None))

    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(403, text="Forbidden"))
    agent = SimpleNamespace(muse_cookie_enc=encrypt_secret("hatch_sess=ok"), muse_proxy_url=None)
    with pytest.raises(muse_direct_client.MuseDirectError, match="拒绝访问"):
        sub_mod.fetch_subscription(agent)
