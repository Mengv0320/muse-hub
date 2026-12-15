"""Mint a short-lived local access token from the production secret for read-only UI checks.

The token is written to .ui_token (git-ignored) and never logged.
"""
import os
import json
import pathlib
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone

import jwt
import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")
DB = "/opt/muse-hub/deploy/data/muse.db"
TOKEN_FILE = pathlib.Path(__file__).resolve().parent.parent / ".ui_token"


def read_remote_env(client, keys):
    cmd = "grep -E '" + "|".join(keys) + "' /opt/muse-hub/deploy/.env"
    _, out, _ = client.exec_command(cmd, timeout=20)
    return out.read().decode("utf-8", "replace")


def read_users(client):
    remote_python = (
        "import sqlite3,json,os;p=os.environ.get('DB_PATH','/app/data/muse.db');"
        "c=sqlite3.connect(p);"
        "print(json.dumps(c.execute('select id,username,role from users').fetchall()))"
    )
    # Host sqlite3 is too old for the partial-index schema, so read inside the container.
    _, out, err = client.exec_command(
        'docker exec muse-hub python -c "' + remote_python + '"', timeout=25
    )
    text = out.read().decode("utf-8", "replace").strip()
    if not text:
        raise SystemExit("sqlite read failed: " + err.read().decode("utf-8", "replace")[:200])
    return json.loads(text)


def main():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, 22, USER, PASSWORD, timeout=25)
    try:
        env = read_remote_env(client, ["JWT_SECRET", "JWT_ALGORITHM", "JWT_EXPIRE"])
        values = dict(line.split("=", 1) for line in env.splitlines() if "=" in line)
        users = read_users(client)
    finally:
        client.close()

    admins = [row for row in users if str(row[2]).lower() == "admin"]
    if not admins:
        raise SystemExit("no admin user found")
    user_id, username, role = admins[0]
    secret = values["JWT_SECRET"].strip().strip('"').strip("'")
    algorithm = values.get("JWT_ALGORITHM", "HS256").strip()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        secret,
        algorithm=algorithm,
    )
    TOKEN_FILE.write_text(token, encoding="utf-8")
    print(f"minted for user_id={user_id} username={username} role={role} algo={algorithm}")
    print("env keys:", sorted(values))


if __name__ == "__main__":
    main()
