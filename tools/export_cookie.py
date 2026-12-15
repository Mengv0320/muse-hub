"""Export one agent's decrypted muse cookie from the server into a local JSON file."""

import os
import json
import sys
from pathlib import Path

import paramiko

HOST = os.environ.get("MUSE_SSH_HOST", "127.0.0.1")
USER = os.environ.get("MUSE_SSH_USER", "root")
PASSWORD = os.environ.get("MUSE_SSH_PASSWORD", "")
AGENT_ID = int(sys.argv[1]) if len(sys.argv) > 1 else 1
OUT = Path(__file__).with_name("muse_cookies.json")

CODE = f"""
import sqlite3, json, sys
sys.path.insert(0, "/app")
from app.core.security import decrypt_secret
con = sqlite3.connect("/app/data/muse.db")
row = con.execute("SELECT muse_cookie_enc FROM agents WHERE id = ?", ({AGENT_ID},)).fetchone()
if not row or not row[0]:
    print("RESULT:" + json.dumps({{"error": "no cookie"}}))
else:
    raw = decrypt_secret(row[0])
    print("RESULT:" + json.dumps({{"raw": raw}}))
"""


def parse_pairs(raw: str) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for chunk in raw.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip()
        if key:
            pairs[key] = value.strip()
    return pairs


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, 22, USER, PASSWORD, timeout=20)
    stdin, stdout, stderr = client.exec_command("docker exec -i muse-hub /opt/venv/bin/python -", timeout=90)
    stdin.write(CODE)
    stdin.channel.shutdown_write()
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    client.close()
    payload = {}
    for line in out.splitlines():
        if line.startswith("RESULT:"):
            payload = json.loads(line[7:])
    if "raw" not in payload:
        print("FAILED", payload, err[:400])
        return 1
    pairs = parse_pairs(payload["raw"])
    OUT.write_text(json.dumps({"agent_id": AGENT_ID, "cookies": pairs}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print("agent", AGENT_ID, "cookies", len(pairs))
    print("names:", ", ".join(sorted(pairs)))
    print("written:", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
