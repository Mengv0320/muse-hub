"""VM file and workspace-file operations for Meta Muse."""

from __future__ import annotations

import base64
import contextlib
import io
import logging
import time
from pathlib import Path
from typing import Any, BinaryIO

from app.services.muse_direct.constants import MAX_WORKSPACE_FILE_CHARS, VM_SUBDIR_ROOTS, WORKSPACE_PERSONA_FILES
from app.services.muse_direct.errors import MuseAuthError, MuseDirectError
from app.services.muse_direct.transport import _is_connection_closed, _session

logger = logging.getLogger("muse.muse_direct")
_UPLOAD_CHUNK_BYTES = 36 * 1024  # Base64 expands to 48KB, safely under Noise 65535-byte frame limit
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024
_UPLOAD_DEADLINE_SECONDS = 180.0
_UPLOAD_SLOT = "file-upload"
_TRANSIENT_HTTP_STATUSES = {502, 503, 504}


def download_vm_file(agent, ref, slot: str = "approval") -> bytes:
    """Download one VM file over the warm Noise tunnel without blocking active chat."""
    with _session(agent, slot=slot) as gateway:
        data = gateway.download_file(ref, timeout=60)
    return bytes(data)


def _is_transient_upload_error(exc: BaseException) -> bool:
    """Identify transient transport/gateway faults safe for bounded retry."""
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, MuseAuthError):
            return False
        status = getattr(cur, "status", None)
        if isinstance(status, int):
            return status in _TRANSIENT_HTTP_STATUSES
        if isinstance(cur, (TimeoutError, OSError)) or _is_connection_closed(cur):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


def _stat_remote_size(gateway: Any, path: str) -> int | None:
    """Return remote file size in bytes, or None when unavailable."""
    with contextlib.suppress(Exception):
        stat = gateway.call_json("fs.stat", body={"path": path}, timeout=15)
        if isinstance(stat, dict) and stat.get("size") is not None:
            return int(stat["size"])
    return None


def _cleanup_partial_upload(agent: Any, path: str) -> None:
    """Best-effort removal of an incomplete multi-chunk upload."""
    with contextlib.suppress(Exception):
        with _session(agent, slot=_UPLOAD_SLOT) as gateway:
            gateway.call_json("fs.delete", body={"path": path, "recursive": False}, timeout=15)


def _write_chunk_resilient(
    agent: Any,
    session_box: dict[str, Any],
    body: dict[str, Any],
    offset: int,
    chunk_len: int,
    deadline: float,
) -> Any:
    """Write one chunk, reopening dead sessions and verifying append idempotency."""
    for attempt in range(3):
        try:
            if session_box["gw"] is None:
                ctx = _session(agent, slot=_UPLOAD_SLOT)
                session_box["ctx"] = ctx
                session_box["gw"] = ctx.__enter__()
            return session_box["gw"].call_json("fs.write", body=body, timeout=60)
        except Exception as exc:
            if attempt >= 2 or time.monotonic() >= deadline or not _is_transient_upload_error(exc):
                raise
            if session_box["ctx"] is not None:
                with contextlib.suppress(Exception):
                    session_box["ctx"].__exit__(type(exc), exc, exc.__traceback__)
                session_box["ctx"] = None
                session_box["gw"] = None
            time.sleep(1.0)
            if body.get("append"):
                ctx = _session(agent, slot=_UPLOAD_SLOT)
                session_box["ctx"] = ctx
                session_box["gw"] = ctx.__enter__()
                remote_size = _stat_remote_size(session_box["gw"], body["path"])
                if remote_size == offset + chunk_len:
                    return {"path": body["path"]}
                if remote_size is not None and remote_size != offset:
                    raise


def _write_stream_chunked(agent: Any, stream: BinaryIO, total_size: int, target_path: str) -> str:
    """Stream bytes into target_path using <=36KB chunks and clean up partial multi-chunk failures."""
    deadline = time.monotonic() + _UPLOAD_DEADLINE_SECONDS
    session_box: dict[str, Any] = {"ctx": None, "gw": None}
    result: Any = None
    multi_chunk = total_size > _UPLOAD_CHUNK_BYTES
    wrote_first = False
    try:
        if total_size == 0:
            body = {"path": target_path, "data_base64": "", "overwrite": True, "append": False, "create_parent": True}
            result = _write_chunk_resilient(agent, session_box, body, 0, 0, deadline)
        else:
            offset = 0
            while chunk := stream.read(_UPLOAD_CHUNK_BYTES):
                if time.monotonic() >= deadline:
                    raise TimeoutError("文件分片上传总耗时超时")
                body = {
                    "path": target_path,
                    "data_base64": base64.b64encode(chunk).decode("ascii"),
                    "overwrite": offset == 0,
                    "append": offset > 0,
                    "create_parent": offset == 0,
                }
                result = _write_chunk_resilient(agent, session_box, body, offset, len(chunk), deadline)
                wrote_first = True
                offset += len(chunk)
    except Exception:
        if session_box["ctx"] is not None:
            with contextlib.suppress(Exception):
                session_box["ctx"].__exit__(None, None, None)
            session_box["ctx"] = None
            session_box["gw"] = None
        if multi_chunk and wrote_first:
            _cleanup_partial_upload(agent, target_path)
        raise
    finally:
        if session_box["ctx"] is not None:
            with contextlib.suppress(Exception):
                session_box["ctx"].__exit__(None, None, None)
    raw_out = str(result.get("path") or target_path) if isinstance(result, dict) else target_path
    return raw_out.lstrip("/")


def _resolve_vm_upload_target(remote_name: str) -> str:
    """Validate and resolve a safe VM destination path for attachment staging."""
    clean = _normalize_vm_path((remote_name or "").lstrip("/"))
    parts = clean.split("/")
    if any(part.startswith(".") or part in WORKSPACE_PERSONA_FILES for part in parts):
        raise MuseDirectError("非法的虚拟机目标文件名")
    return clean if clean.startswith("workspace/") else f"workspace/your_files/{clean}"


def upload_file_to_vm(agent, local_path: str, remote_name: str) -> str | None:
    """Upload a local image/file into the Muse VM workspace via chunked fs.write."""
    try:
        target_path = _resolve_vm_upload_target(remote_name)
        path = Path(local_path)
        size = path.stat().st_size
        if size > _MAX_UPLOAD_BYTES:
            logger.info("upload_file_to_vm skipped %s (%d bytes > %d)", remote_name, size, _MAX_UPLOAD_BYTES)
            return None
        with path.open("rb") as stream:
            return _write_stream_chunked(agent, stream, size, target_path)
    except Exception as exc:  # noqa: BLE001 - uploads must never break the main reply
        logger.warning("upload_file_to_vm failed for %s: %s", remote_name, exc)
        return None

def _require_workspace_name(filename: str) -> str:
    """Reject any persona file outside the fixed workspace whitelist."""
    if filename not in WORKSPACE_PERSONA_FILES:
        raise MuseDirectError(f"不允许访问工作区文件：{filename}")
    return filename

def read_workspace_file(agent, filename: str) -> str:
    """Read one whitelisted persona file from the Meta workspace."""
    name = _require_workspace_name(filename)
    with _session(agent, slot="approval") as gateway:
        raw = gateway.request("fs.raw", path_params={"*path": name}, timeout=15)
    return raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)

def write_workspace_file(agent, filename: str, content: str) -> dict:
    """Write one whitelisted persona file, enforcing the size limit."""
    name = _require_workspace_name(filename)
    if not isinstance(content, str):
        raise MuseDirectError("文件内容必须是字符串")
    if len(content) > MAX_WORKSPACE_FILE_CHARS:
        raise MuseDirectError("文件内容不能超过 50000 字符")
    with _session(agent, slot="approval") as gateway:
        result = gateway.call_json(
            "fs.write",
            body={"path": name, "text": content, "overwrite": True, "append": False, "create_parent": True},
            timeout=15,
        )
    return result if isinstance(result, dict) else {"ok": True}

def _normalize_vm_subdir(subdir: str | None) -> str:
    """Validate a relative VM subdirectory and return its normalized path."""
    raw = ("your_files" if subdir is None else subdir).strip().replace("\\", "/")
    if raw.startswith("/") or ".." in raw.split("/"):
        raise MuseDirectError("非法的虚拟机目录")
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if parts and parts[0] not in VM_SUBDIR_ROOTS:
        raise MuseDirectError("不允许访问该虚拟机目录")
    return "/".join(parts)

def _normalize_vm_path(path: str) -> str:
    """Validate a relative VM file path, rejecting traversal, null bytes and absolute paths."""
    raw = (path or "").strip().replace("\\", "/")
    if not raw or "\x00" in raw or raw.startswith("/") or ".." in raw.split("/"):
        raise MuseDirectError("非法的虚拟机文件路径")
    cleaned = "/".join(part for part in raw.split("/") if part not in ("", "."))
    if not cleaned:
        raise MuseDirectError("非法的虚拟机文件路径")
    return cleaned

def _normalize_vm_entry(item: dict, base: str) -> dict:
    """Normalize one fs.list row for the HTTP API (supports Meta's type/modifiedAt)."""
    path = str(item.get("path") or (f"{base}/{item.get('name')}" if base else item.get("name") or ""))
    path = path.lstrip("/")
    if path.startswith("./"):
        path = path[2:]
    name = str(item.get("name") or path.rsplit("/", 1)[-1])
    raw_type = str(item.get("type") or item.get("kind") or "").lower()
    is_dir = bool(item.get("is_dir") or raw_type in ("dir", "directory"))
    return {
        "path": path,
        "name": name,
        "size": int(item.get("size") or 0),
        "kind": "dir" if is_dir else (raw_type or "file"),
        "is_dir": is_dir,
        "modified_at": item.get("modified_at") or item.get("modifiedAt") or item.get("mtime"),
    }

def list_workspace_files(agent, subdir: str = "your_files") -> list[dict]:
    """List files in a whitelisted VM subdirectory through fs.list."""
    base = _normalize_vm_subdir(subdir)
    if base == "":
        candidates = [(".", ""), ("workspace", "workspace")]
    elif base == "your_files":
        candidates = [("your_files", "your_files"), ("workspace/your_files", "workspace/your_files")]
    else:
        candidates = [(base, base)]
    result = None
    active_base = base
    with _session(agent, slot="approval") as gateway:
        for wire_path, candidate in candidates:
            try:
                result = gateway.call_json("fs.list", body={"path": wire_path}, timeout=15)
                active_base = candidate
                break
            except Exception as exc:  # noqa: BLE001 - fall back when subdir does not exist yet
                if "not_found" in str(exc) or "404" in str(exc):
                    continue
                raise
    rows = result
    if isinstance(result, dict):
        rows = result.get("entries") or result.get("files") or result.get("items")
        if not isinstance(rows, list) and isinstance(result.get("data"), dict):
            nested = result["data"]
            rows = nested.get("entries") or nested.get("files") or nested.get("items")
    if not isinstance(rows, list):
        return []
    entries = [_normalize_vm_entry(item, active_base) for item in rows if isinstance(item, dict)]
    return [entry for entry in entries if not entry["name"].startswith(".")]

def download_workspace_file(agent, path: str) -> bytes:
    """Download a validated VM file through the shared download entry point."""
    return download_vm_file(agent, _normalize_vm_path(path))

def delete_workspace_file(agent, path: str) -> dict:
    """Delete a validated ordinary VM artifact, never a persona or dotfile."""
    clean = _normalize_vm_path(path)
    parts = clean.split("/")
    if any(part.startswith(".") for part in parts):
        raise MuseDirectError("不允许删除系统文件")
    if any(part in WORKSPACE_PERSONA_FILES for part in parts) or clean in WORKSPACE_PERSONA_FILES:
        raise MuseDirectError("不允许删除灵魂文件")
    if len(parts) < 2 or parts[0] not in VM_SUBDIR_ROOTS:
        raise MuseDirectError("不允许删除该虚拟机文件")
    with _session(agent, slot="approval") as gateway:
        result = gateway.call_json("fs.delete", body={"path": clean, "recursive": False}, timeout=15)
    return result if isinstance(result, dict) else {"ok": True, "path": clean}

def upload_workspace_bytes(agent, filename: str, data: bytes, subdir: str = "your_files") -> dict:
    """Write one uploaded artifact into a validated VM directory via chunked fs.write."""
    name = (filename or "").replace("\\", "/").split("/")[-1].strip()
    if not name or name.startswith(".") or ".." in name or "\x00" in name:
        raise MuseDirectError("非法的文件名")
    if name in WORKSPACE_PERSONA_FILES:
        raise MuseDirectError("请通过人格工作区编辑器修改灵魂文件")
    if len(data) > _MAX_UPLOAD_BYTES:
        raise MuseDirectError("文件不能超过 10MB")
    base = _normalize_vm_subdir(subdir) or "your_files"
    target = f"workspace/your_files/{name}" if base == "your_files" else f"{base}/{name}"
    written_path = _write_stream_chunked(agent, io.BytesIO(data), len(data), target)
    return {"ok": True, "path": written_path, "name": name, "size": len(data)}


__all__ = [
    "download_vm_file",
    "upload_file_to_vm",
    "_require_workspace_name",
    "read_workspace_file",
    "write_workspace_file",
    "_normalize_vm_subdir",
    "_normalize_vm_path",
    "_normalize_vm_entry",
    "list_workspace_files",
    "download_workspace_file",
    "delete_workspace_file",
    "upload_workspace_bytes",
]
