"""Probe whether chat.stream carries per-token deltas when delta_stream is requested."""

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
import base64, json, time
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct import chat
from app.services.muse_direct.transport import _session

db = SessionLocal()
agent = db.get(Agent, 3)
node = chat._node_id()
rows = []
t0 = time.time()


def on_rec(line):
    rows.append({"t": round(time.time() - t0, 2),
                 "raw": line.decode("utf-8", "replace")[:600]})


body = {"items": [{"type": "text", "text": "从 1 数到 15，每行一个数字，不要解释"}],
        "node_id": node, "capabilities": ["chat_cancel", "delta_stream"]}
error = None
with _session(agent, slot="probe", use_pool=False) as gw:
    try:
        recs = gw.subscribe_raw("chat.stream", body=body, max_records=400,
                                idle_timeout=25, overall_timeout=150, on_record=on_rec)
    except Exception as exc:  # noqa: BLE001
        recs, error = [], f"{type(exc).__name__}: {exc}"[:300]

out = {"count": len(recs), "error": error, "rows": rows[:40],
       "elapsed": round(time.time() - t0, 1)}
print(base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=240
    )
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[-800:])
    if not raw:
        return 1
    data = json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8"))
    print("COUNT:", data["count"], "ELAPSED:", data["elapsed"], "ERROR:", data["error"])
    for row in data["rows"]:
        print(f"  {row['t']:>6}s {row['raw']}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
