"""P2 证据：首次加载 workspace 时不请求低频弹窗 chunk，首次交互后才请求。

用法：先 `npx vite preview --port 4173 --strictPort`，再运行本脚本。
"""

import json
import re
import sys
from playwright.sync_api import sync_playwright

BASE = "http://localhost:4173"
CHUNKS = (
    "CommandPalette",
    "SettingsModal",
    "VmScreenModal",
    "WorkspaceFilesModal",
    "AddAgentModal",
    "CreateTaskModal",
    "CreateChannelModal",
    "SecretDispatchModal",
    "CloudLoginModal",
)


def stub(route):
    url = route.request.url
    if "/api/auth/me" in url:
        body = {"data": {"id": 1, "username": "Admin", "role": "admin"}}
    else:
        body = {"data": {"items": [], "total": 0}}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def main() -> int:
    lazy_hits: list[str] = []
    requested: set[str] = set()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.route("**/api/**", stub)
        page.add_init_script("localStorage.setItem('muse_access_token', 'ui-check-token')")
        page.on(
            "request",
            lambda req: requested.add(req.url)
            if any(name in req.url for name in CHUNKS)
            else None,
        )
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector('button[title="消息工作台"]', timeout=15000)
        lazy_hits = sorted({name for name in CHUNKS if any(name in url for url in requested)})
        print("初始加载的弹窗 chunk:", lazy_hits or "无")

        page.keyboard.press("Control+k")
        page.wait_for_selector('input[placeholder*="搜索操作"]', timeout=10000)
        after_palette = sorted({name for name in CHUNKS if any(name in url for url in requested)})
        print("Ctrl+K 后的 chunk:", after_palette)

        page.mouse.click(8, 8)
        page.wait_for_timeout(400)
        page.click('button[title*="系统设置"]', timeout=10000)
        page.wait_for_timeout(800)
        after_settings = sorted({name for name in CHUNKS if any(name in url for url in requested)})
        print("打开设置后的 chunk:", after_settings)
        browser.close()

    ok = (
        not lazy_hits
        and "CommandPalette" in after_palette
        and "SettingsModal" in after_settings
        and "VmScreenModal" not in after_settings
        and "WorkspaceFilesModal" not in after_settings
    )
    print("结论:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
