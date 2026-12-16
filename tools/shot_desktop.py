"""Capture the authenticated overview at desktop width."""
import os
import pathlib

from playwright.sync_api import sync_playwright

URL = os.environ.get("MUSE_HUB_URL", "http://127.0.0.1:8910/")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "shots"
TOKEN = (ROOT / ".ui_token").read_text(encoding="utf-8").strip()

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(device_scale_factor=1, viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    page.evaluate("t => localStorage.setItem('muse_access_token', t)", TOKEN)
    page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(5000)
    page.locator("button:visible", has_text="总览").first.click(force=True, timeout=6000)
    page.wait_for_timeout(2500)
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    page.screenshot(path=str(OUT / "app-1440-overview.png"), full_page=False)
    print(f"1440 scroll={m['sw']}/{m['iw']} overflow={m['sw'] > m['iw']}")
    browser.close()
