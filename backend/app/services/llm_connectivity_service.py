"""Connectivity checks for OpenAI-compatible LLM endpoints."""

from __future__ import annotations

import time
from urllib.parse import urlsplit

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError, NotFoundError
from app.core.security import decrypt_secret
from app.models import Agent
from app.schemas.agent import LlmTestOut, LlmTestRequest
from app.services import notification_service

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "host.docker.internal"})


def normalize_llm_base_url(value: str | None) -> str | None:
    """Strip a base URL and allow only HTTP(S) without control characters."""
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise AppError("LLM Base URL 不能包含控制字符")
    if not cleaned.startswith(("http://", "https://")) or len(cleaned.split("://", 1)[1]) == 0:
        raise AppError("LLM Base URL 只支持 http:// 或 https://")
    return cleaned.rstrip("/")


def chat_completions_url(base_url: str) -> str:
    """Append the OpenAI chat-completions path once."""
    clean = base_url.rstrip("/")
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def _sanitized_error(status_code: int) -> str:
    """Map upstream statuses to safe, actionable text."""
    if status_code in (401, 402):
        return f"API Key 无效或余额不足 (HTTP {status_code})"
    if status_code == 429:
        return "上游触发限流 (HTTP 429)"
    if status_code >= 500:
        return f"上游服务错误 (HTTP {status_code})"
    return f"上游请求失败 (HTTP {status_code})"


def resolve_llm_proxy(url: str, agent_proxy: str | None = None) -> str | None:
    """Use per-agent or global proxy for remote APIs while bypassing local hosts (e.g. Ollama)."""
    host = (urlsplit(url).hostname or "").lower()
    if host in _LOCAL_HOSTS or host.endswith(".local"):
        return None
    proxy = (agent_proxy or notification_service.get_default_proxy() or settings.muse_default_proxy or "").strip()
    return proxy or None


def _probe_key(db: Session, payload: LlmTestRequest) -> str:
    """Use the typed key first, otherwise decrypt the saved agent key."""
    if payload.llm_api_key:
        return payload.llm_api_key.strip()
    if payload.agent_id is not None:
        agent = db.get(Agent, payload.agent_id)
        if agent is None:
            raise NotFoundError(f"智能体 {payload.agent_id} 不存在")
        if agent.llm_api_key_enc:
            return decrypt_secret(agent.llm_api_key_enc)
    return ""


def _probe_body(model_id: str) -> dict:
    """Send the smallest useful chat-completions probe."""
    return {
        "model": model_id,
        "messages": [{"role": "user", "content": "Reply with OK"}],
        "max_tokens": 8,
    }


def _reply_preview(response: httpx.Response) -> str:
    """Return a short assistant reply without trusting its shape."""
    try:
        data = response.json()
        choices = data.get("choices") or []
        message = (choices[0].get("message") or {}) if choices else {}
        content = message.get("content", "")
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        return str(content or "").strip()[:120]
    except Exception:
        return ""


async def test_llm_connection(db: Session, payload: LlmTestRequest) -> LlmTestOut:
    """Probe a chat-completions endpoint and return a sanitized result."""
    started = time.perf_counter()
    base_url = normalize_llm_base_url(payload.llm_base_url)
    if base_url is None:
        raise AppError("请填写 LLM Base URL")
    url = chat_completions_url(base_url)
    api_key = _probe_key(db, payload)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    proxy = resolve_llm_proxy(url)
    client_kwargs: dict = {"timeout": 15.0}
    if proxy:
        client_kwargs["proxy"] = proxy
    try:
        async with httpx.AsyncClient(**client_kwargs) as client:
            response = await client.post(url, json=_probe_body(payload.model_id), headers=headers)
        latency_ms = int((time.perf_counter() - started) * 1000)
        if response.status_code >= 400:
            return LlmTestOut(ok=False, latency_ms=latency_ms,
                              error=_sanitized_error(response.status_code))
        return LlmTestOut(ok=True, latency_ms=latency_ms,
                          reply_preview=_reply_preview(response))
    except httpx.TimeoutException:
        return LlmTestOut(ok=False, latency_ms=15000,
                          error="连接超时，请检查 Base URL 或网络")
    except httpx.HTTPError:
        return LlmTestOut(ok=False, latency_ms=int((time.perf_counter() - started) * 1000),
                          error="连接失败，请检查 Base URL 或网络")
