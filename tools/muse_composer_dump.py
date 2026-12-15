"""Dump the muse.ai composer structure and try the real send button."""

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
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(DST), channel="chrome", headless=False,
            viewport={"width": 1440, "height": 900},
            args=["--no-first-run", "--no-default-browser-check"],
        )
        ctx.add_cookies(build_cookies())
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://muse.ai", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(11000)

        info = page.evaluate("""() => {
            const ta = document.querySelector('textarea');
            if (!ta) return {error: 'no textarea'};
            const wrap = ta.closest('form') || ta.parentElement.parentElement.parentElement;
            const btns = [...wrap.querySelectorAll('button')].map((b, i) => ({
                i, label: b.getAttribute('aria-label') || '',
                title: b.getAttribute('title') || '',
                disabled: b.disabled,
                svgPaths: b.querySelectorAll('svg path').length,
                html: b.outerHTML.slice(0, 260),
            }));
            return {wrapTag: wrap.tagName, wrapCls: (wrap.className||'').toString().slice(0,150),
                    btnCount: btns.length, btns, taValue: ta.value};
        }""")
        (OUT / "composer.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

        ta = page.locator("textarea").first
        ta.click()
        ta.fill("在吗")
        page.wait_for_timeout(800)
        after_type = page.evaluate("""() => {
            const ta = document.querySelector('textarea');
            const wrap = ta.closest('form') || ta.parentElement.parentElement.parentElement;
            return [...wrap.querySelectorAll('button')].map((b, i) => ({i, label: b.getAttribute('aria-label') || '',
                disabled: b.disabled, html: b.outerHTML.slice(0, 200)}));
        }""")
        (OUT / "composer_typed.json").write_text(json.dumps(after_type, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"btnCount": info.get("btnCount"), "afterType": len(after_type)}, ensure_ascii=False))
        page.wait_for_timeout(1000)
        page.screenshot(path=str(OUT / "composer_typed.png"))
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
