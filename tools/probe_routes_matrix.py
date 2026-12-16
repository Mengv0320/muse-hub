"""Probe every read-only Muse route and report reachability per endpoint."""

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
import base64, json, sys
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session
from muse_cli.gateway import ROUTES

SAFE = {"get", "list", "status", "snapshot", "query", "search", "read", "preview", "check",
        "poll", "history", "unread_count", "info", "describe", "catalog", "state", "stats",
        "availability", "candidates", "views", "counts"}
start, count = int(sys.argv[1]), int(sys.argv[2])
picked = []
for method in sorted(ROUTES):
    route = ROUTES[method]
    if route.get("http") != "GET" and method.rsplit(".", 1)[-1] not in SAFE:
        continue
    picked.append((method, route))

db = SessionLocal()
agent = db.get(Agent, 3)
out = []
with _session(agent, slot="probe-all", use_pool=False) as gw:
    for method, route in picked[start:start + count]:
        rec = {"m": method, "h": route.get("http"), "p": route.get("path")}
        try:
            data = gw.call_json(method, timeout=10)
            rec["s"] = "ok"
            rec["k"] = sorted(data.keys())[:6] if isinstance(data, dict) else type(data).__name__
        except Exception as exc:  # noqa: BLE001
            rec["s"] = "err"
            rec["e"] = str(exc)[:140]
        out.append(rec)

print(base64.b64encode(json.dumps({"total": len(picked), "rows": out}, ensure_ascii=False).encode()).decode())
'''


def run_batch(start: int, count: int) -> dict:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, PORT, USER, PASSWORD, timeout=25)
    stdin, stdout, stderr = client.exec_command(
        f"docker exec -i -w /app muse-hub /opt/venv/bin/python - {start} {count}", timeout=900
    )
    stdin.write(PROBE)
    stdin.channel.shutdown_write()
    raw = stdout.read().decode("utf-8", "replace").strip()
    err = stderr.read().decode("utf-8", "replace").strip()
    client.close()
    if err:
        print("STDERR:", err[-500:], file=sys.stderr)
    return json.loads(base64.b64decode(raw.splitlines()[-1]).decode("utf-8"))


def summarize(rows: list[dict]) -> None:
    ok = [r for r in rows if r["s"] == "ok"]
    print(f"\nOK {len(ok)}/{len(rows)}")
    print("OK-METHODS:", ", ".join(r["m"] for r in ok))
    counts: dict[str, int] = {}
    for row in rows:
        if row["s"] == "ok":
            continue
        err = row.get("e", "")
        code = err.split("code\":\"")[1].split('"')[0] if 'code":"' in err else err[:40]
        counts[code] = counts.get(code, 0) + 1
    print("\nERR-CODES:")
    for code, num in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {num:>4}  {code}")
    print("\nGATED (403):", ", ".join(r["m"] for r in rows if "403" in r.get("e", "")))


def run_all() -> int:
    rows: list[dict] = []
    start, total = 0, None
    while total is None or start < total:
        data = run_batch(start, 40)
        total = data["total"]
        rows.extend(data["rows"])
        print(f"batch {start}-{start + len(data['rows'])}/{total}")
        if not data["rows"]:
            break
        start += len(data["rows"])
    with open("tools/route_matrix.json", "w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False, indent=1)
    summarize(rows)
    return 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "all":
        return run_all()
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    data = run_batch(start, count)
    print("TOTAL", data["total"], "BATCH", len(data["rows"]))
    for row in data["rows"]:
        keys = row.get("k") or row.get("e") or ""
        print(f"  {row['s']:<3} {row['h']:<4} {row['m']:<42} {row['p']:<40} {keys}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
