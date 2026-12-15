"""Read-only probe for Phase 20f (session governance, nodes, library, content).

Only GET/list/get style allow-listed calls run on the real account. Destructive
writes (session.delete / node.unpair / ssh.operator.enable / memory.reindex /
memory.consolidate / spaces.share.template.publish) are never touched.

Run: backend\\.venv\\Scripts\\python.exe tools\\probe_20f_readonly.py
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

import paramiko

REPORT_PATH = Path(__file__).with_name("20f_probe_report.json")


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

PROBE = r'''
import base64, json
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session


def digest(v, depth=0):
    if isinstance(v, dict):
        out = {"kind": "dict", "size": len(v), "keys": sorted(v.keys())[:24]}
        if depth < 1 and v:
            first = next(iter(v.values()))
            out["first"] = digest(first, depth + 1)
        return out
    if isinstance(v, list):
        return {"kind": "list", "len": len(v), "item": digest(v[0], depth + 1) if v else None}
    if isinstance(v, (int, float, bool)) or v is None:
        return {"kind": type(v).__name__}
    return {"kind": "str", "len": len(str(v))}


out = {"calls": [], "ids": {}}


def call(gw, label, method, **kwargs):
    rec = {"label": label, "m": method}
    try:
        data = gw.call_json(method, timeout=20, **kwargs)
        rec["s"] = "ok"
        rec["d"] = digest(data)
        out["calls"].append(rec)
        return data
    except Exception as exc:  # noqa: BLE001
        rec["s"] = "err"
        rec["e"] = str(exc)[:240]
        out["calls"].append(rec)
        return None


db = SessionLocal()
agent = db.get(Agent, 3)
with _session(agent, slot="probe-20f", use_pool=False) as gw:
    sessions = call(gw, "sessions.list", "sessions.list")
    sid = None
    if isinstance(sessions, dict):
        rows = sessions.get("sessions") or []
        for row in rows:
            if isinstance(row, dict) and row.get("session_id"):
                sid = row["session_id"]
                break
    out["ids"]["session_id"] = bool(sid)

    if sid:
        call(gw, "sessions.get", "sessions.get", path_params={"id": sid})
        call(gw, "history_window.bad", "chat.history_window",
             query={"session_id": sid, "anchor_seq": 0})
        history = call(gw, "chat.history", "chat.history", body={"limit": 30, "session_id": sid})
        seq = 0
        if isinstance(history, dict):
            for event in history.get("chat_events") or []:
                if isinstance(event, dict):
                    seq = max(seq, int(event.get("seq") or 0))
        out["ids"]["chat_seq"] = seq
        if seq:
            win = call(gw, "history_window.ok", "chat.history_window",
                       query={"session_id": sid, "anchor_seq": seq})
            out["ids"]["history_window_keys"] = (
                sorted(win.keys())[:20] if isinstance(win, dict) else None
            )

    call(gw, "chat.search", "chat.search", query={"query": "a", "limit": 2})
    call(gw, "chat.message_get.noid", "chat.message_get", query={"message_id": "missing"})

    call(gw, "link_preview", "link_preview", body={"url": "https://example.com"})

    nodes = call(gw, "node.list", "node.list", body={})
    node_rows = (nodes or {}).get("nodes") if isinstance(nodes, dict) else None
    if isinstance(node_rows, list) and node_rows and isinstance(node_rows[0], dict):
        out["ids"]["node_fields"] = sorted(node_rows[0].keys())

    for preset in ("media", "artifacts", "recents"):
        call(gw, f"fs.library.{preset}", "fs.library", body={"preset": preset})
    call(gw, "fs.search", "fs.search",
         body={"path": ".", "name": {"contains": "md"}, "limit": 3})
    call(gw, "fs.search.badpath", "fs.search",
         body={"path": "/", "name": {"contains": "md"}, "limit": 3})

    mem = call(gw, "memory.search", "memory.search", body={"query": "memory"})
    hits = (mem or {}).get("hits") if isinstance(mem, dict) else None
    out["ids"]["memory_hits"] = len(hits) if isinstance(hits, list) else None
    if isinstance(hits, list) and hits and isinstance(hits[0], dict):
        uri = hits[0].get("memory_uri")
        out["ids"]["memory_uri"] = bool(uri)
        if uri:
            call(gw, "memory.get", "memory.get", body={"memory_uri": uri})

    conns = call(gw, "connectors.list", "connectors.list")
    rows = (conns or {}).get("connectors") if isinstance(conns, dict) else None
    if isinstance(rows, list):
        out["ids"]["connector_count"] = len(rows)
        for row in rows[:3]:
            if isinstance(row, dict) and row.get("id"):
                cid = row["id"]
                out["ids"].setdefault("multi_flag", bool(row.get("supports_multiple_accounts")))
                call(gw, "connectors.permissions", "connectors.permissions", path_params={"id": cid})
                call(gw, "connectors.webhooks", "connectors.webhooks", path_params={"id": cid})
                call(gw, "connectors.accounts", "connectors.accounts", path_params={"id": cid})
                break
        multi_id = next(
            (r["id"] for r in rows if isinstance(r, dict)
             and r.get("supports_multiple_accounts") and r.get("id")),
            None,
        )
        out["ids"]["multi_account_connector"] = bool(multi_id)
        if multi_id:
            call(gw, "connectors.accounts.multi", "connectors.accounts",
                 path_params={"id": multi_id})

    call(gw, "credentials.catalog", "credentials.catalog",
         query={"credential_type": "browser"})

    call(gw, "feed.status", "feed.status")
    feed = call(gw, "feed.list", "feed.list", query={"limit": 3})
    unit_id = None
    if isinstance(feed, dict):
        for day in feed.get("days") or []:
            for ed in (day.get("editions") or []) if isinstance(day, dict) else []:
                for unit in (ed.get("units") or []) if isinstance(ed, dict) else []:
                    if isinstance(unit, dict) and unit.get("unit_id"):
                        unit_id = unit["unit_id"]
                        break
                if unit_id:
                    break
            if unit_id:
                break
    out["ids"]["feed_unit"] = bool(unit_id)
    if unit_id:
        call(gw, "feed.unit", "feed.unit", path_params={"unit_id": unit_id})
    call(gw, "feed.search", "feed.search", query={"q": "a"})
    call(gw, "feed.prompt.get", "feed.prompt.get")

    call(gw, "podcasts.feeds.list", "podcasts.feeds.list")
    call(gw, "podcasts.episodes.list", "podcasts.episodes.list")
    call(gw, "podcasts.feed.get", "podcasts.feed.get")

    spaces = call(gw, "spaces.list", "spaces.list")
    slug = None
    for key in ("spaces", "items"):
        for row in (spaces or {}).get(key) or [] if isinstance(spaces, dict) else []:
            if isinstance(row, dict) and row.get("slug"):
                slug = row["slug"]
                break
    if slug is None and isinstance(spaces, dict):
        for row in spaces.get("publicSpaces") or spaces.get("ownedSpace") or []:
            if isinstance(row, dict) and row.get("slug"):
                slug = row["slug"]
                break
    out["ids"]["space_slug"] = bool(slug)
    if slug:
        call(gw, "spaces.debug.summary", "spaces.debug.summary", path_params={"slug": slug})
        call(gw, "spaces.debug.invocations", "spaces.debug.invocations",
             path_params={"slug": slug})
        call(gw, "spaces.debug.log", "spaces.debug.log", path_params={"slug": slug})

    voiced = call(gw, "voice.catalog", "voice.catalog",
                  query={"source": "library", "limit": 5})
    vrows = (voiced or {}).get("voices") if isinstance(voiced, dict) else None
    if isinstance(vrows, list) and vrows and isinstance(vrows[0], dict):
        out["ids"]["voice_catalog_item_keys"] = sorted(vrows[0].keys())
    call(gw, "voice.catalog_filters", "voice.catalog_filters")
    call(gw, "voice.available_voices", "voice.available_voices")
    call(gw, "voice.custom_voices.list", "voice.custom_voices.list")
    call(gw, "voice.active_voice", "voice.active_voice")
    call(gw, "voice.announcement", "voice.announcement")

print("PROBE201F:" + base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
'''


def main() -> int:
    host, port, user, password = _ssh_config()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, port, user, password, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=600
    )
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[-500:], file=sys.stderr)
    marker = "PROBE201F:"
    line = next((x for x in reversed(raw.splitlines()) if x.startswith(marker)), "")
    if not line:
        print("no probe payload; tail:", raw[-500:])
        return 1
    report = json.loads(base64.b64decode(line[len(marker):]).decode("utf-8"))
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for rec in report["calls"]:
        detail = rec.get("d") or rec.get("e")
        print(f"{rec['s']:<4} {rec['label']:<26} {json.dumps(detail, ensure_ascii=False)[:220]}")
    print("ids:", json.dumps(report["ids"], ensure_ascii=False)[:600])
    print("saved:", REPORT_PATH)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
