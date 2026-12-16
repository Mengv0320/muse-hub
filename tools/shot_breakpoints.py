"""Shot the production login page at 375px and desktop to verify no horizontal overflow."""
import os
import pathlib

from playwright.sync_api import sync_playwright

URL = os.environ.get("MUSE_HUB_URL", "http://127.0.0.1:8910/")
OUT = pathlib.Path(__file__).resolve().parent.parent / "shots"
OUT.mkdir(exist_ok=True)


def capture(page, name, width, height):
    page.set_viewport_size({"width": width, "height": height})
    page.goto(URL, wait_until="networkidle", timeout=45000)
    page.wait_for_timeout(1200)
    metrics = page.evaluate(
        "() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth,"
        " bw: document.body.scrollWidth})"
    )
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    overflow = metrics["sw"] > metrics["iw"] or metrics["bw"] > metrics["iw"]
    print(f"{name}: inner={metrics['iw']} scroll={metrics['sw']} body={metrics['bw']} overflow={overflow} -> {path}")


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(device_scale_factor=2)
    page = ctx.new_page()
    capture(page, "login-375", 375, 812)
    capture(page, "login-1440", 1440, 900)
    browser.close()
