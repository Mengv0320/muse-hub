"""Dump one Muse route definition, or a key summary of all routes."""

from __future__ import annotations

import json
import sys

from muse_cli.gateway import ROUTES


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "keys":
        sample = ROUTES[sorted(ROUTES)[0]]
        print("ROUTE FIELDS:", sorted(sample))
        print("TOTAL:", len(ROUTES))
        return 0
    names = sys.argv[1:] or ["email.mailbox.create"]
    for name in names:
        print("###", name)
        print(json.dumps(ROUTES[name], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
