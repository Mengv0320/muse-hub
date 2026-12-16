"""Native Meta Sentinel firewall adapters: editable approvals, egress rules and protocols."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

from app.services.muse_direct.errors import MuseDirectError
from app.services.muse_direct.transport import _session

MAX_RULES = 200
MAX_RECIPIENTS = 50
MAX_TEXT = 20000
_APPROVAL_KEY = re.compile(r"^[A-Za-z0-9._:-]{1,200}$")
_CONNECTOR_KEY = re.compile(r"^[A-Za-z0-9._:-]{1,120}$")
_CONNECTOR_FIELD = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_PROTOCOL_KEY = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
_HOST_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_CONTROL = re.compile(r"[\x00-\x20\x7f]")
_POLICY_CODES = ("auto_allow", "always_ask", "allow", "ask", "deny")
_EDIT_FIELDS = ("subject", "body", "recipients")


class FirewallValidationError(MuseDirectError):
    """Raised when local validation rejects a firewall payload before sending."""


def _error(detail: str) -> FirewallValidationError:
    """Build one validation error for an invalid firewall payload."""
    return FirewallValidationError(detail)


def _text(value) -> str:
    """Return a trimmed scalar as text without raising on odd payload shapes."""
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, (str, int, float)):
        return str(value).strip()
    return ""


def _as_dict(raw) -> dict:
    """Coerce a gateway payload into a dict."""
    return raw if isinstance(raw, dict) else {}


def _as_list(raw) -> list:
    """Coerce a gateway payload into a list."""
    return raw if isinstance(raw, list) else []


def _safe_int(value) -> int | None:
    """Parse an optional int on read paths, returning None instead of raising."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _is_domain(host: str) -> bool:
    """Check a dotted hostname made of RFC-1035 style labels."""
    labels = host.split(".")
    if len(labels) < 2:
        return False
    if any(not label or len(label) > 63 for label in labels):
        return False
    return all(_HOST_LABEL.fullmatch(label) for label in labels)


def _clean_host(value) -> str:
    """Validate a hostname or IP address; reject blanks, spaces and wildcards."""
    raw = _text(value)
    if not raw or len(raw) > 253:
        raise _error("域名或 IP 不能为空且长度不能超过 253 个字符")
    if _CONTROL.search(raw):
        raise _error("域名或 IP 不能包含空格、换行或控制字符")
    host = raw.strip("[]").rstrip(".").lower()
    if host.startswith("*."):
        domain = host[2:]
        if "*" in domain or not _is_domain(domain):
            raise _error("通配域名只支持 *.example.com 形式，且必须包含主域名")
        return f"*.{domain}"
    if "*" in host or "/" in host or "@" in host or "://" in host:
        raise _error("域名规则只能填写主机名或 IP，不能带协议、路径或通配符")
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    if not _is_domain(host):
        raise _error("不是合法的域名或 IP 地址")
    return host


def _clean_port(value) -> int | None:
    """Validate an optional 1-65535 TCP port."""
    if value is None or value == "":
        return None
    port = _safe_int(value)
    if port is None or not 1 <= port <= 65535:
        raise _error("端口必须是 1-65535 之间的整数")
    return port


def _rule_row(item) -> dict:
    """Validate one submitted network rule."""
    if not isinstance(item, dict):
        raise _error("每条网络规则必须是包含 host 的对象")
    host = _clean_host(item.get("host") or item.get("hostname") or item.get("domain"))
    port = _clean_port(item.get("port"))
    note = _text(item.get("note") or item.get("label"))[:120]
    row = {"host": host}
    if port is not None:
        row["port"] = port
    if note:
        row["note"] = note
    return row


def _split_host_port(value: str) -> tuple[str, str]:
    """Split host:port, [v6]:port or [v6] without breaking a bare IPv6 address."""
    text = value.strip()
    if text.startswith("["):
        host, _, rest = text.partition("]")
        return host[1:], rest[1:] if rest.startswith(":") else ""
    if text.count(":") == 1:
        host, _, port = text.partition(":")
        return host, port
    return text, ""


def _wire_rule(row: dict) -> dict:
    """Strip read-only fields before sending one allowlist row to Sentinel."""
    wire = {"host": row["host"]}
    if row.get("port"):
        wire["port"] = row["port"]
    if row.get("note"):
        wire["note"] = row["note"]
    return wire


def _normalize_rule(item) -> dict:
    """Normalize one gateway rule row for the read API."""
    if isinstance(item, str):
        host, port = _split_host_port(item)
        return {"host": host.strip(), "port": _safe_int(port), "note": "", "enabled": True}
    if not isinstance(item, dict):
        return {}
    host = _text(
        item.get("host") or item.get("hostname") or item.get("domain") or item.get("value") or item.get("pattern")
    )
    port = _safe_int(item.get("port"))
    enabled = item.get("enabled")
    return {
        "host": host,
        "port": port if port and 1 <= port <= 65535 else None,
        "note": _text(item.get("note") or item.get("label"))[:120],
        "enabled": True if enabled is None else bool(enabled),
    }


def _network_rules(raw) -> list[dict]:
    """Read the allowlist out of any egress.permissions payload shape."""
    data = _as_dict(raw)
    rows = data.get("network_rules")
    if rows is None:
        rows = data.get("rules") or data.get("hosts") or data.get("allowlist")
    if isinstance(rows, dict):
        rows = rows.get("rules") or rows.get("items") or []
    if not isinstance(rows, list):
        return []
    return [row for row in (_normalize_rule(item) for item in rows) if row.get("host")]


def _permissions_payload(raw) -> dict:
    """Unwrap an optional permissions or egress envelope."""
    data = _as_dict(raw)
    for key in ("permissions", "egress"):
        inner = data.get(key)
        if isinstance(inner, dict):
            return inner
    return data


def _settings_payload(raw) -> dict:
    """Unwrap an optional settings envelope from permissions.settings."""
    data = _as_dict(raw)
    inner = data.get("settings")
    return inner if isinstance(inner, dict) else data


def _mode_options(item: dict) -> list[str]:
    """Collect the selectable modes of one protocol switch."""
    raw = item.get("mode_options") or item.get("modes") or item.get("options")
    options: list[str] = []
    if isinstance(raw, dict):
        options = [str(key) for key in raw]
    elif isinstance(raw, list):
        for option in raw:
            if isinstance(option, str):
                options.append(option)
            elif isinstance(option, dict):
                value = _text(option.get("value") or option.get("key") or option.get("mode"))
                if value:
                    options.append(value)
    return [option.strip().lower() for option in options if option.strip()]


def _protocol_row(item, fallback_key: str = "") -> dict:
    """Normalize one protocol switch row."""
    if not isinstance(item, dict):
        return {}
    key = _text(item.get("key") or item.get("protocol") or item.get("id") or fallback_key).lower()
    if not key:
        return {}
    ports = item.get("ports")
    port_rows = [port for port in map(_safe_int, ports) if port and 1 <= port <= 65535] if isinstance(ports, list) else []
    return {
        "key": key,
        "title": _text(item.get("title") or item.get("name") or item.get("label")) or key,
        "description": _text(item.get("description") or item.get("summary")),
        "ports": port_rows,
        "mode": _text(item.get("mode") or item.get("value") or item.get("current")).lower(),
        "mode_options": _mode_options(item),
    }


def _protocol_rows(settings: dict) -> list[dict]:
    """Read protocol switches from list or dict payloads."""
    raw = settings.get("protocols")
    if raw is None:
        raw = settings.get("protocol_switches") or settings.get("network_protocols")
    rows = []
    if isinstance(raw, list):
        rows = [_protocol_row(item) for item in raw]
    elif isinstance(raw, dict):
        rows = [_protocol_row(item, str(key)) for key, item in raw.items()]
    return [row for row in rows if row.get("key")]


def _mode_of(settings: dict, permissions: dict, key: str) -> str:
    """Read one global mode flag from settings, then from permissions."""
    node_key = key[: -len("_mode")] if key.endswith("_mode") else key
    for source in (settings, permissions):
        value = _text(source.get(key)).lower()
        if value:
            return value
        node = source.get(node_key)
        if isinstance(node, dict):
            value = _text(node.get("mode") or node.get("value")).lower()
            if value:
                return value
    return ""


def _require_approval_id(value) -> str:
    """Validate an approval identifier before it reaches a path parameter."""
    clean = _text(value)
    if not _APPROVAL_KEY.fullmatch(clean):
        raise _error("审批编号非法")
    return clean


def _recipient(value) -> str:
    """Normalize one recipient entry into a display string."""
    if isinstance(value, dict):
        address = _text(value.get("email") or value.get("address") or value.get("id"))
        name = _text(value.get("name") or value.get("display_name"))
        return f"{name} <{address}>" if name and address else (address or name)
    return _text(value)


def _recipients(raw) -> list[str]:
    """Normalize recipients from a list or comma separated text."""
    if isinstance(raw, str):
        rows = [_text(part) for part in re.split(r"[,;]", raw)]
    elif isinstance(raw, list):
        rows = [_recipient(item) for item in raw]
    else:
        rows = []
    return [row for row in rows if row][:MAX_RECIPIENTS]


def _validate_recipients(raw) -> list[str]:
    """Validate submitted recipients for length and control characters."""
    rows = _recipients(raw)
    if not rows:
        raise _error("收件人不能为空")
    if any(len(row) > 320 or _CONTROL.search(row) for row in rows):
        raise _error("收件人包含非法字符或长度超限")
    return rows


def _body_text(data: dict) -> str:
    """Extract a plain text body from string or rich payload shapes."""
    body = data.get("body") or data.get("content") or data.get("text")
    if isinstance(body, str):
        return body
    if isinstance(body, dict):
        for key in ("text", "plain", "content", "value", "html"):
            value = body.get(key)
            if isinstance(value, str) and value.strip():
                return value
    return ""


def _normalize_editable(raw, approval_id: str) -> dict:
    """Shape the editable draft into the frontend contract."""
    data = _as_dict(raw)
    for key in ("editable_message", "message", "draft"):
        inner = data.get(key)
        if isinstance(inner, dict):
            data = inner
            break
    editable = data.get("editable")
    if not isinstance(editable, bool):
        editable = bool(data.get("can_edit", True))
    return {
        "approval_id": approval_id,
        "subject": _text(data.get("subject") or data.get("title")),
        "body": _body_text(data),
        "recipients": _recipients(data.get("recipients") or data.get("to") or data.get("recipient")),
        "editable": editable,
    }


def _edit_payload(edits) -> dict:
    """Validate the editable fields before sending them back to Sentinel."""
    if not isinstance(edits, dict):
        raise _error("修改内容必须是对象")
    payload: dict = {}
    for key in _EDIT_FIELDS:
        if key not in edits:
            continue
        value = edits[key]
        if key == "recipients":
            payload[key] = _validate_recipients(value)
            continue
        text = value.strip() if isinstance(value, str) else ""
        if not text:
            raise _error("主题和正文不能为空")
        limit = 200 if key == "subject" else MAX_TEXT
        if len(text) > limit:
            raise _error(f"修改内容长度超过 {limit} 个字符")
        payload[key] = text
    if not payload:
        raise _error("至少需要修改主题、正文或收件人中的一项")
    return payload


def get_approval_editable_message(agent, approval_id: str) -> dict:
    """Read the editable draft of one blocked outbound message."""
    clean = _require_approval_id(approval_id)
    with _session(agent, slot="firewall_approval") as gateway:
        raw = gateway.call_json(
            "egress.approval.editable_message",
            path_params={"approval_id": clean},
            timeout=15,
        )
    return _normalize_editable(raw, clean)


def edit_and_approve_message(agent, approval_id: str, edits: dict, approve: bool = True) -> dict:
    """Save edited message content and optionally approve it in one session."""
    clean = _require_approval_id(approval_id)
    payload = _edit_payload(edits)
    decision: dict = {}
    decision_error = ""
    with _session(agent, slot="firewall_approval") as gateway:
        edited = gateway.call_json(
            "egress.approval.edit_message",
            path_params={"approval_id": clean},
            body=payload,
            timeout=20,
        )
        if approve:
            try:
                decision = gateway.call_json(
                    "egress.approval.decide",
                    path_params={"approval_id": clean},
                    body={"decision": "approve"},
                    timeout=20,
                )
            except Exception as exc:  # noqa: BLE001 - the edit already landed; report both states
                decision_error = str(exc)[:300] or exc.__class__.__name__
    return {
        "approval_id": clean,
        "edited": _as_dict(edited),
        "saved": True,
        "approved": bool(approve) and not decision_error,
        "decision": _as_dict(decision),
        "decision_error": decision_error,
    }


def _inventory_entry(entry: dict) -> dict:
    """Normalize one inventory entry without exposing secrets."""
    label = _text(
        entry.get("name") or entry.get("title") or entry.get("label") or entry.get("item") or entry.get("id")
    )
    return {
        "id": _text(entry.get("id") or entry.get("item_id")) or label,
        "label": label,
        "description": _text(entry.get("description") or entry.get("summary")),
        "scope": _text(entry.get("scope") or entry.get("target") or entry.get("domain")),
        "status": _text(entry.get("status") or entry.get("state")),
        "kind": _text(entry.get("kind") or entry.get("type")),
        "granted_at": _text(entry.get("granted_at") or entry.get("created_at") or entry.get("updated_at")),
    }


def _inventory_section(item: dict) -> dict:
    """Normalize one permission category with its entries."""
    entries = item.get("entries")
    rows = [_inventory_entry(entry) for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
    count = _safe_int(item.get("item_count"))
    permissions = _safe_int(item.get("permission_count"))
    return {
        "category": _text(item.get("category") or item.get("name") or item.get("title")),
        "item_count": len(rows) if count is None else count,
        "permission_count": 0 if permissions is None else permissions,
        "entries": [row for row in rows if row["label"]],
    }


def get_permissions_inventory(agent) -> dict:
    """Read the full permission inventory grouped by category."""
    with _session(agent, slot="permissions_inventory") as gateway:
        raw = gateway.call_json("permissions.inventory", timeout=20)
    data = _as_dict(raw)
    sections = data.get("sections")
    if not isinstance(sections, list):
        sections = _as_list(data.get("inventory") or data.get("categories") or data.get("items"))
    rows = [row for row in (_inventory_section(item) for item in sections if isinstance(item, dict)) if row["category"]]
    return {
        "sections": rows,
        "section_count": len(rows),
        "total_items": sum(row["item_count"] for row in rows),
        "total_permissions": sum(row["permission_count"] for row in rows),
    }


def _read_section(gateway, route: str, errors: dict, label: str) -> dict:
    """Read one optional Sentinel route and record failures without aborting."""
    try:
        return _as_dict(gateway.call_json(route, timeout=20))
    except Exception as exc:  # noqa: BLE001 - one blocked route must not hide the rest
        errors[label] = str(exc).strip()[:300] or "读取失败"
        return {}


def get_network_and_protocol_rules(agent) -> dict:
    """Read allowlist rules, protocol switches and global modes."""
    errors: dict[str, str] = {}
    with _session(agent, slot="firewall_rules") as gateway:
        permissions = _read_section(gateway, "egress.permissions", errors, "permissions")
        settings = _read_section(gateway, "permissions.settings", errors, "settings")
    perm_payload = _permissions_payload(permissions)
    settings_payload = _settings_payload(settings)
    return {
        "network_rules": _network_rules(permissions),
        "protocols": _protocol_rows(settings_payload),
        "tproxy_mode": _mode_of(settings_payload, perm_payload, "tproxy_mode"),
        "mitm_mode": _mode_of(settings_payload, perm_payload, "mitm_mode"),
        "sni_rejection_mode": _mode_of(settings_payload, perm_payload, "sni_rejection_mode"),
        "errors": errors,
    }


def _rule_rows(rules) -> list[dict]:
    """Validate and de-duplicate a submitted allowlist."""
    if not isinstance(rules, list) or not rules:
        raise _error("网络规则不能为空")
    if len(rules) > MAX_RULES:
        raise _error(f"网络规则最多 {MAX_RULES} 条")
    rows: list[dict] = []
    seen: set[tuple[str, int | None]] = set()
    for item in rules:
        row = _rule_row(item)
        key = (row["host"], row.get("port"))
        if key in seen:
            continue
        seen.add(key)
        rows.append(row)
    return rows


def update_network_rules(agent, rules: list[dict]) -> dict:
    """Replace the Sentinel allowlist with the validated rule set."""
    rows = _rule_rows(rules)
    with _session(agent, slot="firewall_rules") as gateway:
        raw = gateway.call_json(
            "egress.permissions.network_rules",
            body={"network_rules": rows},
            timeout=20,
        )
    applied = _network_rules(raw) or rows
    return {"rules": applied, "count": len(applied)}


def _hub_rule(public_base_url: str) -> dict:
    """Build the allowlist entry for the Hub callback address."""
    raw = _text(public_base_url)
    if not raw:
        raise _error("Hub 公网地址未配置，无法一键放行")
    if _CONTROL.search(raw):
        raise _error("Hub 公网地址包含非法字符")
    parsed = urlsplit(raw)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise _error("Hub 公网地址不是合法的 http(s) 链接")
    try:
        port = parsed.port
    except ValueError as exc:
        raise _error("Hub 公网地址端口非法") from exc
    rule = {"host": _clean_host(parsed.hostname), "note": "Muse Hub 回连"}
    if port:
        rule["port"] = port
    return rule


def allow_hub_host_rule(agent, public_base_url: str) -> dict:
    """Add the Hub host to the allowlist without dropping existing rules."""
    rule = _hub_rule(public_base_url)
    with _session(agent, slot="firewall_rules") as gateway:
        current = _network_rules(gateway.call_json("egress.permissions", timeout=15))
        key = (rule["host"], rule.get("port"))
        exists = any((row["host"], row.get("port")) == key for row in current)
        merged = [row for row in current if (row["host"], row.get("port")) != key] + [rule]
        raw = gateway.call_json(
            "egress.permissions.network_rules",
            body={"network_rules": [_wire_rule(row) for row in merged]},
            timeout=20,
        )
    applied = _network_rules(raw) or merged
    return {"rule": rule, "added": not exists, "rules": applied, "count": len(applied)}


def _find_protocol(settings: dict, key: str) -> dict:
    """Find one protocol switch row or raise a validation error."""
    for row in _protocol_rows(settings):
        if row["key"] == key:
            return row
    raise _error(f"未知的直连协议：{key}")


def update_protocol_mode(agent, protocol_key: str, mode: str) -> dict:
    """Switch one protocol mode after checking the gateway whitelist."""
    key = _text(protocol_key).lower()
    if not _PROTOCOL_KEY.fullmatch(key):
        raise _error("协议标识非法")
    target = _text(mode).lower()
    with _session(agent, slot="firewall_rules") as gateway:
        settings = _settings_payload(gateway.call_json("permissions.settings", timeout=15))
        protocol = _find_protocol(settings, key)
        options = protocol["mode_options"]
        if not options:
            raise _error(f"网关未返回 {protocol['title']} 的可选模式，无法安全切换")
        if target not in options:
            raise _error(f"{protocol['title']} 仅支持：{' / '.join(options)}")
        gateway.call_json(
            "permissions.settings.update",
            body={"protocols": {key: target}},
            timeout=20,
        )
    return {"key": key, "title": protocol["title"], "mode": target, "mode_options": options}


def _clean_connector(value) -> str:
    """Validate a connector identifier used as a path parameter."""
    clean = _text(value)
    if not _CONNECTOR_KEY.fullmatch(clean):
        raise _error("连接器标识非法")
    return clean


def _policy_value(field: str, value):
    """Validate one connector policy value."""
    if isinstance(value, bool) or isinstance(value, (int, float)):
        return value
    if not isinstance(value, str):
        raise _error(f"连接器策略字段 {field} 类型不支持")
    text = value.strip()
    if not text or len(text) > 200 or _CONTROL.search(text):
        raise _error(f"连接器策略字段 {field} 内容非法")
    if field in ("mode", "default") and text not in _POLICY_CODES:
        raise _error(f"连接器策略 {field} 仅支持：{' / '.join(_POLICY_CODES)}")
    return text


def _policy_body(policy) -> dict:
    """Validate a connector policy patch."""
    if not isinstance(policy, dict) or not policy:
        raise _error("连接器策略不能为空")
    if len(policy) > 20:
        raise _error("连接器策略字段过多")
    body: dict = {}
    for key, value in policy.items():
        field = _text(key)
        if not _CONNECTOR_FIELD.fullmatch(field):
            raise _error("连接器策略字段名非法")
        body[field] = _policy_value(field, value)
    return body


def update_connector_policy(agent, connector: str, policy: dict) -> dict:
    """Patch one connector permission policy."""
    clean = _clean_connector(connector)
    body = _policy_body(policy)
    with _session(agent, slot="permissions_connector") as gateway:
        raw = gateway.call_json(
            "egress.permissions.connector",
            path_params={"connector": clean},
            body=body,
            timeout=20,
        )
    return {"connector": clean, "policy": body, "result": _as_dict(raw)}


def reset_connector_policy(agent, connector: str) -> dict:
    """Reset one connector policy back to the Sentinel default."""
    clean = _clean_connector(connector)
    with _session(agent, slot="permissions_connector") as gateway:
        raw = gateway.call_json(
            "egress.permissions.connector.reset",
            path_params={"connector": clean},
            timeout=20,
        )
    return {"connector": clean, "reset": True, "result": _as_dict(raw)}


__all__ = [
    "FirewallValidationError",
    "MAX_RULES",
    "allow_hub_host_rule",
    "edit_and_approve_message",
    "get_approval_editable_message",
    "get_network_and_protocol_rules",
    "get_permissions_inventory",
    "reset_connector_policy",
    "update_connector_policy",
    "update_network_rules",
    "update_protocol_mode",
]
