"""Gateway adapters for fleet-wide Muse model, skill, connector and inbox control."""

import json
import re

from app.core.exceptions import AppError
from app.services.error_text import _friendly_error, is_transient_error
from app.services.muse_direct.errors import MuseMailDisabledError, MuseMailMissingError
from app.services.muse_direct.transport import _is_connection_closed, _session

SPACE_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,120}$")
_LIST_KEYS = ("items", "data", "results")
MAIL_ENABLED = "enabled"
MAIL_CREATABLE = "creatable"
MAIL_UNAVAILABLE = "unavailable"
_MAIL_DISABLED_CODE = "email_not_enabled"
_MAIL_MISSING_CODE = "emailMailboxNotFound"
_MAIL_HANDLE_STRIP = re.compile(r"[^a-z0-9.-]+")
_HANDLE_MIN = 3
_HANDLE_MAX = 32


def _as_list(raw, *keys) -> list:
    """Extract the first list payload from a gateway response."""
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return []
    for key in (*keys, *_LIST_KEYS):
        value = raw.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = _as_list(value, *keys)
            if nested:
                return nested
    return []


def _as_dict(raw) -> dict:
    """Coerce one gateway object payload into a dictionary."""
    return raw if isinstance(raw, dict) else {"value": raw}


def _normalize_skill(item: dict) -> dict:
    """Normalize one skill row across gateway versions."""
    skill_id = str(item.get("id") or item.get("skill_id") or item.get("slug") or item.get("name") or "")
    disabled = item.get("disabled")
    if not isinstance(disabled, bool):
        enabled = item.get("enabled")
        disabled = (not enabled) if isinstance(enabled, bool) else False
    return {
        "id": skill_id,
        "name": str(item.get("name") or item.get("title") or skill_id),
        "description": str(item.get("description") or item.get("summary") or ""),
        "disabled": disabled,
        "source": str(item.get("source") or ""),
    }


def _normalize_account(item: dict) -> dict:
    """Normalize one connector account row."""
    account_id = str(item.get("id") or item.get("account_id") or "")
    return {
        "id": account_id,
        "label": str(item.get("label") or item.get("name") or account_id),
        "status": str(item.get("status") or ""),
        "connected": bool(item.get("connected", item.get("ok", False))),
    }


_CONNECTOR_NATIVE_KINDS = ("native", "builtin", "built_in", "first_party")
_CONNECTOR_MCP_KINDS = ("mcp", "mcp_server", "remote_mcp", "http", "sse", "streamable_http")


def _connector_transport(item: dict) -> str:
    """Classify a connector as Meta-native or external MCP."""
    raw = str(
        item.get("transport") or item.get("connector_type") or item.get("type") or item.get("kind") or ""
    ).lower()
    if raw in _CONNECTOR_NATIVE_KINDS or item.get("native") is True or item.get("is_native") is True:
        return "native"
    if raw in _CONNECTOR_MCP_KINDS:
        return "mcp"
    if item.get("mcp") or item.get("server_url") or item.get("mcp_url") or item.get("endpoint"):
        return "mcp"
    return "native"


def _normalize_connector(item: dict) -> dict:
    """Normalize one connector row; Meta reports `state` (connected/disconnected) plus `needs_reauth`."""
    connector_id = str(item.get("id") or item.get("connector_id") or item.get("name") or "")
    accounts = [row for row in item.get("accounts") or [] if isinstance(row, dict)]
    state = str(item.get("state") or item.get("status") or "")
    connected = item.get("connected")
    if not isinstance(connected, bool):
        connected = state.lower() in ("connected", "active", "linked") or bool(item.get("ok"))
    return {
        "id": connector_id,
        "name": str(item.get("name") or item.get("title") or connector_id),
        "status": state,
        "connected": connected,
        "needs_reauth": bool(item.get("needs_reauth")),
        "description": str(item.get("description") or ""),
        "icon_url": str(item.get("icon_url") or ""),
        "transport": _connector_transport(item),
        "accounts": [_normalize_account(row) for row in accounts],
    }


def _normalize_space(item: dict) -> dict:
    """Normalize one Space row."""
    slug = str(item.get("slug") or item.get("id") or item.get("name") or "")
    preview = item.get("preview_image")
    preview = preview if isinstance(preview, dict) else {}
    return {
        "slug": slug,
        "name": str(item.get("name") or item.get("title") or slug),
        "description": str(item.get("description") or ""),
        "updated_at": item.get("updated_at") or item.get("updatedAt"),
        "visibility": str(item.get("visibility") or ""),
        "is_shared": bool(item.get("is_shared")),
        "construction_status": str(item.get("construction_status") or ""),
        "preview_card_url": str(preview.get("preview_card_url") or ""),
    }


def _format_addr(name: str, addr: str) -> str:
    """Combine display name and email address cleanly."""
    clean_name, clean_addr = str(name or "").strip(), str(addr or "").strip()
    if clean_name and clean_addr and clean_name != clean_addr:
        return f"{clean_name} <{clean_addr}>"
    return clean_addr or clean_name


def _normalize_thread(item: dict) -> dict:
    """Normalize one mailbox thread row."""
    thread_id = str(item.get("id") or item.get("thread_id") or item.get("threadId") or "")
    last = item.get("last_message") if isinstance(item.get("last_message"), dict) else {}
    participants = item.get("participants") if isinstance(item.get("participants"), list) else []
    sender = _format_addr(last.get("header_from_name"), last.get("header_from"))
    fallback_sender = str(item.get("from") or item.get("sender") or (participants[0] if participants else ""))
    return {
        "id": thread_id,
        "subject": str(item.get("subject") or item.get("title") or last.get("subject") or "(无主题)"),
        "snippet": str(item.get("snippet") or item.get("preview") or item.get("summary") or last.get("preview") or ""),
        "from": sender or fallback_sender,
        "updated_at": item.get("updated_at") or item.get("updatedAt") or item.get("date") or last.get("date") or last.get("created_at"),
        "unread": bool(item.get("unread")),
    }


def _normalize_attachments(item: dict) -> list[dict]:
    """Expose the attachment index list the mailbox drawer needs to download."""
    raw = item.get("attachments") or item.get("attachment_meta") or item.get("files")
    if not isinstance(raw, list):
        return []
    rows: list[dict] = []
    for position, entry in enumerate(raw):
        if not isinstance(entry, dict):
            continue
        index = entry.get("index", entry.get("attachment_index", entry.get("id")))
        try:
            index = int(index)
        except (TypeError, ValueError):
            index = position
        rows.append(
            {
                "index": index,
                "filename": str(entry.get("filename") or entry.get("name") or entry.get("file_name") or "附件"),
                "size": int(entry.get("size") or entry.get("size_bytes") or entry.get("byte_size") or 0),
                "mime_type": str(entry.get("mime_type") or entry.get("content_type") or entry.get("type") or ""),
            }
        )
    return rows


def _normalize_message(item: dict) -> dict:
    """Normalize one email message body."""
    body = (
        item.get("text_body")
        or item.get("extracted_text")
        or item.get("body")
        or item.get("text")
        or item.get("content")
        or item.get("preview")
        or item.get("html_body")
        or ""
    )
    if isinstance(body, dict):
        body = body.get("text") or body.get("html") or ""
    raw_to = item.get("header_to") or item.get("to") or item.get("recipient") or ""
    to_text = ", ".join(str(x) for x in raw_to if x) if isinstance(raw_to, list) else str(raw_to)
    sender = _format_addr(item.get("header_from_name"), item.get("header_from")) or str(item.get("from") or item.get("sender") or "")
    return {
        "id": str(item.get("id") or item.get("message_id") or ""),
        "from": sender,
        "to": to_text,
        "subject": str(item.get("subject") or ""),
        "body": str(body),
        "created_at": item.get("date") or item.get("created_at") or item.get("createdAt"),
        "attachments": _normalize_attachments(item),
    }


def _normalize_model(raw) -> dict:
    """Expose selected/default/available models with stable keys across gateway versions."""
    data = _as_dict(raw)
    options = [row for row in data.get("available_models") or [] if isinstance(row, dict)]
    selected = str(data.get("selected_model") or data.get("model") or data.get("id") or "")
    return {
        "selected": selected,
        "display_name": str(data.get("display_name") or selected),
        "default": str(data.get("default_model") or ""),
        "available": [
            {
                "id": str(row.get("id") or ""),
                "display_name": str(row.get("display_name") or row.get("id") or ""),
                "context_window_tokens": row.get("context_window_tokens"),
                "preview": bool(row.get("preview_model")),
            }
            for row in options if row.get("id")
        ],
    }


def get_model(agent, *, slot: str = "fleet") -> dict:
    """Read the active model for one agent."""
    with _session(agent, slot=slot) as gateway:
        raw = gateway.call_json("model.get", body={}, timeout=15)
    return _normalize_model(raw)


def set_model(agent, model: str) -> dict:
    """Switch the active model for one agent."""
    clean = str(model or "").strip()
    if not clean:
        raise AppError("模型标识不能为空", 400)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("model.set", body={"model": clean}, timeout=15)
    return _normalize_model(raw)


_SKILLS_UNAVAILABLE = "Meta 官方网关已下线技能接口（/skills 返回 route not found），该账号暂不支持在 Hub 内管理技能"


def _route_missing(exc: BaseException) -> bool:
    """Detect a gateway 404 route-not-found anywhere in the exception chain."""
    current: BaseException | None = exc
    while current is not None:
        if getattr(current, "status", None) == 404 or "route not found" in str(current).lower():
            return True
        current = current.__cause__
    return False


def _call_skills(agent, route: str, body: dict | None = None, *, slot: str = "fleet"):
    """Call a skills route, translating a retired route into a clear business error."""
    try:
        with _session(agent, slot=slot) as gateway:
            return gateway.call_json(route, body=body, timeout=15)
    except AppError:
        raise
    except Exception as exc:
        if _route_missing(exc):
            raise AppError(_SKILLS_UNAVAILABLE, 404) from exc
        raise


def list_skills(agent, *, slot: str = "fleet") -> list[dict]:
    """List skills exposed by the agent gateway."""
    raw = _call_skills(agent, "skills.list", slot=slot)
    return [_normalize_skill(item) for item in _as_list(raw, "skills") if isinstance(item, dict)]


def set_skill_disabled(agent, skill_id: str, disabled: bool) -> dict:
    """Enable or disable one skill."""
    clean = str(skill_id or "").strip()
    if not clean:
        raise AppError("技能标识不能为空", 400)
    raw = _call_skills(agent, "skills.set_disabled", {"skill_id": clean, "disabled": bool(disabled)})
    return raw if isinstance(raw, dict) else {"ok": bool(raw)}


def list_connectors(agent, *, slot: str = "fleet") -> list[dict]:
    """List connectors and their linked accounts."""
    with _session(agent, slot=slot) as gateway:
        raw = gateway.call_json("connectors.list", timeout=15)
    return [_normalize_connector(item) for item in _as_list(raw, "connectors") if isinstance(item, dict)]


def reconnect_connector(agent, connector_id: str, account_id: str | None = None) -> dict:
    """Reconnect a connector, optionally targeting one account."""
    clean = str(connector_id or "").strip()
    if not clean:
        raise AppError("连接器标识不能为空", 400)
    path_params: dict = {"id": clean}
    route = "connectors.reconnect"
    if account_id:
        route = "connectors.accounts_reconnect"
        path_params["account_id"] = str(account_id)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json(route, path_params=path_params, body={}, timeout=15)
    return raw if isinstance(raw, dict) else {"ok": bool(raw)}


def _error_payload_text(exc: BaseException) -> str:
    """Flatten a gateway error payload into searchable text."""
    payload = getattr(exc, "payload", None)
    if payload is None:
        return str(exc)
    if isinstance(payload, str):
        return payload
    try:
        return json.dumps(payload, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(payload)


def _raise_mail_state(exc: BaseException) -> None:
    """Re-raise Muse Mail permission failures as explicit mailbox states."""
    text = _error_payload_text(exc)
    if _MAIL_DISABLED_CODE in text:
        raise MuseMailDisabledError("该账号未由 Meta 开放 Muse Mail，无法在此开通") from exc
    if _MAIL_MISSING_CODE in text:
        raise MuseMailMissingError("该账号具备 Muse Mail 资格，可直接创建邮箱") from exc


def _email_call(agent, route: str, *, body=None, path_params=None, timeout: float = 20.0):
    """Call one email route and classify Muse Mail permission failures."""
    with _session(agent, slot="fleet") as gateway:
        try:
            return gateway.call_json(route, body=body, path_params=path_params, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - classified below
            _raise_mail_state(exc)
            raise


_HANDLE_RULE = "邮箱前缀需 3~32 位，包含至少一个小写字母，仅限小写字母/数字/点/连字符"


def _clean_handle(value: str) -> str:
    """Strip and squeeze one raw handle into the allowed character set."""
    slug = _MAIL_HANDLE_STRIP.sub("-", str(value or "").strip().lower()).strip("-.")
    return re.sub(r"-{2,}", "-", slug)


def _handle_valid(value: str) -> bool:
    """Require 3-32 characters including at least one lowercase letter."""
    return _HANDLE_MIN <= len(value) <= _HANDLE_MAX and bool(re.search(r"[a-z]", value))


def _proposed_handle(agent) -> str:
    """Derive a valid default Muse Mail handle from one agent handle."""
    slug = _clean_handle(agent.handle)[:_HANDLE_MAX].strip("-.")
    if len(slug) < _HANDLE_MIN:
        slug = f"{slug}-{agent.id}".strip("-") if slug else f"muse-{agent.id}"
    if not re.search(r"[a-z]", slug):
        slug = f"muse-{slug}"[:_HANDLE_MAX].strip("-.")
    return slug


def get_email_inbox(agent, cursor: str | None = None) -> dict:
    """Read the agent's dedicated mailbox and latest threads in one session."""
    body: dict = {"limit": 50}
    if cursor:
        body["cursor"] = cursor
    with _session(agent, slot="fleet") as gateway:
        try:
            mailbox = gateway.call_json("email.mailbox.get", body={}, timeout=15)
            threads = gateway.call_json("email.threads.list", body=body, timeout=15)
        except Exception as exc:  # noqa: BLE001 - classified below
            _raise_mail_state(exc)
            raise
    return {
        "mailbox": _as_dict(mailbox),
        "threads": [_normalize_thread(item) for item in _as_list(threads, "threads") if isinstance(item, dict)],
    }


def get_email_state(agent) -> dict:
    """Resolve one account's Muse Mail state without raising on permission errors."""
    try:
        inbox = get_email_inbox(agent)
    except MuseMailDisabledError as exc:
        return {"state": MAIL_UNAVAILABLE, "mailbox": {}, "threads": [], "message": str(exc)}
    except MuseMailMissingError as exc:
        return {"state": MAIL_CREATABLE, "mailbox": {}, "threads": [], "message": str(exc)}
    return {"state": MAIL_ENABLED, "mailbox": inbox["mailbox"], "threads": inbox["threads"], "message": None}


def check_email_handle(agent, handle: str) -> dict:
    """Ask Meta whether a mailbox prefix can still be claimed."""
    clean = _clean_handle(handle)
    if not _handle_valid(clean):
        return {"handle": clean, "available": False, "reason": _HANDLE_RULE}
    raw = _email_call(
        agent,
        "email.mailbox.address_availability",
        path_params={"handle": clean},
        timeout=15,
    )
    data = _as_dict(raw)
    status = str(data.get("status") or data.get("availability") or "").upper()
    available = bool(data.get("available")) or status in {"AVAILABLE", "OK"}
    reason = str(data.get("reason") or data.get("message") or data.get("detail") or "")
    return {"handle": clean, "available": available, "reason": reason}


def create_email_mailbox(agent, handle: str | None = None, name: str | None = None) -> dict:
    """Create one account's Muse Mail mailbox with a validated handle."""
    explicit = str(handle or "").strip()
    if explicit:
        clean = _clean_handle(explicit)
        if not _handle_valid(clean):
            raise AppError(_HANDLE_RULE, 400)
    else:
        clean = _proposed_handle(agent)
    display = str(name or "").strip()[:80] or str(agent.display_name or agent.handle or clean)
    raw = _email_call(agent, "email.mailbox.create", body={"handle": clean, "name": display}, timeout=30)
    return _as_dict(raw)


def get_email_thread(agent, thread_id: str) -> list[dict]:
    """Read all messages in one email thread."""
    clean = str(thread_id or "").strip()
    if not clean:
        raise AppError("邮件线程标识不能为空", 400)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("email.threads.get", path_params={"thread_id": clean}, timeout=15)
    rows = _as_list(raw, "messages")
    if not rows and isinstance(raw, dict) and (raw.get("text_body") or raw.get("body") or raw.get("text")):
        rows = [raw]
    return [_normalize_message(item) for item in rows if isinstance(item, dict)]


_EGRESS_HISTORY_LIMIT = 20
_EGRESS_SUMMARY_MAX_KEYS = 40
_EGRESS_TEXT_LIMIT = 120


def _egress_scalar(value):
    """Project one permission value to a bounded scalar or count."""
    if isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:_EGRESS_TEXT_LIMIT]
    if isinstance(value, (list, tuple, dict, set)):
        return len(value)
    return None


def _egress_permission_summary(raw) -> dict:
    """Flatten egress permissions into a small dict of switches and counts."""
    data = raw if isinstance(raw, dict) else {}
    sources = [data]
    settings = data.get("settings")
    if isinstance(settings, dict):
        sources.append(settings)
    summary: dict = {}
    for source in sources:
        for key, value in source.items():
            if len(summary) >= _EGRESS_SUMMARY_MAX_KEYS:
                return summary
            name = str(key)[:60]
            if not name or name in summary:
                continue
            scalar = _egress_scalar(value)
            if scalar is not None:
                summary[name] = scalar
    return summary


def _egress_history_text(item: dict, keys) -> str:
    """Return the first short scalar text for one history summary field."""
    for key in keys:
        value = item.get(key)
        if isinstance(value, (str, int, float, bool)):
            text = str(value).strip()
            if text:
                return text[:_EGRESS_TEXT_LIMIT]
    return ""


def _egress_history_decision(item: dict) -> str:
    """Normalize an approval decision to bounded text."""
    for key in ("decision", "status", "verdict", "result", "outcome", "approved"):
        value = item.get(key)
        if isinstance(value, bool):
            return "已允许" if value else "已拒绝"
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()[:60]
    return ""


def _egress_history_summary(raw_items: list) -> list[dict]:
    """Normalize recent approval history rows to bounded summary fields."""
    rows: list[dict] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        rows.append({
            "time": _egress_history_text(item, ("created_at", "createdAt", "timestamp", "ts", "decided_at", "approved_at", "date", "time")),
            "action": _egress_history_text(item, ("action", "type", "kind", "operation", "method", "tool", "event")),
            "target": _egress_history_text(item, ("target", "host", "domain", "url", "destination", "resource", "connector", "subject", "scope")),
            "decision": _egress_history_decision(item),
            "note": _egress_history_text(item, ("note", "reason", "summary", "message", "detail", "description", "text")),
        })
        if len(rows) >= _EGRESS_HISTORY_LIMIT:
            break
    return rows


def _egress_call(agent, method: str, timeout: int = 15, *, slot: str = "fleet"):
    """Retry one fleet route once on a transient transport failure."""
    for attempt in range(2):
        try:
            with _session(agent, slot=slot) as gateway:
                return gateway.call_json(method, body={}, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - only dead sockets get one fresh retry
            if attempt == 0 and (_is_connection_closed(exc) or is_transient_error(exc)):
                continue
            raise
    return {}


def get_egress_overview(agent, *, slot: str = "fleet") -> dict:
    """Read a bounded egress permission summary and normalized approval history."""
    result: dict = {"permissions": {}, "history": [], "history_total": 0, "errors": {}}
    try:
        raw_permissions = _egress_call(agent, "egress.permissions", slot=slot)
        result["permissions"] = _egress_permission_summary(raw_permissions)
    except Exception as exc:  # noqa: BLE001 - degrade one field only
        result["errors"]["permissions"] = _friendly_error(exc)
    try:
        raw = _egress_call(agent, "egress.approval.history", slot=slot)
        items = [item for item in _as_list(raw, "history", "approvals") if isinstance(item, dict)]
        result["history_total"] = len(items)
        result["history"] = _egress_history_summary(items)
    except Exception as exc:  # noqa: BLE001 - degrade one field only
        result["errors"]["history"] = _friendly_error(exc)
    return result


def update_egress_hitl(agent, payload: dict) -> dict:
    """Update whitelisted HITL switches on the egress firewall."""
    if not isinstance(payload, dict) or not payload:
        raise AppError("HITL 更新字段不能为空", 400)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("egress.permissions.hitl", body=payload, timeout=15)
    return raw if isinstance(raw, dict) else {"ok": bool(raw)}


def list_spaces(agent, *, slot: str = "fleet") -> list[dict]:
    """List Spaces owned by the agent account."""
    with _session(agent, slot=slot) as gateway:
        raw = gateway.call_json("spaces.list", timeout=15)
    return [_normalize_space(item) for item in _as_list(raw, "spaces") if isinstance(item, dict)]


def export_space_html(agent, slug: str) -> bytes:
    """Export one Space as sandboxed HTML bytes."""
    clean = str(slug or "").strip()
    if not SPACE_SLUG_PATTERN.fullmatch(clean):
        raise AppError("非法的 Space slug", 400)
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.request("spaces.export_html", path_params={"slug": clean}, timeout=30)
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw)
    if isinstance(raw, str):
        return raw.encode("utf-8")
    if isinstance(raw, dict):
        return str(raw.get("html") or raw.get("content") or "").encode("utf-8")
    raise AppError("Space 导出内容为空", 400)


__all__ = [
    "SPACE_SLUG_PATTERN",
    "get_model",
    "set_model",
    "list_skills",
    "set_skill_disabled",
    "list_connectors",
    "reconnect_connector",
    "get_email_inbox",
    "get_email_thread",
    "get_egress_overview",
    "update_egress_hitl",
    "list_spaces",
    "export_space_html",
]
