"""Muse native invite-code endpoint adapter."""

import httpx

from app.core.config import settings
from app.core.security import decrypt_secret
from app.services.muse_direct.constants import MUSE_WEB_ORIGIN
from app.services.muse_direct.cookies import normalize_cookies
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.transport import _default_proxy, _proxy_environment

MUSE_INVITE_PATH = "/api/hatch/invite"


def _invite_headers(cookies: str) -> dict[str, str]:
    """Mirror the browser request Muse uses to load or generate an invite code."""
    return {
        "Accept": "application/json",
        "Cookie": cookies,
        "Origin": MUSE_WEB_ORIGIN,
        "Referer": f"{MUSE_WEB_ORIGIN}/invite",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    }


def _agent_cookies(agent) -> str:
    """Decrypt and normalize the account cookie before calling Muse."""
    if not getattr(agent, "muse_cookie_enc", None):
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    try:
        cookies = normalize_cookies(decrypt_secret(agent.muse_cookie_enc))
    except ValueError as error:
        raise MuseAuthError("Muse Cookie 密文无法解密") from error
    if not cookies:
        raise MuseAuthError("Muse Cookie 为空")
    return cookies


def _request_invite(agent, generate: bool) -> dict:
    """Call Muse's native invite endpoint and return its JSON object."""
    cookies = _agent_cookies(agent)
    proxy = getattr(agent, "muse_proxy_url", None) or _default_proxy() or settings.muse_default_proxy
    method = "POST" if generate else "GET"
    response: httpx.Response
    try:
        with _proxy_environment(proxy):
            response = httpx.request(
                method,
                f"{MUSE_WEB_ORIGIN}{MUSE_INVITE_PATH}",
                headers=_invite_headers(cookies),
                timeout=20.0,
                follow_redirects=True,
            )
    except MuseDirectError:
        raise
    except Exception as error:  # noqa: BLE001
        from app.services.muse_direct.transport import _translate

        _translate(error)
        raise AssertionError("unreachable") from error
    if response.status_code in (401, 403):
        raise MuseAuthError("Muse 登录已失效，请更新 Cookie")
    if response.status_code >= 400:
        raise MuseDirectError(f"Muse 邀请接口返回 HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as error:
        raise MuseDirectError("Muse 邀请接口返回格式异常") from error
    if not isinstance(payload, dict):
        raise MuseDirectError("Muse 邀请接口返回格式异常")
    return payload


def _text(payload: dict, key: str) -> str | None:
    value = payload.get(key)
    return value if isinstance(value, str) else None


def _integer(payload: dict, key: str) -> int | None:
    value = payload.get(key)
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _normalized_reward(payload: dict) -> dict | None:
    reward = payload.get("reward")
    if not isinstance(reward, dict):
        return None
    title, body = _text(reward, "title"), _text(reward, "body")
    return {"title": title, "body": body} if title or body else None


def normalize_invite(payload: dict) -> dict:
    """Keep only the stable invite fields Muse Hub needs to render and copy."""
    max_uses = _integer(payload, "max_uses")
    use_count = _integer(payload, "use_count")
    remaining = _integer(payload, "uses_remaining")
    if remaining is None and max_uses is not None and use_count is not None:
        remaining = max_uses - use_count
    return {
        "invite_state": _text(payload, "invite_state"),
        "code": _text(payload, "code"),
        "invite_link": _text(payload, "invite_link"),
        "max_uses": max_uses,
        "use_count": use_count,
        "uses_remaining": remaining,
        "share_text": _text(payload, "share_text"),
        "story_share_text": _text(payload, "story_share_text"),
        "can_share_to_story": bool(payload.get("can_share_to_story")),
        "has_redeemed_invite_code": bool(payload.get("has_redeemed_invite_code")),
        "title": _text(payload, "title"),
        "subtitle": _text(payload, "subtitle"),
        "reward": _normalized_reward(payload),
    }


def fetch_invite(agent, generate: bool = False) -> dict:
    """Read one account's native Muse invite, optionally generating the code."""
    return normalize_invite(_request_invite(agent, generate))


__all__ = ["normalize_invite", "fetch_invite"]
