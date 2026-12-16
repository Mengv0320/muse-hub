"""Gateway adapters for native artifacts and Space sharing operations."""

import json
import re
from datetime import datetime, timezone

from app.core.exceptions import AppError
from app.services.muse_direct.fleet_control import SPACE_SLUG_PATTERN
from app.services.muse_direct.transport import _session

_ARTIFACT_REF_MAX = 512
_SPACE_NAME_MAX = 120
_SHARE_KEYS_MAX = 30
_SHARE_BYTES_MAX = 4096
_LIST_KEYS = ("items", "data", "results", "nodes")
_SHARE_URL_KEYS = ("share_url", "shareUrl", "public_url", "url", "link")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_ref(value: str) -> str:
    """Validate one artifact reference before it reaches the gateway."""
    ref = str(value or "").strip()
    if not ref or len(ref) > _ARTIFACT_REF_MAX or _CONTROL_CHARS.search(ref):
        raise AppError("作品标识无效", 400)
    return ref


def _clean_slug(value: str) -> str:
    """Validate one Space slug with the shared fleet pattern."""
    slug = str(value or "").strip()
    if not SPACE_SLUG_PATTERN.fullmatch(slug):
        raise AppError("非法的 Space slug", 400)
    return slug


def _clean_name(value: str) -> str:
    """Validate a new Space display name."""
    title = str(value or "").strip()
    if not title or len(title) > _SPACE_NAME_MAX or _CONTROL_CHARS.search(title):
        raise AppError("Space 名称需为 1-120 个字符", 400)
    return title


def _edges(raw) -> list[dict]:
    """Flatten artifacts.list edges into node rows, tolerating plain lists."""
    if isinstance(raw, list):
        rows = raw
    elif isinstance(raw, dict):
        rows = raw.get("edges")
        if not isinstance(rows, list):
            rows = next((raw[key] for key in _LIST_KEYS if isinstance(raw.get(key), list)), [])
    else:
        rows = []
    nodes = []
    for row in rows:
        if isinstance(row, dict) and isinstance(row.get("node"), dict):
            nodes.append(row["node"])
        elif isinstance(row, dict):
            nodes.append(row)
    return nodes


def _normalize_artifact(node: dict) -> dict:
    """Normalize one artifact node into stable Hub fields."""
    ref = str(node.get("artifact_ref") or node.get("ref") or node.get("id") or node.get("artifact_id") or "")
    return {
        "id": str(node.get("id") or node.get("artifact_id") or ref),
        "artifact_ref": ref,
        "title": str(
            node.get("display_name") or node.get("title") or node.get("name") or "未命名作品"
        ),
        "kind": str(node.get("kind") or node.get("type") or node.get("artifact_type") or "file"),
        "updated_at": _artifact_time(node),
        "pinned": bool(node.get("pinned") or node.get("is_pinned")),
        "share_url": str(node.get("share_url") or node.get("shareUrl") or ""),
        "preview_url": str(node.get("preview_url") or node.get("previewUrl") or node.get("thumbnail_url") or ""),
    }


def _iso_from_ms(value) -> str:
    """Convert one millisecond epoch into an ISO-8601 UTC string."""
    try:
        stamp = int(value)
    except (TypeError, ValueError):
        return ""
    if stamp <= 0:
        return ""
    moment = datetime.fromtimestamp(stamp / 1000, tz=timezone.utc)
    return moment.isoformat().replace("+00:00", "Z")


def _artifact_time(node: dict) -> str:
    """Prefer the real updated/activity millisecond stamps from the gateway."""
    for key in ("updated_at_ms", "last_activity_at_ms"):
        stamp = _iso_from_ms(node.get(key))
        if stamp:
            return stamp
    legacy = node.get("updated_at") or node.get("updatedAt") or node.get("modified_at")
    return str(legacy) if legacy else ""


def _result(raw, key: str) -> dict:
    """Return the gateway payload as a dict under a stable key."""
    return {key: raw if isinstance(raw, dict) else {}}


def list_artifacts(agent, limit: int = 40) -> list[dict]:
    """Read the native artifact feed of one Muse account."""
    size = max(1, min(int(limit or 40), 100))
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("artifacts.list", timeout=30)
    return [_normalize_artifact(node) for node in _edges(raw)[:size]]


def pin_artifact(agent, artifact_ref: str, pinned: bool) -> dict:
    """Pin or unpin one native artifact."""
    ref = _clean_ref(artifact_ref)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("artifacts.pin", body={"artifact_ref": ref, "pinned": bool(pinned)}, timeout=30)
    return {"artifact_ref": ref, "pinned": bool(pinned), **_result(raw, "result")}


def share_artifact(agent, artifact_ref: str) -> dict:
    """Create a public share link for one native artifact."""
    ref = _clean_ref(artifact_ref)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("artifacts.share", body={"artifact_ref": ref}, timeout=30)
    data = raw if isinstance(raw, dict) else {}
    url = next((data[key] for key in _SHARE_URL_KEYS if isinstance(data.get(key), str) and data[key]), "")
    return {"artifact_ref": ref, "share_url": url, "result": data}


def remove_artifact(agent, artifact_ref: str) -> dict:
    """Remove one native artifact owned by the account."""
    ref = _clean_ref(artifact_ref)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("artifacts.remove", body={"artifact_ref": ref}, timeout=30)
    return {"artifact_ref": ref, "removed": True, **_result(raw, "result")}


def rename_space(agent, slug: str, name: str) -> dict:
    """Rename one Space; the slug travels in the JSON body."""
    clean, title = _clean_slug(slug), _clean_name(name)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("spaces.rename", body={"slug": clean, "name": title}, timeout=30)
    return {"slug": clean, "name": title, **_result(raw, "result")}


def delete_space(agent, slug: str) -> dict:
    """Delete one Space; the slug is a path parameter."""
    clean = _clean_slug(slug)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("spaces.delete", path_params={"slug": clean}, timeout=30)
    return {"slug": clean, "deleted": True, **_result(raw, "result")}


def get_space_share_settings(agent, slug: str) -> dict:
    """Read the sharing settings of one Space."""
    clean = _clean_slug(slug)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("spaces.share.settings", path_params={"slug": clean}, timeout=30)
    return {"slug": clean, **_result(raw, "settings")}


def _check_share_payload(payload) -> dict:
    """Bound the forwarded share payload before it reaches Meta."""
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise AppError("分享设置必须是 JSON 对象", 400)
    if len(payload) > _SHARE_KEYS_MAX:
        raise AppError("分享设置字段过多", 400)
    try:
        encoded = json.dumps(payload, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise AppError("分享设置无法序列化", 400) from exc
    if len(encoded.encode("utf-8")) > _SHARE_BYTES_MAX:
        raise AppError("分享设置过大", 400)
    return payload


def share_space(agent, slug: str, payload: dict) -> dict:
    """Publish one Space; the slug is a path parameter and settings stay in the body."""
    clean, body = _clean_slug(slug), _check_share_payload(payload)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("spaces.share", path_params={"slug": clean}, body=body, timeout=300)
    return {"slug": clean, **_result(raw, "result")}


__all__ = [
    "list_artifacts",
    "pin_artifact",
    "share_artifact",
    "remove_artifact",
    "rename_space",
    "delete_space",
    "get_space_share_settings",
    "share_space",
]
