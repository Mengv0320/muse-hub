"""Second-hop probe: resolve real object ids, then call id-scoped read routes."""

from __future__ import annotations

import os

import base64
import json
import sys

import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
PORT = int(os.environ.get("MUSE_SSH_PORT", "22"))
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")

PROBE = r'''
import base64, json
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session


def pick(items, *keys):
    for item in items or []:
        if isinstance(item, dict):
            for key in keys:
                if item.get(key):
                    return item[key]
    return None


db = SessionLocal()
agent = db.get(Agent, 3)
report = {"ids": {}, "calls": []}
with _session(agent, slot="probe-hop2", use_pool=False) as gw:
    sid = pick((gw.call_json("sessions.list") or {}).get("sessions"), "session_id")
    gid = pick((gw.call_json("goals.list") or {}).get("goals"), "goal_id")
    cid = pick((gw.call_json("connectors.list") or {}).get("connectors"), "id")
    tlist = (gw.call_json("tasks.list") or {}).get("schedules") or []
    jid = pick(tlist, "job_id", "id")
    threads = (gw.call_json("email.threads.list", body={}) or {}).get("data") or []
    tid = pick(threads, "thread_id", "id")
    report["ids"] = {"session_id": sid, "goal_id": gid, "connector_id": cid,
                     "job_id": jid, "thread_id": tid,
                     "thread_keys": sorted(threads[0].keys())[:12] if threads and isinstance(threads[0], dict) else None}

    targets = [
        ("sessions.get", {"id": sid}),
        ("goals.get", {"id": gid}),
        ("activity.goal_actions", {"goal_id": gid}),
        ("connectors.get", {"id": cid}),
        ("connectors.accounts", {"id": cid}),
        ("connectors.permissions", {"id": cid}),
        ("connectors.webhooks", {"id": cid}),
        ("connectors.connect_info", {"id": cid}),
        ("email.threads.get", {"thread_id": tid}),
    ]
    for method, params in targets:
        if any(not value for value in params.values()):
            report["calls"].append({"m": method, "s": "skip", "e": "no id"})
            continue
        try:
            data = gw.call_json(method, path_params=params, timeout=15)
            keys = sorted(data.keys())[:10] if isinstance(data, dict) else type(data).__name__
            report["calls"].append({"m": method, "s": "ok", "k": keys})
        except Exception as exc:  # noqa: BLE001
            report["calls"].append({"m": method, "s": "err", "e": str(exc)[:160]})

print(base64.b64encode(json.dumps(report, ensure_ascii=False).encode()).decode())
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=600
    )
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[-400:], file=sys.stderr)
    report = json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8"))
    print("IDS:", json.dumps(report["ids"], ensure_ascii=False))
    for call in report["calls"]:
        print(f"{call['s']:<5} {call['m']:<28} {call.get('k') or call.get('e')}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
