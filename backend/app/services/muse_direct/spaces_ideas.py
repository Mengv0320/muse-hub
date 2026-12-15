"""Gateway adapters for the interactive Space sandbox, idea cards and goal follow-ups."""

import re

from app.core.exceptions import AppError
from app.services.muse_direct.fleet_control import SPACE_SLUG_PATTERN
from app.services.muse_direct.transport import _session

_SLOT = "fleet"
_ID_MAX = 200
_ASSET_MAX = 512
_DECISIONS = ("accept", "dismiss", "reject")
_GOAL_TEXT_LIMITS = {"title": 200, "status": 40, "description": 4000}
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TYPE = "text/html; charset=utf-8"
_DEFAULT_TYPE = "application/octet-stream"
_ASSET_TYPES = {
    ".html": _HTML_TYPE,
    ".htm": _HTML_TYPE,
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".map": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".wasm": "application/wasm",
    ".txt": "text/plain; charset=utf-8",
}


def _as_list(raw, *keys) -> list:
    """Extract the first list payload from a gateway response."""
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return []
    for key in (*keys, "items", "data", "results"):
        value = raw.get(key)
        if isinstance(value, list):
            return value
    return []


def _as_bytes(raw) -> bytes:
    """Coerce a gateway payload into bytes without trusting its shape."""
    if isinstance(raw, bytes):
        return raw
    if isinstance(raw, bytearray):
        return bytes(raw)
    if isinstance(raw, str):
        return raw.encode("utf-8")
    if isinstance(raw, dict):
        for key in ("html", "content", "body"):
            value = raw.get(key)
            if isinstance(value, str) and value:
                return value.encode("utf-8")
    return b""


def _clean_slug(value: str) -> str:
    """Validate one Space slug with the shared fleet pattern."""
    slug = str(value or "").strip()
    if not SPACE_SLUG_PATTERN.fullmatch(slug):
        raise AppError("非法的 Space slug", 400)
    return slug


def _clean_id(value: str, label: str) -> str:
    """Validate one opaque upstream identifier before it reaches a URL path."""
    raw = str(value or "").strip()
    blocked = ("..", "/", "\\", "\x00")
    if not raw or len(raw) > _ID_MAX or any(token in raw for token in blocked) or _CONTROL_CHARS.search(raw):
        raise AppError(f"非法的 {label}", 400)
    return raw


def _clean_subpath(value: str) -> str:
    """Validate one Space asset subpath and reject traversal or NUL bytes."""
    raw = str(value or "").strip()
    if not raw or len(raw) > _ASSET_MAX or "\x00" in raw or "\\" in raw or _CONTROL_CHARS.search(raw):
        raise AppError("非法的 Space 资源路径", 400)
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise AppError("非法的 Space 资源路径", 400)
    return "/".join(parts)


def _asset_type(path: str) -> str:
    """Pick a media type from the asset suffix."""
    lowered = path.lower()
    for suffix, media_type in _ASSET_TYPES.items():
        if lowered.endswith(suffix):
            return media_type
    return _DEFAULT_TYPE


def _safe_debug(gateway, method: str, slug: str) -> dict:
    """Read one debug section, tolerating a single failing partition."""
    try:
        raw = gateway.call_json(method, path_params={"slug": slug}, timeout=15)
    except Exception:  # noqa: BLE001 - one debug pane must not hide the others
        return {}
    return raw if isinstance(raw, dict) else {}


def render_space_html(agent, slug: str) -> tuple[bytes, str]:
    """Render the interactive Space document, falling back to the static export."""
    clean = _clean_slug(slug)
    with _session(agent, slot=_SLOT) as gateway:
        data = b""
        try:
            data = _as_bytes(gateway.request("spaces.cvm.render", path_params={"slug": clean}, timeout=30))
        except Exception:  # noqa: BLE001 - the export route is the documented fallback
            data = b""
        if not data:
            data = _as_bytes(gateway.request("spaces.export_html", path_params={"slug": clean}, timeout=30))
    return data, _HTML_TYPE


def get_space_asset(agent, slug: str, subpath: str) -> tuple[bytes, str]:
    """Fetch one supporting Space asset through the sandbox proxy."""
    clean = _clean_slug(slug)
    target = _clean_subpath(subpath)
    with _session(agent, slot=_SLOT) as gateway:
        data = gateway.request(
            "spaces.cvm.get",
            path_params={"slug": clean, "*subpath": target},
            timeout=30,
        )
    return _as_bytes(data), _asset_type(target)


def get_space_debug(agent, slug: str) -> dict:
    """Read the render summary, console log and invocation list in one session."""
    clean = _clean_slug(slug)
    with _session(agent, slot=_SLOT) as gateway:
        summary = _safe_debug(gateway, "spaces.debug.summary", clean)
        log = _safe_debug(gateway, "spaces.debug.log", clean)
        invocations = _as_list(_safe_debug(gateway, "spaces.debug.invocations", clean), "invocations")
    return {"slug": clean, "summary": summary, "log": log, "invocations": invocations}


def get_space_side_chat(agent, space_id: str) -> dict:
    """Read the side-chat payload bound to one Space."""
    clean = _clean_id(space_id, "space_id")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("spaces.side_chat.get", path_params={"space_id": clean}, timeout=15)
    return {"space_id": clean, "side_chat": raw if isinstance(raw, dict) else {}}


def set_space_side_chat(agent, space_id: str, payload: dict) -> dict:
    """Persist the side-chat payload bound to one Space."""
    clean = _clean_id(space_id, "space_id")
    body = payload if isinstance(payload, dict) else {}
    if not body:
        raise AppError("side-chat 内容不能为空", 400)
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json(
            "spaces.side_chat.set",
            path_params={"space_id": clean},
            body=body,
            timeout=30,
        )
    return {"space_id": clean, "side_chat": raw if isinstance(raw, dict) else body}


def _normalize_card(node: dict, section_title: str) -> dict:
    """Normalize one native idea card into stable Hub fields."""
    card_id = node.get("id") or node.get("ideaCardId") or node.get("card_id") or ""
    return {
        "id": str(card_id).strip(),
        "section_title": section_title or str(node.get("section_title") or node.get("category") or ""),
        "title": str(node.get("title") or node.get("name") or "未命名灵感"),
        "summary": str(node.get("summary") or node.get("subtitle") or node.get("description") or ""),
        "prompt": str(node.get("prompt") or node.get("content") or ""),
        "layout": str(node.get("layout") or node.get("type") or ""),
    }


def _flatten_cards(raw) -> list[dict]:
    """Flatten the native sections[].cards[] payload, tolerating a flat card list."""
    sections = raw.get("sections") if isinstance(raw, dict) else raw
    if not isinstance(sections, list):
        sections = _as_list(raw, "sections", "cards")
    cards: list[dict] = []
    for section in sections:
        if not isinstance(section, dict):
            continue
        heading = str(section.get("title") or section.get("name") or "").strip()
        rows = section.get("cards")
        if not isinstance(rows, list):
            rows = [section] if section.get("id") or section.get("ideaCardId") else []
        cards.extend(_normalize_card(row, heading) for row in rows if isinstance(row, dict))
    return [card for card in cards if card["id"]]


def list_idea_cards(agent) -> list[dict]:
    """List the native idea cards offered to one Muse account."""
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("api.idea-cards.list", timeout=20)
    return _flatten_cards(raw)


def get_idea_card_detail(agent, card_id: str) -> dict:
    """Read one idea card detail payload."""
    clean = _clean_id(card_id, "ideaCardId")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("api.idea-cards.detail", path_params={"ideaCardId": clean}, timeout=20)
    return {"id": clean, "card": raw if isinstance(raw, dict) else {}}


def execute_idea_card(agent, card_id: str) -> dict:
    """Ask Muse to execute one idea card immediately."""
    clean = _clean_id(card_id, "ideaCardId")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("api.idea-cards.execute", path_params={"ideaCardId": clean}, timeout=60)
    return {"id": clean, "result": raw if isinstance(raw, dict) else {}}


def _goal_body(payload: dict) -> dict:
    """Whitelist the goal fields the Hub is allowed to change."""
    body: dict = {}
    for key, limit in _GOAL_TEXT_LIMITS.items():
        if key not in payload:
            continue
        value = str(payload.get(key) or "").strip()
        if not value or len(value) > limit or _CONTROL_CHARS.search(value):
            raise AppError(f"{key} 需为 1-{limit} 个字符", 400)
        body[key] = value
    if "paused" in payload:
        if not isinstance(payload["paused"], bool):
            raise AppError("paused 需为布尔值", 400)
        body["paused"] = payload["paused"]
    if not body:
        raise AppError("没有可更新的目标字段", 400)
    return body


def get_goal(agent, goal_id: str) -> dict:
    """Read one native goal with its official suggestions."""
    clean = _clean_id(goal_id, "goal_id")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("goals.get", path_params={"id": clean}, timeout=15)
    return {"id": clean, "goal": raw if isinstance(raw, dict) else {}}


def update_goal(agent, goal_id: str, payload: dict) -> dict:
    """Update one native goal through the whitelisted fields."""
    clean = _clean_id(goal_id, "goal_id")
    body = _goal_body(payload if isinstance(payload, dict) else {})
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("goals.update", path_params={"id": clean}, body=body, timeout=30)
    return {"id": clean, "goal": raw if isinstance(raw, dict) else body}


def decide_goal_suggestion(agent, goal_id: str, suggestion_id: str, decision: str) -> dict:
    """Accept, dismiss or reject one official goal suggestion."""
    choice = str(decision or "").strip().lower()
    if choice not in _DECISIONS:
        raise AppError("decision 需为 accept、dismiss 或 reject", 400)
    gid = _clean_id(goal_id, "goal_id")
    sid = _clean_id(suggestion_id, "suggestion_id")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json(
            "goals.suggestions.decide",
            path_params={"goal_id": gid, "suggestion_id": sid},
            body={"decision": choice},
            timeout=30,
        )
    return {
        "goal_id": gid,
        "suggestion_id": sid,
        "decision": choice,
        "result": raw if isinstance(raw, dict) else {},
    }


def list_goal_actions(agent, goal_id: str) -> list[dict]:
    """List the executed action stream of one native goal."""
    clean = _clean_id(goal_id, "goal_id")
    with _session(agent, slot=_SLOT) as gateway:
        raw = gateway.call_json("activity.goal_actions", path_params={"goal_id": clean}, timeout=20)
    rows = _as_list(raw, "actions", "events")
    return [row for row in rows if isinstance(row, dict)]


__all__ = [
    "decide_goal_suggestion",
    "execute_idea_card",
    "get_goal",
    "get_idea_card_detail",
    "get_space_asset",
    "get_space_debug",
    "get_space_side_chat",
    "list_goal_actions",
    "list_idea_cards",
    "render_space_html",
    "set_space_side_chat",
    "update_goal",
]
