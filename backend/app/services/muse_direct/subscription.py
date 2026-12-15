"""Muse subscription and quota endpoint adapter."""

import json

import httpx

from app.core.config import settings
from app.core.security import decrypt_secret
from app.services.muse_direct.constants import MUSE_SUBSCRIPTION_ACTION_ID, MUSE_SUBSCRIPTION_BODY, MUSE_SUBSCRIPTION_PATH, MUSE_WEB_ORIGIN
from app.services.muse_direct.cookies import normalize_cookies
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.transport import _default_proxy, _proxy_environment, _translate


def _subscription_headers() -> dict[str, str]:
    """Mirror the browser fetch headers Next.js requires for a server action."""
    return {
        "Next-Action": MUSE_SUBSCRIPTION_ACTION_ID,
        "Content-Type": "text/plain;charset=UTF-8",
        "Accept": "text/x-component",
        "Origin": MUSE_WEB_ORIGIN,
        "Referer": f"{MUSE_WEB_ORIGIN}/",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "Priority": "u=1, i",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "sec-ch-ua": '"HeadlessChrome";v="149", "Chromium";v="149", "Not)A;Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-prefers-color-scheme": "light",
    }

def _parse_subscription_action(text: str) -> dict:
    """Extract the subscription object from a Next.js RSC action response."""
    for line in text.splitlines():
        if '"subscription"' not in line and '"success"' not in line:
            continue
        prefix, separator, payload = line.partition(":")
        if not separator or not prefix.strip().isdigit():
            continue
        try:
            data = json.loads(payload)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        if data.get("success") and isinstance(data.get("subscription"), dict):
            return data["subscription"]
        if data.get("error"):
            raise MuseDirectError(str(data["error"]))
    raise MuseDirectError("Muse 额度响应格式异常")

def _normalized_cookie_pairs(cookies: str) -> dict[str, str]:
    """Turn a Cookie header into the mapping httpx expects."""
    return {k.strip(): v.strip() for k, v in (item.split("=", 1) for item in cookies.split(";") if "=" in item)}

def fetch_subscription(agent) -> dict:
    """Read one account's plan and allowance from Muse's usage server action."""
    if not getattr(agent, "muse_cookie_enc", None):
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    try:
        cookies = normalize_cookies(decrypt_secret(agent.muse_cookie_enc))
    except ValueError as error:
        raise MuseAuthError("Muse Cookie 密文无法解密") from error
    pairs = _normalized_cookie_pairs(cookies)
    if not pairs:
        raise MuseAuthError("Muse Cookie 为空")
    proxy = getattr(agent, "muse_proxy_url", None) or _default_proxy() or settings.muse_default_proxy
    try:
        with _proxy_environment(proxy):
            response = httpx.post(
                f"{MUSE_WEB_ORIGIN}{MUSE_SUBSCRIPTION_PATH}",
                headers=_subscription_headers(), cookies=pairs,
                content=MUSE_SUBSCRIPTION_BODY, timeout=20.0, follow_redirects=True,
            )
    except MuseDirectError:
        raise
    except Exception as error:  # noqa: BLE001
        _translate(error)
    if response.status_code in (401, 403):
        raise MuseDirectError("Muse 额度接口拒绝访问，可能 Muse 页面版本已更新")
    if response.status_code >= 400:
        raise MuseDirectError(f"Muse 额度接口返回 HTTP {response.status_code}")
    return _parse_subscription_action(response.text)


__all__ = [
    "_subscription_headers",
    "_parse_subscription_action",
    "_normalized_cookie_pairs",
    "fetch_subscription",
]
