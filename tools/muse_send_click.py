"""Click the real send button on muse.ai and capture the resulting exchange."""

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
TEXT = "在吗"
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
    frames: list[dict] = []
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST), channel="chrome", headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        ctx.add_cookies(build_cookies())
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.on("websocket", lambda ws: (
            frames.append({"kind": "open", "url": ws.url}),
            ws.on("framesent", lambda p: frames.append({"kind": "sent", "len": len(p)})),
        ))
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(12000)

        ta = page.locator("textarea").first
        ta.click()
        page.keyboard.type(TEXT, delay=30)
        page.wait_for_timeout(500)
        cands = page.evaluate("""() => [...document.querySelectorAll('button')]
            .map((b, i) => { const r = b.getBoundingClientRect();
                return {i, top: Math.round(r.top), left: Math.round(r.left), w: Math.round(r.width),
                        h: Math.round(r.height), label: b.getAttribute('aria-label') || '',
                        svg: b.querySelectorAll('svg').length, disabled: b.disabled,
                        cls: (b.className||'').toString().slice(0, 80)} })
            .filter(b => b.top > 760 && b.h > 24)""")
        (OUT / "send_button_candidates.json").write_text(json.dumps(cands, ensure_ascii=False, indent=2), encoding="utf-8")
        clicked = None
        if cands:
            target = sorted(cands, key=lambda c: c["left"])[-1]
            page.locator("button").nth(target["i"]).click()
            clicked = target
        page.wait_for_timeout(35000)
        page.screenshot(path=str(OUT / "sent_result.png"), full_page=False)
        text = page.inner_text("body")[-3000:] if page.locator("body").count() else ""
        (OUT / "sent_result.txt").write_text(text, encoding="utf-8")
        (OUT / "sent_frames.json").write_text(json.dumps(frames, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"clicked": clicked, "frames": len(frames),
                          "still_in_input": page.evaluate("() => document.querySelector('textarea')?.value || ''")},
                         ensure_ascii=False))
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
