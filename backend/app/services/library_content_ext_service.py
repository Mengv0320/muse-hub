"""Business layer for Phase 20f: library, memory, connectors, content ecosystem."""

from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.services.muse_direct import library_content_ext
from app.services.muse_direct.errors import MuseAuthError
from app.services.workspace_service import get_direct_agent

logger = logging.getLogger("muse.20f.library_content")

_MAX_ID = 200
CONFIRM_HINT = "属于敏感写操作，必须显式确认（confirm=true）才能执行"
_VOICE_GATES = (
    ("voice_calling_not_enabled", "当前账号未开通语音通话能力（voice_calling_not_enabled）"),
    ("voice configuration overrides are not enabled", "当前账号未开通语音配置覆盖（voice configuration overrides are not enabled）"),
)


def _exception_chain(exc: BaseException):
    """Yield the exception plus wrapped causes, nearest first, without looping."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen and len(seen) < 8:
        seen.add(id(current))
        yield current
        current = current.__cause__ or current.__context__


def _gateway_error(exc: BaseException) -> BaseException | None:
    for item in _exception_chain(exc):
        if type(item).__name__ == "GatewayError":
            return item
    return None


def _map_error(exc: BaseException) -> AppError:
    """Translate one low-level gateway failure into a coded AppError."""
    gateway = _gateway_error(exc)
    if gateway is not None:
        status = getattr(gateway, "status", -1)
        text = f"{getattr(gateway, 'payload', '')!s} {gateway!s}".lower()
        if status == 403:
            for marker, message in _VOICE_GATES:
                if marker in text:
                    return AppError(message, 403)
            return AppError("Muse 拒绝了该操作（403 门控）", 403)
        if status == 404:
            return AppError("上游 Muse 资源不存在（404）", 404)
        if status == 401:
            return AppError("Muse 登录状态失效，请重新登录该 Agent", 401)
    if any(isinstance(item, MuseAuthError) for item in _exception_chain(exc)):
        return AppError("Muse 登录状态失效，请重新登录该 Agent", 401)
    if gateway is None:
        return AppError(str(exc) or "Muse 直连调用失败", 400)
    return AppError(f"Muse 直连调用失败：{text[:300]}", 400)


async def _run(func, *args):
    """Run one blocking Meta call off the event loop, keeping explicit codes."""
    try:
        return await asyncio.to_thread(func, *args)
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - Meta protocol failures are user-visible
        raise _map_error(exc) from exc


def _clean_id(value: str, label: str) -> str:
    text = (value or "").strip()
    if not text or len(text) > _MAX_ID:
        raise AppError(f"{label} 不能为空且不能超过 {_MAX_ID} 字符", 400)
    return text


def require_confirm(confirm: bool, action: str) -> None:
    """Reject a sensitive write unless the caller explicitly confirmed it."""
    if not confirm:
        raise AppError(f"{action} {CONFIRM_HINT}", 400)


async def fs_library(db: Session, agent_id: int, preset: str, limit: int | None = None,
                     offset: int | None = None) -> dict:
    """Read one fs.library preset; only media/artifacts/recents are valid."""
    if preset not in library_content_ext.FS_PRESETS:
        raise AppError("preset 仅支持 media / artifacts / recents", 400)
    agent = get_direct_agent(db, agent_id)
    raw = await _run(library_content_ext.fs_library, agent, preset, limit, offset)
    entries = raw.get("entries") if isinstance(raw.get("entries"), list) else []
    return {"agent_id": agent_id, "preset": preset, "entries": entries,
            "has_more": bool(raw.get("has_more")), "total": raw.get("total")}


async def fs_search(db: Session, agent_id: int, path: str, name_contains: str | None,
                    extensions: list[str] | None, limit: int | None, offset: int | None) -> dict:
    """Read a structured fs.search page; paths must stay relative."""
    clean_path = (path or ".").strip() or "."
    if clean_path.startswith(("/", "\\")) or ".." in re.split(r"[/\\]", clean_path):
        raise AppError("path 必须是相对路径（不能以 / 开头，也不能包含 ..）", 400)
    if not name_contains and not extensions:
        raise AppError("至少提供 name_contains 或 extension 之一", 400)
    agent = get_direct_agent(db, agent_id)
    raw = await _run(library_content_ext.fs_search, agent, clean_path, name_contains,
                     extensions, limit, offset)
    entries = raw.get("entries") if isinstance(raw.get("entries"), list) else []
    return {"agent_id": agent_id, "path": clean_path, "entries": entries,
            "has_more": bool(raw.get("has_more")), "total": raw.get("total")}


async def memory_search(db: Session, agent_id: int, query: str) -> dict:
    """Search long-term memory chunks."""
    if not (query or "").strip():
        raise AppError("query 不能为空", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.memory_search, agent, query.strip())


async def memory_get(db: Session, agent_id: int, memory_uri: str) -> dict:
    """Read one memory chunk by memory:// URI."""
    if not (memory_uri or "").startswith("memory://"):
        raise AppError("memory_uri 必须以 memory:// 开头", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.memory_get, agent, memory_uri.strip())


async def memory_reindex(db: Session, agent_id: int, confirm: bool) -> dict:
    """Rebuild the memory index after confirmation."""
    require_confirm(confirm, "memory.reindex")
    agent = get_direct_agent(db, agent_id)
    result = await _run(library_content_ext.memory_reindex, agent)
    logger.info("20f memory.reindex agent=%s", agent_id)
    return result


async def memory_consolidate(db: Session, agent_id: int, confirm: bool) -> dict:
    """Consolidate long-term memory after confirmation."""
    require_confirm(confirm, "memory.consolidate")
    agent = get_direct_agent(db, agent_id)
    result = await _run(library_content_ext.memory_consolidate, agent)
    logger.info("20f memory.consolidate agent=%s", agent_id)
    return result


_CONNECTOR_BRIEF_KEYS = (
    "id",
    "name",
    "state",
    "needs_reauth",
    "is_custom",
    "management_kind",
    "non_confidential",
    "supports_multiple_accounts",
    "hidden_methods",
)


def _connector_brief(row: dict) -> dict:
    """Drop the megabyte-scale consent/icon fields while keeping list state."""
    brief = {key: row[key] for key in _CONNECTOR_BRIEF_KEYS if key in row}
    description = str(row.get("description") or "")
    if description:
        brief["description"] = description[:200]
    return brief


async def connectors_list(db: Session, agent_id: int) -> dict:
    """List connectors for one agent."""
    agent = get_direct_agent(db, agent_id)
    raw = await _run(library_content_ext.connectors_list, agent)
    rows = raw.get("connectors") if isinstance(raw.get("connectors"), list) else []
    rows = [_connector_brief(row) for row in rows if isinstance(row, dict)]
    return {"agent_id": agent_id, "connectors": rows, "count": len(rows)}


async def connector_permissions(db: Session, agent_id: int, connector_id: str) -> dict:
    """Read permission sections for one connector."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.connector_permissions, agent,
                      _clean_id(connector_id, "connector_id"))


async def connector_webhooks(db: Session, agent_id: int, connector_id: str) -> dict:
    """Read webhook sources for one connector."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.connector_webhooks, agent,
                      _clean_id(connector_id, "connector_id"))


def _is_single_account_404(exc: BaseException) -> bool:
    gateway = _gateway_error(exc)
    if gateway is None or getattr(gateway, "status", None) != 404:
        return False
    text = f"{getattr(gateway, 'payload', '')!s} {exc!s}".lower()
    return "connector does not support multiple accounts" in text


async def connector_accounts(db: Session, agent_id: int, connector_id: str) -> dict:
    """Read multi-account detail, turning the normal 404 into single-account mode."""
    agent = get_direct_agent(db, agent_id)
    cid = _clean_id(connector_id, "connector_id")
    try:
        raw = await asyncio.to_thread(library_content_ext.connector_accounts, agent, cid)
    except Exception as exc:  # noqa: BLE001 - normal 404 is a business answer
        if _is_single_account_404(exc):
            return {"connector_id": cid, "supports_multiple_accounts": False, "accounts": []}
        raise _map_error(exc) from exc
    accounts = raw.get("accounts") if isinstance(raw, dict) else None
    return {"connector_id": cid, "supports_multiple_accounts": True,
            "accounts": accounts if isinstance(accounts, list) else []}


async def credentials_catalog(db: Session, agent_id: int, credential_type: str,
                              cursor: str | None = None) -> dict:
    """Read the credentials catalog for one credential type."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.credentials_catalog, agent,
                      _clean_id(credential_type, "credential_type"), cursor)


async def voice_catalog(db: Session, agent_id: int, source: str | None, query: str | None,
                        gender: list[str] | None, accent: list[str] | None,
                        tone: list[str] | None, limit: int | None,
                        offset: int | None) -> dict:
    """Search the voice catalog with repeated-key filters."""
    params: dict[str, Any] = {}
    for key, value in (("source", source), ("query", query), ("limit", limit), ("offset", offset)):
        if value not in (None, ""):
            params[key] = value
    if gender:
        params["gender"] = gender
    if accent:
        params["accent"] = accent
    if tone:
        params["tone"] = tone
    agent = get_direct_agent(db, agent_id)
    raw = await _run(library_content_ext.voice_catalog, agent, params)
    voices = raw.get("voices") if isinstance(raw.get("voices"), list) else []
    return {"agent_id": agent_id, "voices": voices, "total": raw.get("total"),
            "limit": raw.get("limit"), "offset": raw.get("offset"), "current": raw.get("current")}


async def voice_catalog_filters(db: Session, agent_id: int) -> dict:
    """Read voice catalog filter options."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.voice_catalog_filters, agent)


async def voice_active(db: Session, agent_id: int) -> dict:
    """Read the currently stored voice."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.voice_active, agent)


async def voice_custom_voices(db: Session, agent_id: int) -> dict:
    """List custom voices."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.voice_custom_voices, agent)


async def voice_announcement(db: Session, agent_id: int) -> dict:
    """Read the voice announcement banner state."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.voice_announcement, agent)


async def feed_status(db: Session, agent_id: int) -> dict:
    """Read the feed status summary."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.feed_status, agent)


async def feed_list(db: Session, agent_id: int, limit: int | None, cursor: str | None) -> dict:
    """Read one page of the information feed."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.feed_list, agent, limit, cursor)


async def feed_search(db: Session, agent_id: int, q: str | None, category: str | None,
                      limit: int | None) -> dict:
    """Search the feed; q or category is mandatory upstream."""
    if not q and not category:
        raise AppError("feed 搜索必须提供 q 或 category 之一", 400)
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.feed_search, agent, q, category, limit)


async def feed_unit(db: Session, agent_id: int, unit_id: str) -> dict:
    """Read one feed unit."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.feed_unit, agent, _clean_id(unit_id, "unit_id"))


async def podcasts_feeds(db: Session, agent_id: int) -> dict:
    """List podcast feeds."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.podcasts_feeds, agent)


async def podcasts_episodes(db: Session, agent_id: int) -> dict:
    """List podcast episodes."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.podcasts_episodes, agent)


async def podcasts_feed(db: Session, agent_id: int) -> dict:
    """Read the podcast feed detail."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.podcasts_feed, agent)


async def spaces_debug_summary(db: Session, agent_id: int, slug: str) -> dict:
    """Read a Space debug summary."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.spaces_debug_summary, agent, _clean_id(slug, "slug"))


async def spaces_debug_log(db: Session, agent_id: int, slug: str) -> dict:
    """Read a Space debug log."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.spaces_debug_log, agent, _clean_id(slug, "slug"))


async def spaces_debug_invocations(db: Session, agent_id: int, slug: str) -> dict:
    """Read a Space debug invocation list."""
    agent = get_direct_agent(db, agent_id)
    return await _run(library_content_ext.spaces_debug_invocations, agent, _clean_id(slug, "slug"))


async def spaces_template_publish(db: Session, agent_id: int, slug: str, confirm: bool) -> dict:
    """Publish a shared Space template after confirmation."""
    require_confirm(confirm, "spaces.share.template.publish")
    agent = get_direct_agent(db, agent_id)
    result = await _run(library_content_ext.spaces_share_template_publish, agent,
                        _clean_id(slug, "slug"))
    logger.info("20f spaces.share.template.publish agent=%s slug=%s", agent_id, slug)
    return result


async def voice_active_save(db: Session, agent_id: int, voice_id: str, confirm: bool) -> dict:
    """保存当前音色（voice.active_voice.save，需 confirm=true）。"""
    require_confirm(confirm, "voice.active_voice.save")
    agent = get_direct_agent(db, agent_id)
    result = await _run(library_content_ext.voice_active_save, agent, _clean_id(voice_id, "voice_id"))
    logger.info("20f voice.active_voice.save agent=%s voice_id=%s", agent_id, voice_id)
    return result


async def artifacts_slides_rebuild(
    db: Session, agent_id: int, artifact_ref: str, confirm: bool
) -> dict:
    """重建一个 artifact 的幻灯片（artifacts.slides.rebuild，需 confirm=true）。"""
    require_confirm(confirm, "artifacts.slides.rebuild")
    agent = get_direct_agent(db, agent_id)
    result = await _run(
        library_content_ext.artifacts_slides_rebuild, agent, _clean_id(artifact_ref, "artifact_ref")
    )
    logger.info("20f artifacts.slides.rebuild agent=%s artifact_ref=%s", agent_id, artifact_ref)
    return result
