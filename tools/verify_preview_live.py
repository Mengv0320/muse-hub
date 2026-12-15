"""Preview the live prompt for every direct agent, base64-safe over SSH."""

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
from app.services.muse_direct_runtime import prompting

db = SessionLocal()
rows = []
from app.models.channels import Channel
for channel in db.query(Channel).all():
    if channel.channel_type != "group":
        continue
    out = prompting.preview_prompt(db, 3, channel.id)
    rows.append({"agent": 3, "channel": channel.id,
                 "prompt": (out or {}).get("prompt") or ""})
print(base64.b64encode(json.dumps(rows, ensure_ascii=False).encode("utf-8")).decode())
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        "docker exec -i -w /app muse-hub /opt/venv/bin/python -", timeout=120
    )
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[:1000])
    if not raw:
        return 1
    for row in json.loads(base64.b64decode(raw).decode("utf-8")):
        prompt = row["prompt"]
        print(f"AGENT {row['agent']} ch={row['channel']} len={len(prompt)}")
        print("  " + prompt[:220].replace("\n", " / "))
        print("  ...TAIL: " + prompt[-90:].replace("\n", " / "))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
