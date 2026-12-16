"""Verify the deployed prompt format and chat signatures inside the live container."""

from __future__ import annotations

import os

import sys

import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
PORT = int(os.environ.get("MUSE_SSH_PORT", "22"))
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")

PROBE = r'''
import inspect
from types import SimpleNamespace
from app.services.muse_direct_runtime import prompting
from app.services.muse_direct import chat

agent = SimpleNamespace(handle="as1", display_name="as1", role="member",
                        system_prompt="", id=3, transport="muse_direct",
                        persona_synced_at="2026-12-13T00:09:00")
trigger = SimpleNamespace(id=99, sender_name="梦桑", content="在吗", channel_id=7)
ctx = {"channel_id": 7, "channel_name": "研发群", "channel_type": "group",
       "tier2": [], "tier3": []}
print("GROUP:", repr(prompting._build_prompt(agent, SimpleNamespace(id=None), trigger, ctx)))
print("SIGNATURE:", str(inspect.signature(chat.send_message_rich)))
print("DRAFT_HELPER:", hasattr(chat, "_draft_snapshot"))
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    command = "docker exec -i -w /app muse-hub /opt/venv/bin/python -"
    stdin, stdout, stderr = client.exec_command(command, timeout=90)
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    print(stdout.read().decode("utf-8", "replace").strip())
    err = stderr.read().decode("utf-8", "replace").strip()
    if err:
        print("STDERR:", err[:800])
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
