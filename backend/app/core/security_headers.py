"""Baseline security response headers for every HTTP response.

The CSP hash matches the inline theme bootstrap in frontend/index.html.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send


CSP_HASH = "sha256-gs/gnGp/TajGgSThcYVLxmXoG/+uSEdXuqmMAYqvXlM="
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    f"script-src 'self' '{CSP_HASH}'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob: https:; "
    "media-src 'self' blob:; "
    "font-src 'self' data:; "
    "connect-src 'self' ws: wss:; "
    "frame-src 'self' blob:; "
    "worker-src 'self' blob:; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "X-Permitted-Cross-Domain-Policies": "none",
}


def _is_trustworthy_origin(scope: Scope) -> bool:
    """COOP is ignored by browsers on non-HTTPS, non-localhost origins."""
    if scope.get("scheme") == "https":
        return True
    headers = {key.lower(): value for key, value in scope.get("headers", [])}
    forwarded_proto = headers.get(b"x-forwarded-proto", b"").split(b",")[0].strip().lower()
    if forwarded_proto == b"https":
        return True
    hostname = headers.get(b"host", b"").decode("latin1").rsplit(":", 1)[0].lower()
    return hostname in {"localhost", "127.0.0.1", "[::1]"}


class SecurityHeadersMiddleware:
    """Attach the security headers to HTTP responses without touching bodies."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                existing = {name.lower() for name, _ in headers}
                for name, value in SECURITY_HEADERS.items():
                    if name == "Cross-Origin-Opener-Policy" and not _is_trustworthy_origin(scope):
                        continue
                    if name.lower().encode() not in existing:
                        headers.append((name.lower().encode(), value.encode()))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
