"""List every parameterised Muse route with its placeholder names."""

from __future__ import annotations

import re
import sys
from collections import defaultdict

from muse_cli.gateway import ROUTES


def main() -> int:
    pattern = sys.argv[1] if len(sys.argv) > 1 else None
    groups: dict[str, list[str]] = defaultdict(list)
    for method in sorted(ROUTES):
        route = ROUTES[method]
        placeholders = re.findall(r"\{(\w+)\}", route["path"])
        if not placeholders:
            continue
        if pattern and pattern not in method:
            continue
        groups[method.split(".")[0]].append(
            f"{method} {route['http']} {route['path']} <{','.join(placeholders)}>"
        )
    for domain in sorted(groups):
        if pattern and pattern not in domain:
            continue
        print(f"### {domain}")
        for line in groups[domain]:
            print(" ", line)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
