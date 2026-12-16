"""Semantic memory search and workspace Git history over the direct Muse gateway."""

import re
from typing import Any

from app.core.exceptions import AppError
from app.services.muse_direct.constants import WORKSPACE_PERSONA_FILES
from app.services.muse_direct.errors import MuseDirectError
from app.services.muse_direct.transport import _session

_COMMIT_RE = re.compile(r"^[a-fA-F0-9]{6,64}$")
_LIST_KEYS = ("results", "items", "hits", "list")


def _pick(item: dict, *keys: str) -> Any:
    """Return the first non-empty value among several possible gateway keys."""
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return value
    return None


def _extract_rows(payload: Any) -> list[Any]:
    """Normalize the many list envelopes Meta returns into one plain list."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in _LIST_KEYS:
            rows = payload.get(key)
            if isinstance(rows, list):
                return rows
        nested = payload.get("data")
        if isinstance(nested, (list, dict)):
            return _extract_rows(nested)
    return []


def _normalize_hit(item: dict) -> dict:
    """Flatten one memory hit into the stable fleet search contract."""
    try:
        score = float(_pick(item, "score", "similarity", "relevance") or 0.0)
    except (TypeError, ValueError):
        score = 0.0
    return {
        "id": str(_pick(item, "id", "memory_id", "chunk_id") or ""),
        "path": str(_pick(item, "path", "file", "filename", "source") or ""),
        "snippet": str(_pick(item, "snippet", "text", "content", "chunk") or ""),
        "score": score,
        "updated_at": _pick(item, "updated_at", "updatedAt", "mtime", "timestamp"),
    }


def _normalize_commit(item: dict) -> dict:
    """Flatten one git log row into the stable history contract."""
    return {
        "commit": str(_pick(item, "commit", "sha", "hash", "id") or ""),
        "message": str(_pick(item, "message", "subject", "summary", "description") or ""),
        "author": str(_pick(item, "author", "author_name", "authorName", "committer") or ""),
        "timestamp": _pick(item, "timestamp", "date", "committed_at", "committedAt", "time"),
    }


def _require_persona_path(path: str) -> str:
    """Reject any Git path outside the five persona workspace files."""
    if path not in WORKSPACE_PERSONA_FILES:
        raise AppError(f"不允许访问工作区文件：{path}", 400)
    return path


def _require_commit(commit: str) -> str:
    """Accept only hexadecimal revision ids, blocking option/flag injection."""
    clean = (commit or "").strip()
    if not _COMMIT_RE.fullmatch(clean):
        raise AppError("非法的 commit 标识", 400)
    return clean


def _call(agent, route: str, body: dict, timeout: int) -> Any:
    """Run one gateway JSON call and translate transport failures into 400s."""
    try:
        with _session(agent, slot="memory") as gateway:
            return gateway.call_json(route, body=body, timeout=timeout)
    except MuseDirectError as exc:
        raise AppError(str(exc), 400) from exc


def _extract_text(payload: Any) -> str:
    """Pull file text out of the various git.show_file response shapes."""
    if isinstance(payload, (bytes, bytearray)):
        return payload.decode("utf-8", errors="replace")
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        for key in ("content", "text", "body", "data"):
            if key in payload:
                return _extract_text(payload[key])
    return ""


def search_memory(agent, query: str, limit: int = 10) -> list[dict]:
    """Semantic-search one agent's Muse memory and normalize the hits."""
    clean = (query or "").strip()
    if not clean:
        raise AppError("搜索关键词不能为空", 400)
    raw = _call(agent, "memory.search", {"query": clean, "limit": limit}, 15)
    return [_normalize_hit(row) for row in _extract_rows(raw) if isinstance(row, dict)]


def reindex_memory(agent) -> dict:
    """Ask Meta Muse to rebuild one agent's semantic memory index."""
    raw = _call(agent, "memory.reindex", {}, 20)
    return raw if isinstance(raw, dict) else {"ok": True}


def consolidate_memory(agent) -> dict:
    """Ask Meta Muse to consolidate one agent's memory files."""
    raw = _call(agent, "memory.consolidate", {}, 30)
    return raw if isinstance(raw, dict) else {"ok": True}


def git_log(agent, path: str | None = None, limit: int = 20) -> list[dict]:
    """List workspace Git commits, optionally scoped to one persona file."""
    body: dict = {"limit": limit}
    if path:
        body["path"] = _require_persona_path(path)
    raw = _call(agent, "git.log", body, 15)
    return [_normalize_commit(row) for row in _extract_rows(raw) if isinstance(row, dict)]


def git_show_file(agent, commit: str, path: str) -> str:
    """Return one historical persona file revision after strict validation."""
    clean_path = _require_persona_path(path)
    clean_commit = _require_commit(commit)
    raw = _call(agent, "git.show_file", {"commit": clean_commit, "path": clean_path}, 15)
    return _extract_text(raw)


__all__ = [
    "search_memory",
    "reindex_memory",
    "consolidate_memory",
    "git_log",
    "git_show_file",
]
