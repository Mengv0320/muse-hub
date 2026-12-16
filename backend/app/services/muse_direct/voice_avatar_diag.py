"""Gateway adapters for native speech, avatar identity, channels and log bundles."""

import re

from app.core.exceptions import AppError
from app.services.error_text import _friendly_error
from app.services.muse_direct.errors import MuseAuthError
from app.services.muse_direct.fleet_control import _as_dict, _as_list
from app.services.muse_direct.transport import _session

MAX_SPEECH_CHARS = 1200
MAX_AUDIO_BYTES = 8 * 1024 * 1024
DEFAULT_SAMPLE_RATE = 16000
ALLOWED_SAMPLE_RATES = frozenset({8000, 16000, 24000, 44100, 48000})
DEFAULT_AUDIO_MIME = "audio/mpeg"
_JSON_OPENERS = (b"{", b"[")
SPEECH_TEXT_EMPTY = "这条消息没有可朗读的文字"
SPEECH_TEXT_TOO_LONG = f"朗读文本超过 {MAX_SPEECH_CHARS} 字，请分段后再试"
SPEECH_VOICE_INVALID = "音色 ID 格式不正确，请重新选择音色"
SPEECH_EMPTY = "上游 Muse 返回了空音频，请稍后重试"
SPEECH_NOT_AUDIO = "上游 Muse 返回的内容不是可播放音频，请稍后重试"
SPEECH_REJECTED = "上游 Muse 未返回音频（请求被拒绝），请稍后重试并确认该 Agent 的音色配置"
_HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9_.:@+-]{1,160}$")
_FILENAME_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


class VoiceSpeakError(AppError):
    """Speech failure carrying one stable reason code the UI can explain."""

    def __init__(self, code: str, detail: str, status_code: int) -> None:
        super().__init__(detail, status_code)
        self.code = code


_CHANNEL_LABELS = {
    "whatsapp": "WhatsApp",
    "peer": "Peer",
    "telegram": "Telegram",
    "email": "邮件",
    "feishu": "飞书",
    "wecom": "企业微信",
    "dingtalk": "钉钉",
    "slack": "Slack",
}


def _text(value) -> str:
    """Trim any scalar into a compact string without leaking None."""
    return str(value or "").strip()


def _clean_handle(value, label: str) -> str:
    """Reject identifiers that could alter a gateway path or header."""
    clean = _text(value)
    if not _HANDLE_PATTERN.fullmatch(clean):
        raise AppError(f"{label}格式不正确", 400)
    return clean


def _filename_token(value) -> str:
    """Turn an identifier into a header-safe filename fragment."""
    token = _FILENAME_UNSAFE.sub("-", _text(value)).strip("-._")
    return (token or "bundle")[:80]


def _sniff_audio_mime(data: bytes) -> str | None:
    """Derive the audio media type from the leading container bytes."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[:3] == b"ID3":
        return "audio/mpeg"
    if len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return "audio/mpeg"
    return None


def _clean_sample_rate(value) -> int:
    """Accept only the sample rates Muse dictation supports."""
    try:
        rate = int(value)
    except (TypeError, ValueError) as exc:
        raise AppError("采样率不正确", 400) from exc
    if rate not in ALLOWED_SAMPLE_RATES:
        allowed = "/".join(str(item) for item in sorted(ALLOWED_SAMPLE_RATES))
        raise AppError(f"采样率仅支持 {allowed} Hz", 400)
    return rate


_TRANSCRIPT_KEYS = ("text", "transcript", "result", "utterance", "content", "query")


def _transcript_text(raw) -> str:
    """Pull the transcribed sentence out of any gateway response shape."""
    if isinstance(raw, str):
        return raw.strip()
    data = _as_dict(raw)
    for key in _TRANSCRIPT_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            nested = _transcript_text(value)
            if nested:
                return nested
    return ""


def _speech_body(text: str, voice_id: str | None) -> dict:
    """Validate one speech request into a gateway body of text plus optional voice."""
    clean = _text(text)
    if not clean:
        raise VoiceSpeakError("text_empty", SPEECH_TEXT_EMPTY, 400)
    if len(clean) > MAX_SPEECH_CHARS:
        raise VoiceSpeakError("text_too_long", SPEECH_TEXT_TOO_LONG, 400)
    body: dict = {"text": clean}
    if voice_id:
        clean_voice = _text(voice_id)
        if not _HANDLE_PATTERN.fullmatch(clean_voice):
            raise VoiceSpeakError("voice_invalid", SPEECH_VOICE_INVALID, 400)
        body["voice_id"] = clean_voice
    return body


def _audio_payload_bytes(payload) -> bytes:
    """Normalize the gateway payload and reject text envelopes posing as audio."""
    if payload is None:
        return b""
    if isinstance(payload, (bytes, bytearray, memoryview)):
        audio = bytes(payload)
    elif isinstance(payload, str):
        audio = payload.encode("utf-8", "ignore")
    else:
        raise VoiceSpeakError("not_audio", SPEECH_NOT_AUDIO, 502)
    if audio.lstrip()[:1] in _JSON_OPENERS:
        raise VoiceSpeakError("upstream_rejected", SPEECH_REJECTED, 502)
    return audio


def synthesize_voice_speech(agent, text: str, voice_id: str | None = None) -> tuple[bytes, str]:
    """Render one sentence to speech and return the audio bytes plus media type."""
    body = _speech_body(text, voice_id)
    with _session(agent, slot="fleet") as gateway:
        payload = gateway.request("voice.speak", body=body, timeout=60)
    audio = _audio_payload_bytes(payload)
    if not audio:
        raise VoiceSpeakError("empty_audio", SPEECH_EMPTY, 502)
    mime = _sniff_audio_mime(audio)
    if mime is None:
        raise VoiceSpeakError("not_audio", SPEECH_NOT_AUDIO, 502)
    return audio, mime


def transcribe_voice_audio(
    agent, audio_bytes: bytes, sample_rate_hz: int = DEFAULT_SAMPLE_RATE
) -> dict:
    """Transcribe one recorded clip through Muse native dictation."""
    audio = bytes(audio_bytes or b"")
    if not audio:
        raise AppError("录音内容为空", 400)
    if len(audio) > MAX_AUDIO_BYTES:
        raise AppError("录音文件不能超过 8MB", 413)
    rate = _clean_sample_rate(sample_rate_hz)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(
            "voice.dictation",
            path_params={"sample_rate_hz": str(rate)},
            body=audio,
            timeout=120,
        )
    return {"text": _transcript_text(raw), "raw": _as_dict(raw), "sample_rate_hz": rate}


def _first_int(source: dict, *keys: str) -> int | None:
    """Return the first integer-like field found under any candidate key."""
    for key in keys:
        try:
            return int(source.get(key))
        except (TypeError, ValueError):
            continue
    return None


def _label_list(raw, limit: int = 40) -> list[str]:
    """Normalize a feature list that may arrive as strings, objects or a truthy map."""
    items = [key for key, value in raw.items() if value] if isinstance(raw, dict) else _as_list(raw)
    names: list[str] = []
    for item in items:
        name = _text(item.get("name") or item.get("id")) if isinstance(item, dict) else _text(item)
        if name and name not in names:
            names.append(name)
        if len(names) >= limit:
            break
    return names


def _normalize_identity(raw) -> dict:
    """Expose the agent's native identity card fields."""
    data = _as_dict(raw)
    inner = data.get("identity") if isinstance(data.get("identity"), dict) else data
    return {
        "name": _text(inner.get("name") or inner.get("display_name")),
        "tagline": _text(inner.get("tagline") or inner.get("bio")),
        "description": _text(inner.get("description")),
        "updated_ms": _first_int(inner, "updated_ms", "updatedAt", "updated_at"),
    }


def _normalize_asset(item: dict) -> dict:
    """Normalize one avatar asset row without exposing signed URLs."""
    asset_id = _text(item.get("id") or item.get("asset_id") or item.get("display_id"))
    return {
        "id": asset_id,
        "name": _text(item.get("name") or item.get("label") or asset_id),
        "kind": _text(item.get("kind") or item.get("type")),
        "selected": bool(item.get("selected") or item.get("active")),
        "family": _text(item.get("family")),
        "preview_path": _asset_preview_path(item),
        "video_path": _asset_video_path(item),
        "video_loop": _asset_video_loop(item),
    }


def _asset_preview_path(item: dict) -> str:
    """Return the first ready still image path of one avatar asset, if any."""
    still = item.get("still") if isinstance(item.get("still"), dict) else {}
    appearances = still.get("appearances") if isinstance(still.get("appearances"), dict) else {}
    for mode in ("light", "dark", "alpha"):
        appearance = appearances.get(mode) if isinstance(appearances.get(mode), dict) else {}
        for entry in appearance.get("files") or []:
            if isinstance(entry, dict) and _text(entry.get("path")):
                return _text(entry.get("path"))
    return ""


def _asset_video_path(item: dict) -> str:
    """Return the first ready animated video path of one avatar asset, if any."""
    video = item.get("video") if isinstance(item.get("video"), dict) else {}
    appearances = video.get("appearances") if isinstance(video.get("appearances"), dict) else {}
    for mode in ("light", "dark", "alpha"):
        appearance = appearances.get(mode) if isinstance(appearances.get(mode), dict) else {}
        for entry in appearance.get("files") or []:
            if isinstance(entry, dict) and _text(entry.get("path")):
                return _text(entry.get("path"))
    return ""


def _asset_video_loop(item: dict) -> bool:
    """Return whether the avatar asset's video playback is looping."""
    video = item.get("video") if isinstance(item.get("video"), dict) else {}
    playback = video.get("playback") if isinstance(video.get("playback"), dict) else {}
    return bool(playback.get("loop"))


def _normalize_avatar(raw) -> dict:
    """Expose avatar revision, active displays and unlocked features."""
    data = _as_dict(raw)
    avatar = data.get("avatar") if isinstance(data.get("avatar"), dict) else {}
    features = avatar.get("features") if avatar.get("features") is not None else data.get("features")
    revision = data.get("revision", data.get("rev"))
    if isinstance(revision, bool) or not isinstance(revision, (int, str)):
        revision = None
    assets = [item for item in _as_list(data, "assets") if isinstance(item, dict)]
    return {
        "revision": revision,
        "display_id": _text(avatar.get("display_id") or data.get("display_id")),
        "active_id": _text(avatar.get("active_id") or data.get("active_id")),
        "source": _text(avatar.get("source") or data.get("source")),
        "features": _label_list(features),
        "asset_count": len(assets),
        "ready_asset_count": sum(1 for item in assets if _asset_preview_path(item)),
        "assets": [_normalize_asset(item) for item in assets][:50],
        "updated_ms": _first_int(data, "updated_ms", "updatedAt"),
    }


def _normalize_channel(item: dict) -> dict:
    """Normalize one external channel row for the status matrix."""
    provider = _text(item.get("provider") or item.get("channel") or item.get("id")).lower()
    return {
        "provider": provider,
        "label": _text(item.get("label") or item.get("display_name") or _CHANNEL_LABELS.get(provider))
        or provider,
        "enabled": bool(item.get("enabled")),
        "linked": bool(item.get("linked") or item.get("connected")),
        "running": bool(item.get("running") or item.get("active")),
        "status": _text(item.get("status") or item.get("state")),
        "detail": _text(item.get("detail") or item.get("message")),
    }


def _normalize_channels(raw) -> dict:
    """Expose every external channel in a stable display order."""
    data = _as_dict(raw)
    rows = [
        _normalize_channel(item)
        for item in _as_list(raw, "channels", "providers")
        if isinstance(item, dict)
    ]
    return {"channels": rows[:50], "updated_ms": _first_int(data, "updated_ms", "updatedAt")}


def _theme_from_any(item) -> dict:
    """Normalize one theme descriptor whether it is an object or a bare id."""
    if isinstance(item, dict):
        theme_id = _text(item.get("id") or item.get("theme_id") or item.get("key"))
        return {
            "id": theme_id,
            "name": _text(item.get("name") or item.get("label")) or theme_id,
            "accent": _text(item.get("accent") or item.get("primary_color") or item.get("color")),
            "mode": _text(item.get("mode") or item.get("appearance")),
        }
    theme_id = _text(item)
    return {"id": theme_id, "name": theme_id, "accent": "", "mode": ""}


def _normalize_themes(raw) -> dict:
    """Expose the selected theme, official order and renderable options."""
    data = _as_dict(raw)
    order = [name for name in (_text(item) for item in _as_list(data, "order") if isinstance(item, str)) if name]
    options: list[dict] = []
    seen: set[str] = set()
    for item in _as_list(data, "options", "themes"):
        option = _theme_from_any(item)
        if option["id"] and option["id"] not in seen:
            seen.add(option["id"])
            options.append(option)
    selected = _text(data.get("selected_theme_id") or data.get("selected") or data.get("current"))
    if not selected and order:
        selected = order[0]
    return {"selected_theme_id": selected, "order": order, "options": options}


def _empty_profile_bundle() -> dict:
    """Build the empty response shape so every section stays stable."""
    return {
        "identity": {"name": "", "tagline": "", "description": "", "updated_ms": None},
        "avatar": {
            "revision": None,
            "display_id": "",
            "active_id": "",
            "features": [],
            "assets": [],
            "updated_ms": None,
        },
        "channels": {"channels": [], "updated_ms": None},
        "themes": {"selected_theme_id": "", "order": [], "options": []},
        "errors": {},
    }


_PROFILE_READERS = (
    ("identity", "identity", _normalize_identity),
    ("avatar", "avatar.assets", _normalize_avatar),
    ("channels", "channels.status", _normalize_channels),
    ("themes", "chat.themes", _normalize_themes),
)


def _record_partial_error(bucket: dict, key: str, exc: Exception) -> None:
    """Keep a section failure visible without hiding an expired login."""
    if isinstance(exc, MuseAuthError):
        raise exc
    bucket[key] = _friendly_error(exc)


def get_native_profile_bundle(agent) -> dict:
    """Read identity, avatar assets, channel status and themes in one session."""
    bundle = _empty_profile_bundle()
    with _session(agent, slot="fleet") as gateway:
        for key, method, normalizer in _PROFILE_READERS:
            try:
                raw = gateway.call_json(method, timeout=20)
            except Exception as exc:  # noqa: BLE001 - reported per section
                _record_partial_error(bundle["errors"], key, exc)
                continue
            bundle[key] = normalizer(raw)
    return bundle


def fetch_avatar_thumbnail(agent, path: str) -> tuple[bytes, str]:
    """Proxy one whitelisted avatar thumbnail from the Muse workspace."""
    clean = _text(path).replace("\\", "/")
    allowed = clean.startswith("workspace/avatars/") or clean.startswith("assets/avatar/")
    if not allowed or ".." in clean.split("/"):
        raise AppError("非法的形象资源路径", 400)
    with _session(agent, slot="fleet") as gateway:
        data = gateway.request("fs.thumbnail", path_params={"*path": clean}, timeout=30)
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise AppError("该形象资源暂无预览", 404)
    media_type = "image/png" if bytes(data[:8]) == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
    return bytes(data), media_type


def fetch_avatar_video(agent, path: str) -> tuple[bytes, str]:
    """Proxy one whitelisted avatar animation video from the Muse workspace."""
    clean = _text(path).replace("\\", "/")
    allowed = clean.startswith("workspace/avatars/") or clean.startswith("assets/avatar/")
    if not allowed or ".." in clean.split("/"):
        raise AppError("非法的形象资源路径", 400)
    with _session(agent, slot="fleet") as gateway:
        data = gateway.request("fs.raw", path_params={"*path": clean}, timeout=60)
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise AppError("该形象暂无动态资源", 404)
    media_type = "video/webm" if bytes(data[:4]) == b"\x1aE\xdf\xa3" else "video/mp4"
    return bytes(data), media_type


def set_chat_theme(agent, theme_id: str) -> dict:
    """Switch the account to one official chat theme after validating the id."""
    clean = _clean_handle(theme_id, "主题 ID")
    with _session(agent, slot="fleet") as gateway:
        current = _normalize_themes(gateway.call_json("chat.themes", timeout=15))
        known = set(current["order"]) | {option["id"] for option in current["options"]}
        if clean not in known:
            raise AppError("主题不存在，请刷新后重试", 400)
        raw = gateway.call_json("chat.themes.set", body={"theme_id": clean}, timeout=20)
    data = _as_dict(raw)
    selected = _text(data.get("selected_theme_id") or data.get("theme_id")) or clean
    return {"theme_id": clean, "selected_theme_id": selected, "saved": True}


def export_agent_dyi(agent) -> tuple[bytes, str]:
    """Export the locked dynamic identity package as a binary attachment."""
    with _session(agent, slot="fleet") as gateway:
        payload = gateway.request("dyi.export", body=None, timeout=180)
    data = bytes(payload or b"")
    if not data:
        raise AppError("DYI 导出内容为空", 400)
    suffix = ".zip" if data[:2] == b"PK" else ".bin"
    return data, f"muse-dyi-export{suffix}"


_REPORT_ID_KEYS = ("file_id", "id", "log_id", "report_id", "filename", "name", "path")


def _pick_report_id(data: dict) -> str:
    """Find the created report identifier across gateway versions."""
    for key in _REPORT_ID_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value
    for key in ("file", "result", "log"):
        nested = data.get(key)
        if isinstance(nested, dict):
            found = _pick_report_id(nested)
            if found:
                return found
    return ""


def create_and_download_bug_report(agent) -> tuple[bytes, str]:
    """Create a VM bug-report log bundle and stream it back for download."""
    with _session(agent, slot="fleet") as gateway:
        created = _as_dict(gateway.call_json("bug_report_logs.create", body={}, timeout=900))
        file_id = _clean_handle(_pick_report_id(created), "诊断日志包 ID")
        payload = gateway.request(
            "bug_report_logs.download",
            path_params={"file_id": file_id},
            timeout=120,
        )
    data = bytes(payload or b"")
    if not data:
        raise AppError("诊断日志包内容为空", 400)
    suffix = ".zip" if data[:2] == b"PK" else ".log"
    return data, f"muse-bug-report-{_filename_token(file_id)}{suffix}"


__all__ = [
    "ALLOWED_SAMPLE_RATES",
    "DEFAULT_AUDIO_MIME",
    "DEFAULT_SAMPLE_RATE",
    "MAX_AUDIO_BYTES",
    "MAX_SPEECH_CHARS",
    "VoiceSpeakError",
    "create_and_download_bug_report",
    "export_agent_dyi",
    "get_native_profile_bundle",
    "set_chat_theme",
    "synthesize_voice_speech",
    "transcribe_voice_audio",
]
