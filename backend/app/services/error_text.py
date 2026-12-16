"""Human-friendly translations for network and proxy failures."""

import httpx

_TIMEOUT_TEXT = "连接 Meta 超时，建议去系统设置做网络测速或检查代理"
_CONNECT_TEXT = "无法连接 Meta 服务，请检查网络、防火墙或代理设置"
_PROXY_TEXT = "代理连接失败，请检查代理地址与端口，或暂时关闭代理"
_PROTOCOL_TEXT = "Meta 服务响应异常，请稍后重试；若持续失败请重新登录"
_GENERIC_TEXT = "操作失败，请稍后重试或去系统设置检查网络与代理"


def _exception_chain(exc: BaseException):
    """Yield an exception and its __cause__/__context__ chain once each."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        yield current
        current = current.__cause__ or current.__context__


def _gateway_status(exc: BaseException) -> int | None:
    """Return the HTTP-ish status carried by a GatewayError in the chain."""
    for item in _exception_chain(exc):
        if type(item).__name__ == "GatewayError":
            status = getattr(item, "status", None)
            if isinstance(status, int):
                return status
    return None


def is_transient_error(exc: BaseException) -> bool:
    """Return whether a (possibly wrapped) transport error deserves one retry."""
    for item in _exception_chain(exc):
        if isinstance(item, (TimeoutError, OSError, httpx.TimeoutException)):
            return True
        if type(item).__name__ in {"WebSocketClosed", "WebSocketError", "WebSocketProtocolError"}:
            return True
        status = getattr(item, "status", None)
        if isinstance(status, int) and (status == 429 or 500 <= status < 600):
            return True
    return False


def _friendly_error(exc: BaseException) -> str:
    """Translate a transport exception without echoing its raw message."""
    for item in _exception_chain(exc):
        if isinstance(item, (httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout,
                             httpx.ConnectTimeout, TimeoutError)):
            return _TIMEOUT_TEXT
        if isinstance(item, httpx.ProxyError):
            return _PROXY_TEXT
        if isinstance(item, httpx.RemoteProtocolError):
            return _PROTOCOL_TEXT
        if isinstance(item, httpx.ConnectError):
            return _CONNECT_TEXT
    status = _gateway_status(exc)
    if status is not None:
        if status == 429:
            return "Meta 服务限流，请稍后重试"
        if status == -1 or status >= 500:
            return "Meta 服务暂时不可用，请稍后重试"
        return _PROTOCOL_TEXT
    cls_name = type(exc).__name__.lower()
    raw_lower = str(exc).lower()
    if "timeout" in cls_name or "timed out" in raw_lower:
        return _TIMEOUT_TEXT
    if "proxy" in cls_name or "proxy" in raw_lower:
        return _PROXY_TEXT
    if isinstance(exc, ConnectionError) or "connect" in cls_name or "could not resolve" in raw_lower:
        return _CONNECT_TEXT
    if "protocol" in cls_name or "ssl" in cls_name or "tls" in cls_name:
        return _PROTOCOL_TEXT
    return f"{_GENERIC_TEXT}（{type(exc).__name__}）"


def _safe_error_summary(exc: BaseException, limit: int = 200) -> str:
    """Build a bounded, secret-free summary for persistence."""
    summary = f"{type(exc).__name__}：{_friendly_error(exc)}"
    return summary[:limit]


def safe_user_error(detail: str, limit: int = 120) -> str:
    """Redact URLs, proxy credentials, cookies or raw tracebacks from user-facing text."""
    import re

    clean = (detail or "").strip()
    if not clean:
        return ""
    if clean == "muse_auth_expired":
        return clean
    clean = re.sub(r"(https?|socks5h?)://\S+", "[url]", clean, flags=re.I)
    clean = re.sub(r"(hatch_sess|Bearer|sk-muse-)\S+", "[redacted]", clean, flags=re.I)
    clean = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "[host]", clean)
    clean = clean.splitlines()[0].strip()
    return clean[:limit]
