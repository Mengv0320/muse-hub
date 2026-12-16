#!/usr/bin/env python3
"""Read-only Muse capability matrix probe (Phase 20e).

Only allow-listed read-only methods (docs/18 §5.4) are sent. No write route,
no message send, no mutation. Output is a sanitized JSON/Markdown matrix:
ok / forbidden(403) / unsupported(404) / needs_params(400) / timeout.

Usage:
  python tools/muse_capability_probe.py --agent-id 3
  python tools/muse_capability_probe.py --all --json-out matrix.json --md-out matrix.md
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

import paramiko

MARKER = "MUSE_CAPABILITY_MATRIX:"


def _ssh_config() -> tuple[str, int, str, str]:
    """Read SSH target from environment; never carry a default password."""
    host = os.getenv("MUSE_SSH_HOST", "").strip()
    user = os.getenv("MUSE_SSH_USER", "root").strip() or "root"
    password = os.getenv("MUSE_SSH_PASSWORD", "")
    try:
        port = int(os.getenv("MUSE_SSH_PORT", "22"))
    except ValueError:
        port = 22
    if not host or not password:
        print("请设置 MUSE_SSH_HOST 与 MUSE_SSH_PASSWORD 环境变量后再运行探测脚本", file=sys.stderr)
        raise SystemExit(2)
    return host, port, user, password

# Every entry is a documented read-only call from docs/18 §5.4 (GET/list/get style).
PROBE_CALLS = [
    {"method": "identity"},
    {"method": "subagents.list"},
    {"method": "browser.debug_access.get"},
    {"method": "computer.context"},
    {"method": "voice.active_voice"},
    {"method": "email.mailbox.get"},
    {"method": "peers.status"},
    {"method": "whatsapp_companion.status"},
    {"method": "feed.list", "query": {"limit": 3}},
    {"method": "feed.status"},
    {"method": "podcasts.feeds.list"},
    {"method": "podcasts.episodes.list"},
    {"method": "podcasts.feed.get"},
    {"method": "voice.catalog", "query": {"limit": 2}},
    {"method": "sessions.list"},
    {"method": "connectors.list"},
]

REMOTE_TEMPLATE = r'''
import base64, json, time
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session

AGENT_IDS = __AGENT_IDS__
CALLS = __CALLS__
TIMEOUT = __TIMEOUT__


def shape(v, depth=0):
    if isinstance(v, dict):
        out = {"type": "dict", "keys": sorted(str(k) for k in v.keys())[:20], "size": len(v)}
        if depth < 1:
            for key in ("active", "recent", "tasks", "rows", "items"):
                if isinstance(v.get(key), list) and v[key]:
                    out["first"] = shape(v[key][0], depth + 1)
                    break
        return out
    if isinstance(v, list):
        return {"type": "list", "len": len(v), "item": shape(v[0], depth + 1) if v else None}
    if isinstance(v, (int, float, bool)) or v is None:
        return {"type": type(v).__name__}
    return {"type": "str", "len": len(str(v))}


def classify(exc):
    status = getattr(exc, "status", None)
    cursor = exc
    for _ in range(4):
        if status is not None:
            break
        cursor = getattr(cursor, "__cause__", None)
        if cursor is None:
            break
        status = getattr(cursor, "status", None)
    text = str(exc).lower()
    if "timeout" in text or "timed out" in text:
        return "timeout", status
    if status == 403 or "403" in text:
        return "forbidden", status
    if status == 404 or "404" in text:
        return "unsupported", status
    if status == 400 or "400" in text:
        return "needs_params", status
    if status == 401:
        return "unauthorized", status
    return (f"http_{status}" if status else "error"), status


db = SessionLocal()
if AGENT_IDS == "ALL":
    agents = db.query(Agent).filter(Agent.transport == "muse_direct").order_by(Agent.id).all()
else:
    agents = [db.get(Agent, item) for item in AGENT_IDS]

accounts = []
for agent in agents:
    if agent is None:
        continue
    account = {"agent_id": agent.id, "handle": getattr(agent, "handle", ""),
               "has_cookie": bool(getattr(agent, "muse_cookie_enc", None)), "calls": []}
    if not account["has_cookie"]:
        account["error"] = "no muse cookie"
        accounts.append(account)
        continue
    try:
        with _session(agent, slot="capability-probe", use_pool=False) as gw:
            for call in CALLS:
                started = time.monotonic()
                record = {"method": call["method"]}
                try:
                    data = gw.call_json(call["method"], query=call.get("query"),
                                        body=call.get("body"), timeout=TIMEOUT)
                    record["status"] = "ok"
                    record["shape"] = shape(data)
                except Exception as exc:  # noqa: BLE001
                    record["status"], record["http"] = classify(exc)
                    record["detail"] = str(exc)[:180]
                record["ms"] = int((time.monotonic() - started) * 1000)
                account["calls"].append(record)
    except Exception as exc:  # noqa: BLE001
        account["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    accounts.append(account)

print("MUSE_CAPABILITY_MATRIX:" + base64.b64encode(
    json.dumps({"accounts": accounts}, ensure_ascii=False).encode()).decode())
'''


def render_markdown(report: dict) -> str:
    lines = [
        "# Muse 只读能力探测矩阵",
        "",
        "> 只读白名单调用；状态：ok / forbidden(403) / unsupported(404) / needs_params(400) / timeout。",
        "",
    ]
    for account in report.get("accounts", []):
        lines.append(f"## Agent {account['agent_id']} · {account.get('handle', '')}")
        lines.append("")
        if account.get("error"):
            lines.append(f"连接错误：`{account['error']}`")
            lines.append("")
            continue
        lines.append("| method | status | ms | shape / detail |")
        lines.append("|---|---|---|---|")
        for row in account.get("calls", []):
            detail = row.get("shape") if row["status"] == "ok" else row.get("detail", "")
            text = json.dumps(detail, ensure_ascii=False).replace("|", "\\|").replace("\n", " ")[:160]
            http = f" ({row['http']})" if row.get("http") else ""
            lines.append(f"| `{row['method']}` | {row['status']}{http} | {row.get('ms', '')} | {text} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def run_remote(agent_ids: int | str, timeout: int) -> dict:
    script = (
        REMOTE_TEMPLATE.replace("__AGENT_IDS__", json.dumps(agent_ids))
        .replace("__CALLS__", json.dumps(PROBE_CALLS, ensure_ascii=False))
        .replace("__TIMEOUT__", str(timeout))
    )
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    host, port, user, password = _ssh_config()
    client.connect(host, port, user, password, timeout=25)
    try:
        stdin, stdout, stderr = client.exec_command(
            "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=900
        )
        stdin.write(script)
        stdin.channel.shutdown_write()
        raw = stdout.read().decode("utf-8", "replace").strip()
        err = stderr.read().decode("utf-8", "replace").strip()
    finally:
        client.close()
    if err:
        print("STDERR:", err[-500:], file=sys.stderr)
    line = next((x for x in reversed(raw.splitlines()) if x.startswith(MARKER)), "")
    if not line:
        raise RuntimeError("no probe payload; tail: " + raw[-500:])
    return json.loads(base64.b64decode(line[len(MARKER):]).decode("utf-8"))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Read-only Muse capability matrix probe")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--agent-id", type=int, action="append", dest="agent_ids")
    group.add_argument("--all", action="store_true")
    parser.add_argument("--timeout", type=int, default=12, help="per-call timeout seconds")
    parser.add_argument("--json-out", type=str, default="")
    parser.add_argument("--md-out", type=str, default="")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_remote("ALL" if args.all else args.agent_ids, args.timeout)
    markdown = render_markdown(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
