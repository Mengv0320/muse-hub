"""Send one real message through the deployed rich path and report progress events."""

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

db = SessionLocal()
agent = db.get(Agent, 3)
seen = []
t0 = time.time()


def mark(text):
    seen.append({"t": round(time.time() - t0, 2), "text": str(text)[:160]})


reply = chat.send_message_rich(agent, "从 1 数到 300，每行一个数字，不要解释", timeout=180,
                               on_progress=mark)
payload = {"events": seen, "text": str(reply)[:200],
           "session": reply.rich.get("session_id") if hasattr(reply, "rich") else None}
print(base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode())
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
        print("STDERR:", err[-1200:])
    if not raw:
        return 1
    data = json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8"))
    print("REPLY:", data["text"])
    print("SESSION:", data["session"])
    print("EVENTS:", len(data["events"]))
    for row in data["events"][:14]:
        if isinstance(row, dict):
            print(f"  {row['t']:>6}s {row['text']}")
        else:
            print("  -", str(row)[:110])
    if len(data["events"]) > 14:
        print("  ...")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
