"""Capture the authenticated app at 375px and desktop for layout verification."""
import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("MUSE_HUB_URL", "http://127.0.0.1:8910/")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "shots"
OUT.mkdir(exist_ok=True)
TOKEN = (ROOT / ".ui_token").read_text(encoding="utf-8").strip()


def metrics(page):
    return page.evaluate(
        "() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth,"
        " bw: document.body.scrollWidth})"
    )


def shot(page, name):
    m = metrics(page)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
    flag = "OVERFLOW" if m["sw"] > m["iw"] or m["bw"] > m["iw"] else "ok"
    print(f"{name}: inner={m['iw']} scroll={m['sw']} body={m['bw']} {flag}")


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(device_scale_factor=2, viewport={"width": 375, "height": 812})
    page = ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    page.evaluate("token => localStorage.setItem('muse_access_token', token)", TOKEN)
    page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(6000)
    shot(page, "app-375-home")
    print("--- visible text ---")
    print(page.inner_text("body")[:1200])
    print("--- buttons ---")
    for i, btn in enumerate(page.query_selector_all("button, a[role='button'], [data-tab]")):
        label = (btn.inner_text() or "").strip().replace("\n", " ")[:40]
        if label:
            print(i, repr(label))
    browser.close()
