"""Gateway adapters for Muse mail settings, devices, voice and browser tasks."""

import base64
import binascii
import re

from app.core.exceptions import AppError
from app.services.error_text import _friendly_error
from app.services.muse_direct.errors import MuseAuthError
from app.services.muse_direct.fleet_control import _as_dict, _as_list
from app.services.muse_direct.transport import _session

_HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9_.:@+-]{1,160}$")
_UNSAFE_FILENAME = re.compile(r'[\x00-\x1f\x7f"\\/:*?<>|]+')
_MIME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.+-]{0,63}/[a-z0-9][a-z0-9.+-]{0,63}$")
_MAX_FILENAME = 120
DEFAULT_MIME = "application/octet-stream"


def _clean_handle(value: str, label: str) -> str:
    """Reject identifiers that could alter a gateway path or header."""
    clean = str(value or "").strip()
    if not _HANDLE_PATTERN.fullmatch(clean):
        raise AppError(f"{label}格式不正确", 400)
    return clean


def _normalize_settings(raw) -> dict:
    """Expose mailbox settings as a flat, primitive-only dictionary."""
    data = _as_dict(raw)
    inner = data.get("settings") if isinstance(data.get("settings"), dict) else data
    settings = {
        str(key): value
        for key, value in inner.items()
        if value is None or isinstance(value, (str, bool, int, float))
    }
    settings["include_signature"] = bool(inner.get("include_signature"))
    settings["background_sync"] = bool(inner.get("background_sync"))
    settings["signature"] = str(inner.get("signature") or "")
    return settings


def _normalize_owner(item: dict) -> dict:
    """Normalize one authorized mailbox owner across gateway versions."""
    owner_id = str(item.get("id") or item.get("owner_id") or "")
    email = str(item.get("email_address") or item.get("email") or item.get("address") or "")
    return {
        "id": owner_id,
        "email_address": email,
        "confirmed_at": item.get("confirmed_at") or item.get("verified_at"),
        "created_at": item.get("created_at"),
    }


def _normalize_voice(raw, fallback_id: str = "") -> dict:
    """Normalize an active voice or one catalog entry."""
    data = _as_dict(raw)
    voice_id = str(data.get("voice_id") or data.get("id") or fallback_id)
    return {
        "id": voice_id,
        "name": str(data.get("voice_name") or data.get("name") or voice_id),
        "sample_line": str(
            data.get("sample_line") or data.get("sample") or data.get("preview_line") or ""
        ),
        "description": str(data.get("description") or ""),
        "gender": str(data.get("gender") or ""),
        "accent": str(data.get("accent") or ""),
        "tone": str(data.get("tone") or ""),
        "selected": bool(data.get("is_selected") or data.get("selected")),
    }


def _dedupe_names(values, limit: int = 60) -> list[str]:
    """Keep non-empty unique labels in their original order."""
    seen: set[str] = set()
    names: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            names.append(text)
        if len(names) >= limit:
            break
    return names


def _command_names(raw) -> list[str]:
    """Read command names from a commands_v2 list or dictionary."""
    if raw is None:
        return []
    if isinstance(raw, dict):
        for key in ("commands", "items", "list"):
            value = raw.get(key)
            if isinstance(value, (list, dict)):
                return _command_names(value)
        keys = [
            key
            for key in raw.keys()
            if str(key) not in ("version", "schema_version", "updated_at")
        ]
        return _dedupe_names(keys)
    if not isinstance(raw, list):
        return _dedupe_names([raw])
    names = []
    for item in raw:
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict):
            name = item.get("name") or item.get("command") or item.get("id") or item.get("action")
            if name:
                names.append(name)
        elif item is not None:
            names.append(item)
    return _dedupe_names(names)


def _capability_names(raw) -> list[str]:
    """Read enabled capability labels from a list or truthy dictionary."""
    if isinstance(raw, dict):
        return _dedupe_names([key for key, value in raw.items() if value])
    if isinstance(raw, list):
        names = []
        for item in raw:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict):
                name = item.get("name") or item.get("id") or item.get("capability")
                if name:
                    names.append(name)
        return _dedupe_names(names)
    return []


def _normalize_node(item: dict) -> dict:
    """Normalize one paired device row, including commands_v2 labels."""
    node_id = str(item.get("node_id") or item.get("id") or "")
    state = str(item.get("connection_state") or item.get("state") or "")
    online = item.get("online")
    if not isinstance(online, bool):
        online = state.lower() in ("online", "connected", "active")
    return {
        "id": node_id,
        "name": str(item.get("display_name") or item.get("name") or node_id),
        "platform": str(item.get("platform") or ""),
        "model": str(item.get("model_id") or item.get("device_family") or ""),
        "state": state,
        "online": online,
        "last_seen_at": item.get("last_seen_at") or item.get("last_seen"),
        "capabilities": _capability_names(item.get("capabilities")),
        "commands": _command_names(item.get("commands_v2")),
    }


def _safe_mime(value) -> str:
    """Accept only a simple media type so response headers stay valid."""
    text = str(value or "").split(";", 1)[0].strip().lower()
    return text if _MIME_PATTERN.fullmatch(text) else DEFAULT_MIME


def safe_attachment_filename(name, index: int = 0) -> str:
    """Strip path segments, control characters and quotes from a download name."""
    base = str(name or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = _UNSAFE_FILENAME.sub("_", base).strip(" .")
    if not base:
        base = f"attachment-{index}"
    return base[:_MAX_FILENAME]


def _decode_attachment(raw, index: int) -> tuple[bytes, str, str]:
    """Decode the gateway's base64 attachment payload and its metadata."""
    data = _as_dict(raw)
    encoded = data.get("content_base64") or data.get("content")
    if not isinstance(encoded, str) or not encoded.strip():
        raise AppError("附件内容为空", 400)
    try:
        content = base64.b64decode(encoded)
    except (binascii.Error, ValueError) as exc:
        raise AppError("附件内容损坏，无法下载", 400) from exc
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    filename = safe_attachment_filename(
        meta.get("filename") or data.get("filename") or f"attachment-{index}", index
    )
    return content, filename, _safe_mime(meta.get("mime_type") or data.get("mime_type"))


def get_email_settings(agent) -> dict:
    """Read mailbox signature and background-sync settings."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("email.settings.get", timeout=15)
    return _normalize_settings(raw)


_EMAIL_SETTING_KEYS = ("include_signature", "background_sync", "signature")


def update_email_settings(agent, changes: dict) -> dict:
    """Persist mailbox signature and sync toggles through the gateway."""
    body = {key: changes[key] for key in _EMAIL_SETTING_KEYS if key in changes}
    if not body:
        raise AppError("没有需要保存的邮箱设置", 400)
    if "signature" in body and len(str(body["signature"] or "")) > 2000:
        raise AppError("签名不能超过 2000 字", 400)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("email.settings.update", body=body, timeout=20)
    settings = _normalize_settings(raw) if raw else _normalize_settings(body)
    return {"settings": settings, "saved": True}


def list_email_owners(agent) -> list[dict]:
    """List every additional address authorized to use this mailbox."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("email.owners.list", timeout=20)
    return [_normalize_owner(item) for item in _as_list(raw, "owners") if isinstance(item, dict)]


def revoke_email_owner(agent, owner_id: str) -> dict:
    """Revoke one authorized mailbox owner."""
    clean = _clean_handle(owner_id, "授权邮箱 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "email.owners.revoke", path_params={"owner_id": clean}, timeout=20
        )
    data = _as_dict(raw)
    return {"revoked": True, "owner_id": str(data.get("owner_id") or clean)}


def delete_email_message(agent, message_id: str) -> dict:
    """Move one email message to trash through the gateway."""
    clean = _clean_handle(message_id, "邮件 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "email.messages.delete", path_params={"message_id": clean}, timeout=20
        )
    data = _as_dict(raw)
    return {"deleted": True, "message_id": str(data.get("message_id") or clean)}


def download_email_attachment(agent, message_id: str, index: int) -> tuple[bytes, str, str]:
    """Download one attachment and return bytes, safe filename and media type."""
    if index < 0:
        raise AppError("附件序号不正确", 400)
    clean = _clean_handle(message_id, "邮件 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "email.attachment.get",
            path_params={"message_id": clean, "index": str(index)},
            timeout=120,
        )
    return _decode_attachment(raw, index)


def list_paired_nodes(agent) -> list[dict]:
    """List paired phones and external nodes with their capabilities."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("node.list", body={}, timeout=20)
    return [_normalize_node(item) for item in _as_list(raw, "nodes") if isinstance(item, dict)]


def _record_partial_error(bucket: dict, key: str, exc: Exception) -> None:
    """Keep a section failure visible without hiding an expired login."""
    if isinstance(exc, MuseAuthError):
        raise exc
    bucket[key] = _friendly_error(exc)


def get_voice_profile(agent) -> dict:
    """Read the active Muse voice and the selectable voice catalog."""
    result: dict = {
        "voice_id": "",
        "voice_name": "",
        "sample_line": "",
        "available": [],
        "errors": {},
    }
    with _session(agent, slot="fleet") as gateway:
        try:
            active = _normalize_voice(gateway.call_json("voice.active_voice", timeout=15))
        except Exception as exc:  # noqa: BLE001 - reported per section
            active = {}
            _record_partial_error(result["errors"], "active", exc)
        try:
            raw = gateway.call_json("voice.available_voices", timeout=20)
        except Exception as exc:  # noqa: BLE001 - reported per section
            raw = {}
            _record_partial_error(result["errors"], "available", exc)
    options = [_normalize_voice(item) for item in _as_list(raw, "voices", "available") if isinstance(item, dict)]
    for option in options:
        option["selected"] = option["selected"] or option["id"] == active.get("id")
    result["voice_id"] = active.get("id", "")
    result["voice_name"] = active.get("name", "")
    result["sample_line"] = active.get("sample_line", "")
    result["available"] = options
    return result


def set_active_voice(agent, voice_id: str) -> dict:
    """Switch the Muse account to another voice."""
    clean = _clean_handle(voice_id, "音色 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "voice.active_voice.save", body={"voice_id": clean}, timeout=25
        )
    voice = _normalize_voice(raw, clean)
    return {"voice_id": voice["id"], "voice_name": voice["name"], "saved": True}


def clear_browser_cookies(agent) -> dict:
    """Clear every cookie in the account's cloud browser."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("browser.cookies.clear", body={}, timeout=310)
    data = _as_dict(raw)
    detail = str(data.get("detail") or data.get("message") or "")
    return {"cleared": True, "detail": detail}


def get_browser_task_lease(agent, task_id: str) -> dict:
    """Read the environment lease held by one browser task."""
    clean = _clean_handle(task_id, "浏览器任务 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "browser_task.lease_info", path_params={"task_id": clean}, timeout=20
        )
    return _as_dict(raw)


def refresh_browser_environment(agent, task_id: str) -> dict:
    """Ask the gateway to rebuild one browser task's environment."""
    clean = _clean_handle(task_id, "浏览器任务 ID")
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "browser_task.refresh_environment",
            path_params={"task_id": clean},
            body={},
            timeout=150,
        )
    data = _as_dict(raw)
    detail = str(data.get("detail") or data.get("message") or "")
    return {"task_id": clean, "refreshed": True, "detail": detail}
