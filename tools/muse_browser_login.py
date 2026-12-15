"""Open muse.ai with injected account cookies and report login state."""

import json
import os
import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SRC = Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data"
DST = Path.home() / "muse_probe_profile"
HERE = Path(__file__).parent
COOKIES = HERE / "muse_cookies.json"
OUT = HERE / "muse_probe_out"
SHOT = OUT / "logged_in.png"

# Cookies that only make sense on Meta domains.
FOREIGN = {"datr", "_fbp", "wd", "ps_l", "ps_n", "dpr"}


def prepare_profile() -> None:
    if DST.exists():
        shutil.rmtree(DST, ignore_errors=True)
    (DST / "Default").mkdir(parents=True)
    local_state = SRC / "Local State"
    if local_state.exists():
        shutil.copy2(local_state, DST / "Local State")


def build_cookies() -> list[dict]:
    data = json.loads(COOKIES.read_text(encoding="utf-8"))
    rows = []
    for name, value in data["cookies"].items():
        if name in FOREIGN:
            continue
        rows.append({
            "name": name,
            "value": value,
            "domain": "muse.ai",
            "path": "/",
            "secure": True,
            "httpOnly": False,
            "sameSite": "Lax",
        })
    return rows


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    prepare_profile()
    cookies = build_cookies()
    traffic: list[dict] = []
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST), channel="chrome", headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        ctx.add_cookies(cookies)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_request(req):
            if "/api/" in req.url:
                traffic.append({"phase": "request", "method": req.method, "url": req.url,
                                "body": (req.post_data or "")[:4000]})

        def on_response(resp):
            if "/api/" in resp.url:
                traffic.append({"phase": "response", "status": resp.status, "url": resp.url,
                                "ctype": resp.headers.get("content-type", "")})

        page.on("request", on_request)
        page.on("response", on_response)
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(7000)
        page.screenshot(path=str(SHOT), full_page=False)
        body = page.inner_text("body")[:1500] if page.locator("body").count() else ""
        state = {"url": page.url, "title": page.title(), "body_excerpt": body,
                 "cookies_injected": [c["name"] for c in cookies],
                 "has_login_button": "登录或创建账户" in body or "继续" in body}
        (OUT / "login_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT / "traffic_login.json").write_text(json.dumps(traffic, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"url": state["url"], "has_login_button": state["has_login_button"],
                          "captured": len(traffic), "shot": str(SHOT)}, ensure_ascii=False))
        page.wait_for_timeout(3000)
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
