"""Gateway adapters for reasoning depth, egress firewall, credentials and custom connectors."""

import ipaddress
import os
from urllib.parse import urlsplit

from app.core.exceptions import AppError
from app.services.muse_direct.transport import _session

REASONING_EFFORTS = ("low", "medium", "high")
PERMISSION_POLICIES = ("auto_allow", "always_ask", "allow", "ask", "deny")
DEFAULT_POLICY_OPTIONS = ("auto_allow", "always_ask")
DEFAULT_HITL_MODES = ("full", "standard", "off")
CREDENTIAL_FIELDS = ("name", "domains", "source", "has_auth_file")
_LIST_KEYS = ("items", "data", "results")
_METADATA_HOSTS = frozenset({"metadata", "metadata.google.internal", "169.254.169.254"})
_LOCAL_HOSTS = frozenset({"localhost", "localhost.localdomain"})
_CONNECTOR_URL_KEYS = ("endpoint", "url", "base_url", "server_url")
_CONNECTOR_KEYS = ("connector_default", "default_connector", "connector_policy")
_NETWORK_KEYS = ("network_default", "default_network", "network_policy")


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


def _text(value) -> str:
    """Coerce a gateway scalar into a trimmed string, dropping booleans and containers."""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, (str, int, float)):
        return str(value).strip()
    return ""


def _effort_of(node: dict, key: str) -> str:
    """Read one effort value from `reasoning.<key>.effort`."""
    value = node.get(key)
    effort = value.get("effort") if isinstance(value, dict) else value
    return _text(effort).lower()


def _reasoning_node(raw: dict) -> dict:
    """Locate the real `llm.reasoning` block inside a config.get payload."""
    config = raw.get("config") if isinstance(raw.get("config"), dict) else raw
    llm = config.get("llm") if isinstance(config, dict) else None
    reasoning = llm.get("reasoning") if isinstance(llm, dict) else None
    return reasoning if isinstance(reasoning, dict) else {}


def get_reasoning_config(agent) -> dict:
    """Read the root and subagent reasoning effort of one agent."""
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("config.get", timeout=15))
    node = _reasoning_node(raw)
    return {
        "root_effort": _effort_of(node, "root_agent"),
        "subagent_effort": _effort_of(node, "subagent"),
        "efforts": list(REASONING_EFFORTS),
        "available": bool(node),
    }


def _check_effort(value, label: str) -> str:
    """Validate one reasoning effort value."""
    clean = _text(value).lower()
    if clean not in REASONING_EFFORTS:
        raise AppError(f"{label}只能选择 " + " / ".join(REASONING_EFFORTS), 400)
    return clean


def _reasoning_patch(root_effort, subagent_effort) -> dict:
    """Build the minimal reasoning patch for config.update."""
    patch: dict = {}
    if root_effort is not None:
        patch["root_agent"] = {"effort": _check_effort(root_effort, "主 Agent 思考深度")}
    if subagent_effort is not None:
        patch["subagent"] = {"effort": _check_effort(subagent_effort, "子 Agent 思考深度")}
    if not patch:
        raise AppError("至少需要调整一个思考深度", 400)
    return patch


def update_reasoning_config(agent, root_effort, subagent_effort) -> dict:
    """Patch reasoning effort using the field names config.get really returns."""
    patch = _reasoning_patch(root_effort, subagent_effort)
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("config.get", timeout=15))
        if not _reasoning_node(raw):
            raise AppError("Muse 网关未返回 llm.reasoning 配置，无法更新思考深度", 400)
        gateway.call_json("config.update", body={"llm": {"reasoning": patch}}, timeout=20)
    state = get_reasoning_config(agent)
    state["updated"] = sorted(patch)
    return state


def _settings_payload(raw: dict) -> dict:
    """Unwrap the settings object returned by permissions.settings."""
    inner = raw.get("settings")
    return inner if isinstance(inner, dict) else raw


def _pick(settings: dict, keys) -> str:
    """Return the first matching string policy value."""
    for key in keys:
        value = settings.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
    return ""


def _mode_value(item) -> str:
    """Normalize one HITL mode option."""
    if isinstance(item, dict):
        return _text(item.get("value") or item.get("mode") or item.get("id")).lower()
    return _text(item).lower()


def _hitl_modes(settings: dict) -> list[str]:
    """Read advertised HITL modes, else fall back to the local whitelist."""
    for key in ("hitl_modes", "hitl_mode_options", "modes"):
        value = settings.get(key)
        if isinstance(value, list):
            modes = [mode for mode in (_mode_value(item) for item in value) if mode]
            if modes:
                return modes
    return list(DEFAULT_HITL_MODES)


def _policy_options(settings: dict) -> list[str]:
    """Read the real default-policy options from default_content blocks."""
    content = settings.get("default_content")
    blocks = content if isinstance(content, dict) else {}
    found: list[str] = []
    for key in ("connector", "network"):
        block = blocks.get(key)
        options = block.get("options") if isinstance(block, dict) else None
        if not isinstance(options, list):
            continue
        for item in options:
            value = _mode_value(item)
            if value and value not in found:
                found.append(value)
    return found or list(DEFAULT_POLICY_OPTIONS)


def get_permission_defaults(agent) -> dict:
    """Read default connector/network policies plus the real HITL mode."""
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("permissions.settings", timeout=15))
    settings = _settings_payload(raw)
    return {
        "connector_default": _pick(settings, _CONNECTOR_KEYS),
        "network_default": _pick(settings, _NETWORK_KEYS),
        "hitl_mode": _pick(settings, ("hitl_mode", "mode")),
        "hitl_modes": _hitl_modes(settings),
        "policies": _policy_options(settings),
        "available_keys": sorted(str(key) for key in settings),
    }


def _check_policy(value, label: str) -> str:
    """Validate one default permission policy value."""
    clean = _text(value).lower()
    if clean not in PERMISSION_POLICIES:
        raise AppError(f"{label}只能选择 " + " / ".join(PERMISSION_POLICIES), 400)
    return clean


def _policy_body(connector_default, network_default) -> dict:
    """Build the minimal policy patch for permissions.settings.update."""
    body: dict = {}
    if connector_default is not None:
        body["connector_default"] = _check_policy(connector_default, "连接器默认策略")
    if network_default is not None:
        body["network_default"] = _check_policy(network_default, "网络默认策略")
    if not body:
        raise AppError("至少需要调整一个默认权限策略", 400)
    return body


def _rename_policy_keys(body: dict, settings: dict) -> dict:
    """Send the field names the gateway actually reports."""
    mapping = {"connector_default": _CONNECTOR_KEYS, "network_default": _NETWORK_KEYS}
    renamed: dict = {}
    for key, value in body.items():
        real = next((name for name in mapping[key] if name in settings), key)
        renamed[real] = value
    return renamed


def update_permission_defaults(agent, connector_default, network_default) -> dict:
    """Patch default policies after a read-before-write key check."""
    body = _policy_body(connector_default, network_default)
    with _session(agent, slot="fleet") as gateway:
        settings = _settings_payload(_as_dict(gateway.call_json("permissions.settings", timeout=15)))
        body = _rename_policy_keys(body, settings)
        raw = _as_dict(gateway.call_json("permissions.settings.update", body=body, timeout=20))
    return {"applied": body, "result": raw}


def _permission_row(item: dict) -> dict:
    """Normalize one active egress grant."""
    return {
        "permission_id": _text(item.get("permission_id") or item.get("id") or item.get("key")),
        "kind": _text(item.get("kind") or item.get("type")),
        "lifetime": _text(item.get("lifetime") or item.get("duration") or item.get("expires_at")),
        "label": _text(item.get("label") or item.get("title") or item.get("name") or item.get("summary")),
        "scope": _text(item.get("scope") or item.get("host") or item.get("domain")),
    }


def list_active_permissions(agent) -> list[dict]:
    """List long-lived egress grants with normalized identifiers."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("egress.permissions.active", timeout=15)
    rows = [_permission_row(item) for item in _as_list(raw, "permissions", "active", "grants") if isinstance(item, dict)]
    return [row for row in rows if row["permission_id"]]


def _require_id(value, label: str, limit: int = 240) -> str:
    """Validate one opaque gateway identifier."""
    clean = _text(value)
    if not clean:
        raise AppError(f"{label}不能为空", 400)
    if len(clean) > limit:
        raise AppError(f"{label}过长", 400)
    return clean


def revoke_active_permission(agent, permission_id: str) -> dict:
    """Revoke one long-lived egress grant by its permission id."""
    clean = _require_id(permission_id, "授权标识")
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("egress.permissions.revoke", body={"permission_id": clean}, timeout=20))
    return {"permission_id": clean, "result": raw}


def update_hitl_mode_v2(agent, hitl_mode: str) -> dict:
    """Patch the real `hitl_mode` field instead of the legacy enabled/mode pair."""
    clean = _text(hitl_mode).lower()
    if not clean:
        raise AppError("HITL 模式不能为空", 400)
    modes = list(DEFAULT_HITL_MODES)
    with _session(agent, slot="fleet") as gateway:
        try:
            settings = _settings_payload(_as_dict(gateway.call_json("permissions.settings", timeout=15)))
            modes = _hitl_modes(settings)
        except AppError:
            raise
        except Exception:  # noqa: BLE001 - only the read-back is optional
            modes = list(DEFAULT_HITL_MODES)
        if clean not in modes:
            raise AppError("HITL 模式只支持：" + " / ".join(modes), 400)
        raw = _as_dict(gateway.call_json("egress.permissions.hitl", body={"hitl_mode": clean}, timeout=20))
    return {"hitl_mode": clean, "result": raw}


def _allowed_hosts() -> set[str]:
    """Explicit operator whitelist for internal Hub endpoints."""
    raw = os.getenv("MUSE_CUSTOM_CONNECTOR_ALLOWED_HOSTS", "")
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def _validate_public_url(url) -> str:
    """Reject non-HTTP, loopback, private and metadata targets (SSRF guard)."""
    clean = _text(url)
    parsed = urlsplit(clean)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise AppError("端点仅支持 http:// 或 https:// 地址", 400)
    host = parsed.hostname.lower()
    if host in _allowed_hosts():
        return clean
    if host in _LOCAL_HOSTS or host.endswith(".localhost") or host in _METADATA_HOSTS:
        raise AppError("端点不能指向内网或云元数据地址", 400)
    if host.endswith(".internal") or host.endswith(".local"):
        raise AppError("端点不能指向内网或云元数据地址", 400)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return clean
    blocked = address.is_private or address.is_loopback or address.is_link_local
    if blocked or address.is_reserved or address.is_multicast or address.is_unspecified:
        raise AppError("端点不能指向内网或云元数据地址", 400)
    return clean


def _url_key(rows: list) -> str:
    """Reuse the URL field name the gateway already reports for connectors."""
    for row in rows:
        if isinstance(row, dict):
            for key in _CONNECTOR_URL_KEYS:
                if key in row:
                    return key
    return "endpoint"


def _connector_row(item: dict) -> dict:
    """Normalize one custom connector row."""
    return {
        "id": _text(item.get("id") or item.get("connector_id") or item.get("name")),
        "name": _text(item.get("name") or item.get("title")),
        "endpoint": _text(item.get("endpoint") or item.get("url") or item.get("base_url")),
        "description": _text(item.get("description") or item.get("summary")),
        "status": _text(item.get("status") or item.get("state")),
    }


def list_custom_connectors(agent) -> list[dict]:
    """List registered custom connectors."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("custom_connectors.list", body={}, timeout=15)
    return [_connector_row(item) for item in _as_list(raw, "connectors") if isinstance(item, dict)]


def _connector_body(payload: dict, url_key: str) -> dict:
    """Validate and build a custom connector registration body."""
    name = _text(payload.get("name"))
    if not name or len(name) > 80:
        raise AppError("连接器名称必填且不超过 80 个字符", 400)
    endpoint = _validate_public_url(payload.get("endpoint") or payload.get("url"))
    body = {"name": name, url_key: endpoint}
    description = _text(payload.get("description"))[:300]
    if description:
        body["description"] = description
    return body


def register_custom_connector(agent, payload: dict) -> dict:
    """Register a custom connector after SSRF validation."""
    data = payload if isinstance(payload, dict) else {}
    with _session(agent, slot="fleet") as gateway:
        rows = _as_list(gateway.call_json("custom_connectors.list", body={}, timeout=15), "connectors")
        body = _connector_body(data, _url_key(rows))
        gateway.call_json("custom_connectors.register", body=body, timeout=20)
    return {"name": body["name"], "endpoint": body.get("endpoint") or body.get("url") or "", "ok": True}


def delete_custom_connector(agent, connector_id: str) -> dict:
    """Delete one custom connector by id."""
    clean = _require_id(connector_id, "连接器标识", 200)
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("custom_connectors.delete", body={"id": clean}, timeout=20))
    return {"id": clean, "result": raw}


def _credential_domains(value) -> list[str]:
    """Normalize the domains list of one credential entry."""
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, list):
        return [_text(part) for part in value if _text(part)]
    return []


def _credential_row(item: dict) -> dict:
    """Whitelist-only credential view: never forward token/secret/cookie/password keys."""
    return {
        "name": _text(item.get("name") or item.get("id")),
        "domains": _credential_domains(item.get("domains")),
        "source": _text(item.get("source") or item.get("origin")),
        "has_auth_file": bool(item.get("has_auth_file") or item.get("hasAuthFile")),
    }


def list_credentials_metadata(agent) -> list[dict]:
    """List credential metadata with the strict key whitelist applied."""
    with _session(agent, slot="fleet") as gateway:
        raw = gateway.call_json("credentials.list", timeout=15)
    return [_credential_row(item) for item in _as_list(raw, "credentials") if isinstance(item, dict)]


def delete_credential(agent, name: str) -> dict:
    """Delete one stored credential by name."""
    clean = _require_id(name, "凭据名称", 200)
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("credentials.delete", body={"name": clean}, timeout=20))
    return {"name": clean, "result": raw}


def get_connector_connect_info(agent, connector_id: str) -> dict:
    """Read connect info for one connector; the id travels as a path parameter."""
    clean = _require_id(connector_id, "连接器标识", 200)
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("connectors.connect_info", path_params={"id": clean}, timeout=15))
    return raw


def disconnect_connector(agent, connector_id: str) -> dict:
    """Disconnect one connector; the id travels as a path parameter."""
    clean = _require_id(connector_id, "连接器标识", 200)
    with _session(agent, slot="fleet") as gateway:
        raw = _as_dict(gateway.call_json("connectors.disconnect", path_params={"id": clean}, timeout=20))
    return raw


__all__ = [
    "REASONING_EFFORTS",
    "PERMISSION_POLICIES",
    "DEFAULT_HITL_MODES",
    "CREDENTIAL_FIELDS",
    "get_reasoning_config",
    "update_reasoning_config",
    "get_permission_defaults",
    "update_permission_defaults",
    "list_active_permissions",
    "revoke_active_permission",
    "update_hitl_mode_v2",
    "list_custom_connectors",
    "register_custom_connector",
    "delete_custom_connector",
    "list_credentials_metadata",
    "delete_credential",
    "get_connector_connect_info",
    "disconnect_connector",
]
