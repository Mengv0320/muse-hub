"""Dump list endpoint shapes to learn id fields for second-hop probing."""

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

TARGETS = [
    "spaces.list", "artifacts.list", "sessions.list", "tasks.list", "goals.list",
    "connectors.list", "feed.list", "node.list", "subagents.list", "peers.status",
    "wallet.get", "vm.health", "subscription.get", "credentials.list", "email.threads.list",
]

PROBE = r'''
import base64, json, sys
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session

targets = json.loads(sys.argv[1])
db = SessionLocal()
agent = db.get(Agent, 3)
out = {}
with _session(agent, slot="probe-shape", use_pool=False) as gw:
    for method in targets:
        try:
            data = gw.call_json(method, timeout=15)
        except Exception as exc:  # noqa: BLE001
            out[method] = {"err": str(exc)[:160]}
            continue
        entry = {"type": type(data).__name__}
        if isinstance(data, dict):
            entry["keys"] = sorted(data.keys())[:12]
            for key in ("spaces", "artifacts", "sessions", "jobs", "goals", "connectors",
                        "units", "nodes", "agents", "threads", "credentials", "events"):
                value = data.get(key)
                if isinstance(value, list) and value:
                    entry["item_keys"] = sorted(value[0].keys())[:20] if isinstance(value[0], dict) else type(value[0]).__name__
        elif isinstance(data, list) and data and isinstance(data[0], dict):
            entry["item_keys"] = sorted(data[0].keys())[:20]
        out[method] = entry
print(base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    payload = json.dumps(TARGETS).replace("'", "'\\''")
    cmd = f"docker exec -i -w /app muse-hub /opt/venv/bin/python - '{payload}'"
    stdin, stdout, stderr = client.exec_command(cmd, timeout=600)
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[-400:], file=sys.stderr)
    data = json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8"))
    for method, entry in data.items():
        print(f"### {method}")
        print(json.dumps(entry, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
