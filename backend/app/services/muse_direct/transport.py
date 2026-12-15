"""Gateway session, proxy isolation and warm-pool transport for Meta Muse."""

import contextlib
import os
import threading
import time
from typing import Any, Iterator

from app.core.config import settings
from app.core.security import decrypt_secret
from app.services.error_text import _friendly_error
from app.services.muse_direct.constants import GW_TTL_SECONDS, NO_PROXY_KEYS, PROXY_KEYS
from app.services.muse_direct.cookies import normalize_cookies
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.state import _GW_POOL, _POOL_LOCK, PROXY_LOCK


_CLOSED_ERROR_NAMES = {"WebSocketClosed", "WebSocketError", "WebSocketProtocolError"}


def _is_connection_closed(error: BaseException) -> bool:
    """Detect a dead pooled socket across direct and translated exceptions."""
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if type(current).__name__ in _CLOSED_ERROR_NAMES:
            return True
        current = current.__cause__ or current.__context__
    return False


def _gateway_closed(gateway: Any) -> bool:
    """Check the websocket flag when a Gateway exposes one."""
    ws = getattr(gateway, "ws", None)
    return bool(getattr(ws, "closed", False) or getattr(gateway, "closed", False))


@contextlib.contextmanager
def _proxy_environment(proxy: str) -> Iterator[None]:
    """Temporarily isolate proxy variables so accounts never share an IP."""
    with PROXY_LOCK:
        previous = {key: os.environ.get(key) for key in (*PROXY_KEYS, *NO_PROXY_KEYS)}
        try:
            for key in PROXY_KEYS:
                if proxy:
                    os.environ[key] = proxy
                else:
                    os.environ.pop(key, None)
            for key in NO_PROXY_KEYS:
                os.environ.pop(key, None)
            yield
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

def _is_auth_error(error: Exception) -> bool:
    """Recognize muse-cli auth failures across versions."""
    return error.__class__.__name__ == "AuthError" or getattr(error, "status", None) in (401, 403)

def _translate(error: Exception) -> None:
    """Convert muse-cli exceptions into the small bridge error surface."""
    if isinstance(error, MuseDirectError):
        raise error
    if _is_auth_error(error):
        raise MuseAuthError("Muse 登录已失效，请更新 Cookie") from error
    raise MuseDirectError(f"Meta Muse 通信失败：{_friendly_error(error)}") from error

def _open_gateway(cookies: str, proxy: str) -> Any:
    """Create one fresh authenticated muse-cli Gateway under the account proxy."""
    with _proxy_environment(proxy):
        from muse_cli.gateway import Gateway

        return Gateway(cookies)

def _acquire_pooled(key: tuple, cookies: str, proxy: str) -> tuple[threading.Lock, Any]:
    """Return a warm Gateway for key or open a fresh one when missing/expired."""
    now = time.time()
    with _POOL_LOCK:
        entry = _GW_POOL.get(key)
        if entry is not None and (now - entry[2]) < GW_TTL_SECONDS and not _gateway_closed(entry[1]):
            return entry[0], entry[1]
        if entry is not None:
            _GW_POOL.pop(key, None)
            with contextlib.suppress(Exception):
                entry[1].close()
    gw = _open_gateway(cookies, proxy)
    lock = threading.Lock()
    with _POOL_LOCK:
        _GW_POOL[key] = (lock, gw, time.time())
    return lock, gw

def _evict_pooled(key: tuple) -> None:
    """Drop and close a broken cached Gateway."""
    with _POOL_LOCK:
        entry = _GW_POOL.pop(key, None)
    if entry is not None:
        with contextlib.suppress(Exception):
            entry[1].close()

def clear_gateway_pool() -> int:
    """Close idle cached Gateways safely without interrupting in-flight libcurl calls."""
    with _POOL_LOCK:
        entries = list(_GW_POOL.values())
        _GW_POOL.clear()
    for lock, gateway, _created in entries:
        if lock.acquire(timeout=2.0):
            try:
                with contextlib.suppress(Exception):
                    gateway.close()
            finally:
                lock.release()
    return len(entries)

def _default_proxy() -> str:
    """Read the hot-reloaded DB proxy without making client imports cyclic."""
    try:
        from app.services import notification_service

        return notification_service.get_default_proxy()
    except Exception:  # noqa: BLE001 - proxy lookup is optional
        return ""

@contextlib.contextmanager
def _session(agent, slot: str = "approval", use_pool: bool = True) -> Iterator[Any]:
    """Reuse a warm per-agent Gateway when possible; evict cleanly on failure."""
    if not getattr(agent, "muse_cookie_enc", None):
        raise MuseAuthError("该智能体尚未配置 Muse Cookie")
    try:
        cookies = normalize_cookies(decrypt_secret(agent.muse_cookie_enc))
    except ValueError as error:
        raise MuseAuthError("Muse Cookie 密文无法解密") from error
    proxy = getattr(agent, "muse_proxy_url", None) or _default_proxy() or settings.muse_default_proxy
    agent_id = getattr(agent, "id", None)
    if not use_pool or agent_id is None:
        gateway = None
        try:
            gateway = _open_gateway(cookies, proxy)
            yield gateway
        except MuseDirectError:
            raise
        except Exception as error:  # noqa: BLE001
            _translate(error)
        finally:
            if gateway is not None:
                with contextlib.suppress(Exception):
                    gateway.close()
        return
    key = (agent_id, slot, agent.muse_cookie_enc, proxy)
    try:
        lock, gateway = _acquire_pooled(key, cookies, proxy)
        with lock:
            yield gateway
    except MuseDirectError:
        _evict_pooled(key)
        raise
    except Exception as error:  # noqa: BLE001
        _evict_pooled(key)
        _translate(error)


__all__ = [
    "_proxy_environment",
    "_is_auth_error",
    "_is_connection_closed",
    "_translate",
    "_open_gateway",
    "_acquire_pooled",
    "_evict_pooled",
    "clear_gateway_pool",
    "_default_proxy",
    "_session",
]
