"""Send one message on muse.ai as the real web client and capture the network call."""

import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SRC = Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data"
DST = Path.home() / "muse_probe_profile"
HERE = Path(__file__).parent
COOKIES = HERE / "muse_cookies.json"
OUT = HERE / "muse_probe_out"
TEXT = os.environ.get("MUSE_TEST_TEXT", "你好，做个自我介绍")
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
    return [{"name": n, "value": v, "domain": "muse.ai", "path": "/", "secure": True,
             "httpOnly": False, "sameSite": "Lax"}
            for n, v in data["cookies"].items() if n not in FOREIGN]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    prepare_profile()
    events: list[dict] = []
    lock = threading.Lock()

    def record(item: dict) -> None:
        with lock:
            events.append(item)

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST), channel="chrome", headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        ctx.add_cookies(build_cookies())
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_request(req):
            if req.resource_type in ("image", "font", "stylesheet"):
                return
            body = None
            try:
                body = req.post_data
            except Exception:
                body = None
            record({"kind": "req", "method": req.method, "url": req.url,
                    "ctype": req.headers.get("content-type", ""), "body": (body or "")[:6000]})

        def on_response(resp):
            if "text/event-stream" in resp.headers.get("content-type", "") or "ndjson" in resp.headers.get("content-type", ""):
                record({"kind": "sse-meta", "status": resp.status, "url": resp.url,
                        "ctype": resp.headers.get("content-type", "")})

        page.on("request", on_request)
        page.on("response", on_response)
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(9000)

        dom = page.evaluate("""() => {
            const pick = (el) => ({
                tag: el.tagName.toLowerCase(),
                cls: (el.className || '').toString().slice(0, 120),
                ph: el.getAttribute('placeholder') || '',
                role: el.getAttribute('role') || '',
                label: el.getAttribute('aria-label') || '',
                ce: el.getAttribute('contenteditable') || '',
            });
            return {
                editables: [...document.querySelectorAll('textarea,[contenteditable="true"],[role="textbox"]')].map(pick),
                buttons: [...document.querySelectorAll('button')].slice(0, 40).map(pick),
            };
        }""")
        (OUT / "dom.json").write_text(json.dumps(dom, ensure_ascii=False, indent=2), encoding="utf-8")

        target = page.locator('[contenteditable="true"], textarea, [role="textbox"]').first
        filled = False
        if target.count():
            target.click()
            page.keyboard.type(TEXT, delay=18)
            page.wait_for_timeout(700)
            page.keyboard.press("Enter")
            filled = True
        page.wait_for_timeout(25000)
        page.screenshot(path=str(OUT / "after_send.png"), full_page=False)
        body_text = page.inner_text("body")[:2500] if page.locator("body").count() else ""
        (OUT / "send_events.json").write_text(json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT / "after_send.txt").write_text(body_text, encoding="utf-8")
        summary = {"filled": filled, "events": len(events),
                   "api_like": [e["url"] for e in events if "/api/" in e["url"]][:20],
                   "stream_like": [e["url"] for e in events if "stream" in e["url"].lower()][:20]}
        print(json.dumps(summary, ensure_ascii=False, indent=1))
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
