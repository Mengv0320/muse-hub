"""Extract parameter-contract hints from probe error payloads."""

from __future__ import annotations

import json
import re
import sys


def main() -> int:
    rows = json.load(open("tools/route_matrix.json", encoding="utf-8"))
    print("== 缺失字段线索（missing field）==")
    for row in rows:
        err = row.get("e", "")
        found = re.findall(r"missing field `(\w+)`", err)
        if found:
            print(f"{row['m']}: {', '.join(dict.fromkeys(found))}")
    print("\n== 其它参数错误全文 ==")
    for row in rows:
        err = row.get("e", "")
        if row["s"] == "ok" or "missing field" in err:
            continue
        if any(tag in err for tag in ("invalid_params", "credential", "invalid JSON", "415", "Failed to deserialize")):
            print(f"{row['m']}: {err[:200]}")
    print("\n== 非参数类错误 ==")
    for row in rows:
        err = row.get("e", "")
        if row["s"] == "ok" or "invalid_params" in err or "missing field" in err:
            continue
        if err.startswith("missing path parameter"):
            continue
        print(f"{row['m']}: {err[:160]}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
