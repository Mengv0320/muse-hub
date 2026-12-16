"""Capture the approval center and corps tabs at 375px."""
import os
import pathlib

from playwright.sync_api import sync_playwright

URL = os.environ.get("MUSE_HUB_URL", "http://127.0.0.1:8910/")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "shots"
TOKEN = (ROOT / ".ui_token").read_text(encoding="utf-8").strip()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(device_scale_factor=2, viewport={"width": 375, "height": 812})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        page.evaluate("t => localStorage.setItem('muse_access_token', t)", TOKEN)
        page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(6000)
        for label, file in (("军团", "corps"), ("审批", "approval")):
            btn = page.locator(f"button:visible", has_text=label).last
            btn.click(force=True, timeout=6000)
            page.wait_for_timeout(2500)
            m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            page.screenshot(path=str(OUT / f"tab-375-{file}.png"), full_page=False)
            text = page.inner_text("body").replace("\n", " ")[:150]
            print(f"{label}: scroll={m['sw']}/{m['iw']} :: {text}")
        print("page errors:", errors[:5])
        browser.close()


if __name__ == "__main__":
    main()
