"""Muse subscription and quota endpoint adapter."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import threading

import httpx

from app.core.config import settings
from app.core.security import decrypt_secret
from app.services.muse_direct.constants import (
    MUSE_SUBSCRIPTION_ACTION_ID,
    MUSE_SUBSCRIPTION_BODY,
    MUSE_SUBSCRIPTION_PATH,
    MUSE_WEB_ORIGIN,
)
from app.services.muse_direct.cookies import normalize_cookies
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.transport import _default_proxy, _proxy_environment, _translate

_ACTION_LOCK = threading.Lock()
_CACHED_ACTION_ID: str | None = None
_CHUNK_RE = re.compile(r'/_next/static/[^"\'\s<>]+\.js')
_ACTION_REF_RE = re.compile(
    r'createServerReference\)?\(\s*["\']([0-9a-f]{32,64})["\'][^)]{0,200}["\']fetchSubscriptionAction["\']'
)
_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)


def _active_action_id() -> str:
    """Return the runtime-cached subscription Server Action ID or the default."""
    with _ACTION_LOCK:
        return _CACHED_ACTION_ID or MUSE_SUBSCRIPTION_ACTION_ID


def _set_cached_action_id(action_id: str | None) -> None:
    """Update or clear the runtime-cached subscription Server Action ID."""
    global _CACHED_ACTION_ID
    with _ACTION_LOCK:
        _CACHED_ACTION_ID = action_id


def _subscription_headers(action_id: str | None = None) -> dict[str, str]:
    """Mirror the browser fetch headers Next.js requires for a server action."""
    return {
        "Next-Action": action_id or _active_action_id(),
        "Content-Type": "text/plain;charset=UTF-8",
        "Accept": "text/x-component",
        "Origin": MUSE_WEB_ORIGIN,
        "Referer": f"{MUSE_WEB_ORIGIN}/",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "Priority": "u=1, i",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "User-Agent": _BROWSER_UA,
        "sec-ch-ua": '"Google Chrome";v="135", "Chromium";v="135", "Not-A.Brand";v="8"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        "sec-ch-prefers-color-scheme": "light",
    }


def _extract_action_id_from_js(text: str) -> str | None:
    """Extract the Next.js Server Action hash for fetchSubscriptionAction."""
    match = _ACTION_REF_RE.search(text or "")
    return match.group(1) if match else None


def _is_stale_action_response(response: httpx.Response) -> bool:
    """Detect Next.js responses caused by a rotated Server Action hash."""
    if response.headers.get("x-nextjs-action-not-found") == "1":
        return True
    return response.status_code in (404, 409)


def _scan_chunk_for_action(client: httpx.Client, chunk_path: str, stop: threading.Event) -> str | None:
    """Fetch one Next.js JS chunk and look for fetchSubscriptionAction."""
    if stop.is_set():
        return None
    try:
        resp = client.get(f"{MUSE_WEB_ORIGIN}{chunk_path}", headers={"User-Agent": _BROWSER_UA})
    except Exception:  # noqa: BLE001
        return None
    if resp.status_code != 200:
        return None
    found = _extract_action_id_from_js(resp.text)
    if found:
        stop.set()
    return found


def _discover_subscription_action_id(pairs: dict[str, str]) -> str | None:
    """Load the authenticated Muse page and locate the live Server Action ID."""
    resp = httpx.get(
        f"{MUSE_WEB_ORIGIN}{MUSE_SUBSCRIPTION_PATH}",
        cookies=pairs,
        headers={"User-Agent": _BROWSER_UA},
        timeout=15.0,
        follow_redirects=True,
    )
    if resp.status_code != 200:
        return None
    inline = _extract_action_id_from_js(resp.text)
    if inline:
        return inline
    chunks = sorted(set(_CHUNK_RE.findall(resp.text)))
    if not chunks:
        return None
    stop = threading.Event()
    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(_scan_chunk_for_action, client, ch, stop) for ch in chunks]
            for fut in as_completed(futures):
                found = fut.result()
                if found:
                    return found
    return None


def _post_subscription(pairs: dict[str, str], action_id: str) -> httpx.Response:
    """Send one Next.js Server Action POST for the account subscription."""
    return httpx.post(
        f"{MUSE_WEB_ORIGIN}{MUSE_SUBSCRIPTION_PATH}",
        headers=_subscription_headers(action_id),
        cookies=pairs,
        content=MUSE_SUBSCRIPTION_BODY,
        timeout=20.0,
        follow_redirects=True,
    )


def _refresh_and_retry(pairs: dict[str, str], failed_id: str) -> httpx.Response | None:
    """Discover a rotated Server Action ID once and retry the POST request."""
    global _CACHED_ACTION_ID
    with _ACTION_LOCK:
        cached = _CACHED_ACTION_ID
        if cached and cached != failed_id:
            new_id = cached
        else:
            new_id = _discover_subscription_action_id(pairs)
            if not new_id or new_id == failed_id:
                return None
            _CACHED_ACTION_ID = new_id
    return _post_subscription(pairs, new_id)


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


def _decrypt_cookie_pairs(agent) -> dict[str, str]:
    """Decrypt and parse an agent's Muse cookie string into a dict."""
    if not getattr(agent, "muse_cookie_enc", None):
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    try:
        cookies = normalize_cookies(decrypt_secret(agent.muse_cookie_enc))
    except ValueError as error:
        raise MuseAuthError("Muse Cookie 密文无法解密") from error
    pairs = _normalized_cookie_pairs(cookies)
    if not pairs:
        raise MuseAuthError("Muse Cookie 为空")
    return pairs


def fetch_subscription(agent) -> dict:
    """Read one account's plan and allowance from Muse's usage server action."""
    pairs = _decrypt_cookie_pairs(agent)
    proxy = getattr(agent, "muse_proxy_url", None) or _default_proxy() or settings.muse_default_proxy
    try:
        with _proxy_environment(proxy):
            action_id = _active_action_id()
            response = _post_subscription(pairs, action_id)
            if _is_stale_action_response(response):
                retried = _refresh_and_retry(pairs, action_id)
                if retried is not None:
                    response = retried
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
    "_extract_action_id_from_js",
    "_discover_subscription_action_id",
    "_set_cached_action_id",
    "fetch_subscription",
]
