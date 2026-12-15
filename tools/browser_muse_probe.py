"""Probe muse.ai in a real Chrome profile copy, capturing chat.stream traffic."""

import json
import os
import shutil
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SRC = Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data"
DST = Path.home() / "muse_probe_profile"
OUT = Path(__file__).with_name("muse_probe_out")
SHOT = OUT / "landing.png"


def prepare_profile() -> None:
    if DST.exists():
        shutil.rmtree(DST, ignore_errors=True)
    (DST / "Default").mkdir(parents=True)
    for name in ("Local State",):
        src = SRC / name
        if src.exists():
            shutil.copy2(src, DST / name)
    for name in ("Cookies", "Preferences", "Login Data", "Web Data"):
        src = SRC / "Default" / name
        if src.exists():
            shutil.copy2(src, DST / "Default" / name)
    for name in ("Local Storage", "Session Storage", "IndexedDB"):
        src = SRC / "Default" / name
        if src.exists():
            shutil.copytree(src, DST / "Default" / name, ignore=shutil.ignore_patterns("*.lock", "LOCK"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    prepare_profile()
    captured: list[dict] = []
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST),
            channel="chrome",
            headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_request(req):
            if "/api/" not in req.url:
                return
            body = None
            try:
                body = req.post_data
            except Exception:
                body = None
            captured.append({"phase": "request", "method": req.method, "url": req.url,
                             "body": (body or "")[:4000]})

        def on_response(resp):
            if "/api/" not in resp.url:
                return
            captured.append({"phase": "response", "status": resp.status, "url": resp.url,
                             "ctype": resp.headers.get("content-type", "")})

        page.on("request", on_request)
        page.on("response", on_response)
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(6000)
        page.screenshot(path=str(SHOT), full_page=False)
        state = {
            "url": page.url,
            "title": page.title(),
            "text_excerpt": page.inner_text("body")[:1200] if page.locator("body").count() else "",
        }
        (OUT / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT / "traffic_landing.json").write_text(
            json.dumps(captured, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"url": state["url"], "title": state["title"],
                          "captured": len(captured), "screenshot": str(SHOT)}, ensure_ascii=False))
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
