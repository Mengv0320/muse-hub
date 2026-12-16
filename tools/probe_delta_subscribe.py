"""Probe chat.subscribe while a message streams, to capture delta events."""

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
import base64, json, threading, time
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct import chat
from app.services.muse_direct.transport import _session

db = SessionLocal()
agent = db.get(Agent, 3)
node = chat._node_id()
rows = []
t0 = time.time()


def stamp(kind):
    def inner(line):
        rows.append({"t": round(time.time() - t0, 2), "src": kind,
                     "raw": line.decode("utf-8", "replace")[:700]})
    return inner


def listen():
    with _session(agent, slot="probe-sub", use_pool=False) as sub:
        sub.subscribe_raw("chat.subscribe", body={"capabilities": ["chat_cancel", "delta_stream"]},
                          max_records=300, idle_timeout=30, overall_timeout=140,
                          on_record=stamp("sub"))


threading.Thread(target=listen, daemon=True).start()
time.sleep(2.5)
error = None
with _session(agent, slot="probe-send", use_pool=False) as gw:
    body = {"items": [{"type": "text", "text": "从 1 数到 15，每行一个数字，不要解释"}],
            "node_id": node, "capabilities": ["chat_cancel", "delta_stream"]}
    try:
        gw.subscribe_raw("chat.stream", body=body, max_records=5,
                         idle_timeout=15, overall_timeout=40, on_record=stamp("send"))
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"[:200]
time.sleep(45)
out = {"count": len(rows), "error": error, "rows": rows[:120], "elapsed": round(time.time() - t0, 1)}
print(base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=300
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
        print(f"  {row['t']:>6}s [{row['src']}] {row['raw']}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
