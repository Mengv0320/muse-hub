"""Confirm the production host serves the freshly built bundle."""

from __future__ import annotations

import os

import re
import sys

import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
PORT = int(os.environ.get("MUSE_SSH_PORT", "22"))
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")


def run(client, command: str) -> str:
    _stdin, stdout, _stderr = client.exec_command(command, timeout=40)
    return stdout.read().decode("utf-8", "replace")


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    html = run(client, "curl -s -m 10 http://127.0.0.1:8910/")
    match = re.search(r"assets/index-[\w-]+\.js", html)
    print("INDEX_LEN", len(html), "BUNDLE", match.group(0) if match else "MISSING")
    if match:
        code = run(client, f"curl -s -o /dev/null -w '%{{http_code}}' http://127.0.0.1:8910/{match.group(0)}")
        print("BUNDLE_HTTP", code.strip())
    client.close()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
