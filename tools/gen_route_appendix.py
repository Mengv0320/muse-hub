"""Append the full 457-route table to docs/18-muse-capability-map.md."""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from muse_cli.gateway import ROUTES

VERIFIED = {
    "chat.history", "chat.stream", "chat.subscribe", "chat.unread_count", "chat.themes",
    "email.mailbox.get", "email.mailbox.setup", "email.threads.list", "email.threads.get",
    "email.settings.get", "email.owners.list", "email.owner_candidates.list",
    "spaces.list", "artifacts.list", "tasks.list", "tasks.runs", "goals.list", "goals.get",
    "fs.export", "voice.catalog", "identity", "sessions.list", "sessions.get",
}
EXTRA_OK = {
    "fs.list", "fs.stats", "fs.search", "fs.library", "fs.read",
    "memory.search", "memory.get", "custom_connectors.list",
}


def main() -> int:
    probed = {row["m"]: row for row in json.load(open("tools/route_matrix.json", encoding="utf-8"))}
    groups: dict[str, list[str]] = defaultdict(list)
    for method in sorted(ROUTES):
        route = ROUTES[method]
        row = probed.get(method)
        if method in VERIFIED:
            state = "ⓣ"
        elif method in EXTRA_OK:
            state = "ok(body)"
        elif row is None:
            state = "—"
        elif row["s"] == "ok":
            state = "ok"
        else:
            err = row.get("e", "")
            if "missing path parameter" in err:
                state = "err(需 id)"
            elif "peer_operation_unavailable" in err or "connections_unavailable" in err:
                state = "err(Peer 未开放)"
            elif "403" in err:
                state = "err(403)"
            elif "404" in err:
                state = "err(404)"
            elif "415" in err:
                state = "err(415)"
            else:
                state = "err(参数)"
        groups[method.split(".")[0]].append(
            f"| `{method}` | {route['http']} | `{route['path']}` | {state} |"
        )

    lines = []
    for domain in sorted(groups):
        lines.append(f"\n### {domain}（{len(groups[domain])} 条）\n")
        lines.append("| method | HTTP | path | 状态 |")
        lines.append("|---|---|---|---|")
        lines.extend(groups[domain])
    path = "docs/18-muse-capability-map.md"
    head = open(path, encoding="utf-8").read().split("## 附录 A")[0].rstrip()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(head + "\n\n## 附录 A：全部 457 条路由（按域）\n\n")
        handle.write(
            "> 状态列：`ok` = 真机探测成功；`ok(body)` = 补测带 body 成功；"
            "`err(...)` = 探测报错；`—` = 写操作未探测；`ⓣ` = 业务已验证。\n"
        )
        handle.write("\n".join(lines) + "\n")
    print(f"appended {sum(len(v) for v in groups.values())} routes / {len(groups)} domains")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
