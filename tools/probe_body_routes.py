"""Probe routes that need an explicit JSON body (fs / memory / custom_connectors)."""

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

CASES = [
    ("fs.search", {"path": ".", "name": {"contains": "md"}, "limit": 5}),
    ("fs.library", {"preset": "artifacts"}),
    ("fs.library", {"preset": "media"}),
    ("fs.read", {"path": "AGENTS.md", "offset": 0, "len": 200}),
]

db = SessionLocal()
agent = db.get(Agent, 3)
out = []
with _session(agent, slot="probe-body", use_pool=False) as gw:
    for method, body in CASES:
        rec = {"m": method, "b": body}
        try:
            data = gw.call_json(method, body=body, timeout=20)
            if isinstance(data, dict):
                rec["k"] = sorted(data.keys())[:10]
                rec["p"] = json.dumps(data, ensure_ascii=False)[:260]
            elif isinstance(data, list):
                rec["k"] = f"list[{len(data)}]"
                rec["p"] = json.dumps(data[:2], ensure_ascii=False)[:260]
            else:
                rec["k"] = type(data).__name__
                rec["p"] = str(data)[:160]
        except Exception as exc:  # noqa: BLE001
            rec["e"] = str(exc)[:200]
        out.append(rec)
print(base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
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
    for rec in json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8")):
        print(f"### {rec['m']} {json.dumps(rec['b'], ensure_ascii=False)}")
        print("   ", rec.get("k") or "", rec.get("p") or rec.get("e"))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
