"""Summarize tools/route_matrix.json into a capability overview."""

from __future__ import annotations

import collections
import json
import re
import sys


def short(method: str) -> str:
    return method.split(".", 1)[1] if "." in method else "(root)"


def main() -> int:
    rows = json.load(open("tools/route_matrix.json", encoding="utf-8"))
    ok = [r for r in rows if r["s"] == "ok"]
    print(f"TOTAL {len(rows)}  OK {len(ok)}  ERR {len(rows) - len(ok)}")

    dom: dict[str, list[str]] = collections.defaultdict(list)
    for row in ok:
        dom[row["m"].split(".", 1)[0]].append(short(row["m"]))
    print("\n== 可用域 ==")
    for name in sorted(dom):
        print(f"{name}({len(dom[name])}): {', '.join(dom[name])}")

    codes: collections.Counter[str] = collections.Counter()
    for row in rows:
        if row["s"] == "ok":
            continue
        found = re.search(r'"code":"([^"]+)"', row.get("e", ""))
        codes[found.group(1) if found else row.get("e", "")[:34]] += 1
    print("\n== 错误分布 ==")
    for code, num in codes.most_common():
        print(f"{num:>4}  {code}")

    print("\n== 403 门控 ==")
    for row in rows:
        if "403" in row.get("e", ""):
            print(" ", row["m"])
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
