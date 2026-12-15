"""Check that the container bundle carries the new typing/draft code."""

from __future__ import annotations

import os

import sys

import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
PORT = int(os.environ.get("MUSE_SSH_PORT", "22"))
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")

REMOTE = (
    "docker exec muse-hub python3 -c "
    "\"import glob;p=glob.glob('/app/static/assets/index-*.js')[0];"
    "d=open(p,'rb').read();"
    "print(p.split('/')[-1],len(d),"
    "d.count(bytes.fromhex('e29c8d')),"
    "d.count(b'draft'),"
    "d.count(bytes.fromhex('e5ad97')))\""
)


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    _stdin, stdout, stderr = client.exec_command(REMOTE, timeout=60)
    print("OUT:", stdout.read().decode("utf-8", "replace").strip())
    err = stderr.read().decode("utf-8", "replace").strip()
    if err:
        print("ERR:", err[:300])
    client.close()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
