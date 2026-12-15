"""List visible nav buttons and capture each bottom tab at 375px."""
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
        page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        page.evaluate("t => localStorage.setItem('muse_access_token', t)", TOKEN)
        page.goto(URL, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(6000)
        navs = page.locator("nav button:visible, [class*='tabbar'] button:visible, button:visible")
        labels = []
        for i in range(navs.count()):
            el = navs.nth(i)
            title = el.get_attribute("title") or ""
            text = (el.inner_text() or "").strip().replace("\n", " ")
            box = el.bounding_box() or {}
            if box.get("y", 0) > 700:
                labels.append((i, title, text, round(box.get("x", 0)), round(box.get("y", 0))))
        print("bottom buttons:")
        for row in labels:
            print(row)
        for idx, (i, title, text, x, y) in enumerate(labels):
            navs.nth(i).click()
            page.wait_for_timeout(2200)
            m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
            path = OUT / f"tab-375-{idx}-{text or title[:6]}.png"
            page.screenshot(path=str(path), full_page=False)
            body = page.inner_text("body").replace("\n", " ")[:120]
            flag = "OVERFLOW" if m["sw"] > m["iw"] else "ok"
            print(f"tab[{idx}] {text or title} scroll={m['sw']}/{m['iw']} {flag} :: {body}")
        browser.close()


if __name__ == "__main__":
    main()
