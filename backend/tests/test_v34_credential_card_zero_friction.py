"""Tests for the cloud-browser credential-card fast path."""

import asyncio

from app.services import cloud_login_cdp, cloud_login_service


def test_parse_cookie_header_dedupes_and_keeps_first_equals():
    parsed = cloud_login_cdp._parse_cookie_header("hatch_sess=a=b; theme=dark; theme=light; bad")
    assert parsed == [("hatch_sess", "a=b"), ("theme", "light")]


def test_inject_cdp_muse_cookies_sets_cookies_and_navigates(monkeypatch):
    calls = []

    class FakeResponse:
        def json(self):
            return [{"type": "page", "webSocketDebuggerUrl": "ws://fake-cdp"}]

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url):
            return FakeResponse()

    async def fake_send(ws_url, method, params=None):
        calls.append((ws_url, method, params))
        return {}

    monkeypatch.setattr(cloud_login_cdp.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(cloud_login_cdp, "_cdp_send", fake_send)

    ok = asyncio.run(
        cloud_login_cdp.inject_cdp_muse_cookies(
            9222, "hatch_sess=secret; theme=dark", "https://agent.meta.ai/connect/browser-credentials#x"
        )
    )
    assert ok is True
    assert calls[0][1] == "Network.setCookies"
    assert {item["name"] for item in calls[0][2]["cookies"]} == {"hatch_sess", "theme"}
    assert len(calls[0][2]["cookies"]) == 4
    assert calls[1][1] == "Page.navigate"
    assert calls[1][2]["url"].endswith("browser-credentials#x")


def test_maybe_seed_cookies_decrypts_and_calls_injector(monkeypatch):
    seen = []

    async def fake_inject(port, header, url):
        seen.append((port, header, url))
        return True

    monkeypatch.setattr(cloud_login_service, "decrypt_secret", lambda value: "hatch_sess=abc")
    monkeypatch.setattr(cloud_login_service, "inject_cdp_muse_cookies", fake_inject)
    asyncio.run(cloud_login_service._maybe_seed_cookies(9222, "encrypted", "https://agent.meta.ai/x"))
    assert seen == [(9222, "hatch_sess=abc", "https://agent.meta.ai/x")]


def test_maybe_seed_cookies_skips_when_decrypt_fails(monkeypatch):
    async def boom(*args):
        raise AssertionError("injector should not be called")

    def fail_decrypt(value):
        raise ValueError("bad ciphertext")

    monkeypatch.setattr(cloud_login_service, "decrypt_secret", fail_decrypt)
    monkeypatch.setattr(cloud_login_service, "inject_cdp_muse_cookies", boom)
    asyncio.run(cloud_login_service._maybe_seed_cookies(9222, "encrypted", "https://agent.meta.ai/x"))
