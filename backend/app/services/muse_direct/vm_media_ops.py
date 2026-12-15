"""VM media, library browsing and browser clipboard primitives for Meta Muse."""

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from app.services.muse_direct.errors import MuseDirectError
from app.services.muse_direct.files import _normalize_vm_path
from app.services.muse_direct.transport import _session

_PREVIEW_SHA_RE = re.compile(r"^[a-fA-F0-9]{16,64}$")
_TASK_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
_MAX_CLIPBOARD_CHARS = 16384


def sniff_image_mime(data: bytes) -> str:
    """Detect webp/jpeg/png bytes without trusting extension or Content-Type."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return "image/webp"


def _to_int(value: Any, default: int = 0) -> int:
    """Coerce gateway numbers without letting one bad row break a whole library."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _rows_from(result: Any) -> list[dict]:
    """Accept the list shapes returned by fs.library and fs.search."""
    if isinstance(result, list):
        return [row for row in result if isinstance(row, dict)]
    if not isinstance(result, dict):
        return []
    rows = result.get("entries") or result.get("files") or result.get("items")
    if not isinstance(rows, list) and isinstance(result.get("data"), dict):
        nested = result["data"]
        rows = nested.get("entries") or nested.get("files") or nested.get("items")
    if not isinstance(rows, list) and isinstance(result.get("data"), list):
        rows = result["data"]
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _normalize_library_row(item: dict) -> dict | None:
    """Normalize one library row and hide dotfiles or empty names."""
    raw_path = str(item.get("path") or item.get("sandbox_path") or "").strip().replace("\\", "/")
    parts = [part for part in raw_path.split("/") if part]
    if any(part == ".." for part in parts):
        return None
    raw_path = "/".join(parts)
    name = str(item.get("name") or raw_path.rsplit("/", 1)[-1]).strip()
    if not name or name.startswith(".") or any(part.startswith(".") for part in parts):
        return None
    media = item.get("media") if isinstance(item.get("media"), dict) else {}
    raw_kind = str(item.get("kind") or media.get("kind") or item.get("type") or "file").lower()
    is_dir = bool(item.get("is_dir") or raw_kind in ("dir", "directory", "folder"))
    return {
        "name": name,
        "path": raw_path,
        "size": _to_int(item.get("size")),
        "kind": "dir" if is_dir else (raw_kind or "file"),
        "modified_at": item.get("modified_at") or item.get("modifiedAt") or item.get("mtime")
        or _iso_from_ms(item.get("modified_ms")),
    }


def _iso_from_ms(value: Any) -> str | None:
    """Convert Muse library modified_ms into an ISO timestamp for sorting."""
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(_to_int(value) / 1000, tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def stat_vm_file(agent, path: str) -> dict | None:
    """Return file kind and size, or None when the gateway cannot stat it."""
    clean = _normalize_vm_path(path)
    try:
        with _session(agent, slot="approval") as gateway:
            result = gateway.call_json("fs.stat", body={"path": clean}, timeout=10)
    except Exception:  # noqa: BLE001 - best-effort metadata lookup
        return None
    if not isinstance(result, dict):
        return None
    raw_kind = str(result.get("kind") or result.get("type") or "")
    is_dir = bool(result.get("is_dir") or raw_kind in ("dir", "directory", "folder"))
    return {"kind": "dir" if is_dir else (raw_kind or "file"), "size": _to_int(result.get("size"))}


def get_vm_thumbnail(agent, path: str) -> tuple[bytes, str]:
    """Fetch one VM thumbnail and sniff its real image MIME type."""
    clean = _normalize_vm_path(path)
    with _session(agent, slot="approval") as gateway:
        raw = gateway.request("fs.thumbnail", path_params={"*path": clean}, timeout=15)
    data = bytes(raw or b"")
    if not data:
        raise MuseDirectError("缩略图不存在")
    return data, sniff_image_mime(data)


def list_vm_library(agent, limit: int = 40, query: str | None = None) -> list[dict]:
    """List or search the VM artifact library, filtering dotfiles."""
    size = max(1, min(int(limit or 40), 100))
    term = (query or "").strip()[:200]
    method = "fs.search" if term else "fs.library"
    body = {"path": ".", "name": {"contains": term}, "limit": size} if term else {"preset": "media", "limit": size}
    with _session(agent, slot="approval") as gateway:
        result = gateway.call_json(method, body=body, timeout=15)
    rows = (_normalize_library_row(item) for item in _rows_from(result))
    return [row for row in rows if row is not None]


def _validate_task_id(task_id: str) -> str:
    task = (task_id or "").strip()
    if not _TASK_ID_RE.fullmatch(task):
        raise MuseDirectError("非法的浏览器任务 ID")
    return task


def paste_browser_clipboard(agent, task_id: str, text: str, takeover_id: str | None = None) -> dict:
    """Paste text into a browser task clipboard with an idempotency key."""
    task = _validate_task_id(task_id)
    if not isinstance(text, str) or not 1 <= len(text) <= _MAX_CLIPBOARD_CHARS:
        raise MuseDirectError("剪贴板文本长度必须在 1 到 16384 字符之间")
    operation_id = str(uuid.uuid4())
    body = {
        "operation_id": operation_id,
        "expected_takeover_id": takeover_id or "",
        "text": text,
    }
    with _session(agent, slot="approval") as gateway:
        result = gateway.call_json(
            "browser_task.clipboard.paste",
            path_params={"task_id": task},
            body=body,
            timeout=15,
        )
    payload = result if isinstance(result, dict) else {}
    return {**payload, "operation_id": operation_id}


def copy_browser_clipboard(agent, task_id: str, takeover_id: str | None = None) -> dict:
    """Read the browser task clipboard and return its outcome and text."""
    task = _validate_task_id(task_id)
    body = {"operation_id": str(uuid.uuid4()), "expected_takeover_id": takeover_id or ""}
    with _session(agent, slot="approval") as gateway:
        result = gateway.call_json(
            "browser_task.clipboard.copy",
            path_params={"task_id": task},
            body=body,
            timeout=15,
        )
    payload = result if isinstance(result, dict) else {}
    return {"outcome": str(payload.get("outcome") or "copied"), "text": str(payload.get("text") or "")}


def _site_meta(task: dict) -> dict:
    site = task.get("current_site") if isinstance(task.get("current_site"), dict) else {}
    url = str(site.get("url") or task.get("current_url") or "")
    domain = str(site.get("domain") or "").strip() or url.split("://", 1)[-1].split("/", 1)[0]
    title = str(site.get("page_title") or task.get("page_title") or "").strip()
    return {"domain": domain, "page_title": title}


def _preview_sha(task: dict) -> str:
    preview = task.get("preview") if isinstance(task.get("preview"), dict) else {}
    candidates = (
        preview.get("sha256"),
        task.get("preview_sha256"),
        task.get("screenshot_sha256"),
        task.get("sha256"),
    )
    for value in candidates:
        sha = str(value or "").strip()
        if _PREVIEW_SHA_RE.fullmatch(sha):
            return sha
    return ""


def get_computer_preview_meta(agent) -> list[dict]:
    """Collect lightweight metadata for active browser tasks; never raise."""
    try:
        with _session(agent, slot="approval") as gateway:
            context = gateway.call_json("computer.context", timeout=15)
    except Exception:  # noqa: BLE001 - preview wall must tolerate offline agents
        return []
    tasks = context.get("tasks") if isinstance(context, dict) else None
    rows: list[dict] = []
    for task in tasks if isinstance(tasks, list) else []:
        if not isinstance(task, dict):
            continue
        task_id = str(task.get("browser_task_id") or task.get("task_id") or "").strip()
        status = str(task.get("status") or "").strip().lower()
        if not task_id or status in ("closed", "completed", "failed", "cancelled"):
            continue
        site = _site_meta(task)
        rows.append({
            "browser_task_id": task_id,
            "domain": site["domain"],
            "page_title": site["page_title"],
            "preview_sha256": _preview_sha(task),
            "step_count": _to_int(task.get("step_count")),
            "display_status": str(task.get("display_status") or task.get("activity_title") or status or "运行中").strip(),
        })
    return rows


def fetch_computer_preview_image(agent, task_id: str, sha256: str) -> bytes:
    """Fetch a validated computer.preview frame."""
    task = _validate_task_id(task_id)
    sha = (sha256 or "").strip()
    if not _PREVIEW_SHA_RE.fullmatch(sha):
        raise MuseDirectError("非法的预览哈希")
    with _session(agent, slot="approval") as gateway:
        raw = gateway.request(
            "computer.preview",
            path_params={"task_id": task, "sha256": sha},
            timeout=15,
        )
    data = bytes(raw or b"")
    if not data:
        raise MuseDirectError("预览图不存在")
    return data


__all__ = [
    "sniff_image_mime",
    "stat_vm_file",
    "get_vm_thumbnail",
    "list_vm_library",
    "paste_browser_clipboard",
    "copy_browser_clipboard",
    "get_computer_preview_meta",
    "fetch_computer_preview_image",
]
