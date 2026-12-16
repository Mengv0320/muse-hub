"""Capture muse.ai websocket frames while sending one chat message."""

import json
import os
import shutil
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

SRC = Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data"
DST = Path.home() / "muse_probe_profile"
HERE = Path(__file__).parent
COOKIES = HERE / "muse_cookies.json"
OUT = HERE / "muse_probe_out"
TEXT = os.environ.get("MUSE_TEST_TEXT", "在吗")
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


def clip(value) -> str:
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8", "replace")
        except Exception:
            return f"<{len(value)} bytes>"
    return str(value)[:6000]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    prepare_profile()
    frames: list[dict] = []
    lock = threading.Lock()

    def add(item: dict) -> None:
        with lock:
            frames.append(item)

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST), channel="chrome", headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        ctx.add_cookies(build_cookies())
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        def on_ws(ws):
            add({"kind": "ws-open", "url": ws.url})
            ws.on("framesent", lambda p: add({"kind": "sent", "url": ws.url, "data": clip(p)}))
            ws.on("framereceived", lambda p: add({"kind": "recv", "url": ws.url, "data": clip(p)}))
            ws.on("close", lambda _: add({"kind": "ws-close", "url": ws.url}))

        page.on("websocket", on_ws)
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(10000)

        box = page.locator("textarea").first
        if not box.count():
            print(json.dumps({"error": "no textarea"}))
            ctx.close()
            return 1
        box.click()
        box.fill(TEXT)
        page.wait_for_timeout(600)
        page.keyboard.press("Enter")
        page.wait_for_timeout(45000)
        page.screenshot(path=str(OUT / "ws_after_send.png"), full_page=False)
        text = page.inner_text("body")[:3000] if page.locator("body").count() else ""
        (OUT / "ws_frames.json").write_text(json.dumps(frames, ensure_ascii=False, indent=2), encoding="utf-8")
        (OUT / "ws_after_send.txt").write_text(text, encoding="utf-8")
        kinds: dict[str, int] = {}
        for item in frames:
            kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
        ws_urls = sorted({item["url"] for item in frames if item["kind"] == "ws-open"})
        print(json.dumps({"kinds": kinds, "ws_urls": ws_urls, "total": len(frames),
                          "url": page.url}, ensure_ascii=False, indent=1))
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
