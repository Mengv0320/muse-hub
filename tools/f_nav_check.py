"""F 集成 QA：手机端「列表 → 详情 → 返回」只退一层，并保留列表位置。

前置：`cd frontend && npm run build && npx vite preview --port 4173 --strictPort`
运行：`backend\\.venv\\Scripts\\python.exe tools\\f_nav_check.py`
"""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:4173"
SHOTS = Path(__file__).resolve().parent / "shots"
NOW = "2026-12-14T10:00:00"


def agent(agent_id: int, handle: str, name: str) -> dict:
    return {
        "id": agent_id, "handle": handle, "display_name": name, "role": "dev",
        "system_prompt": "", "transport": "muse_direct", "model_id": None,
        "capabilities": [], "status": "idle", "has_muse_cookie": True,
        "muse_proxy_url": None, "muse_session_id": f"sess-{agent_id}",
        "approval_policy": "manual", "handshaked_at": NOW, "current_task_id": None,
        "current_step": None, "progress": 0, "last_heartbeat_at": NOW, "created_at": NOW,
    }


AGENTS = [agent(i, f"muse{i}", f"Muse 小助 {i}") for i in range(1, 4)]
CHANNELS = [
    {
        "id": i, "slug": f"channel-{i}", "name": f"研发群 {i}", "topic": "",
        "channel_type": "group", "dm_agent_id": None, "is_muted": False, "max_hops": 3,
        "created_at": NOW, "members": [],
    }
    for i in range(1, 13)
]
MESSAGES = [
    {
        "id": i, "channel_id": 1, "thread_id": None, "sender_type": "agent", "sender_id": 1,
        "sender_name": "Muse 小助", "msg_type": "chat", "content": f"第 {i} 条消息",
        "mentions": [], "task_id": None, "hop_count": 0, "created_at": NOW,
    }
    for i in range(1, 4)
]


def stub(route) -> None:
    path = route.request.url.split("/api", 1)[-1].split("?")[0]
    data: object = {"items": [], "total": 0, "page": 1, "page_size": 100}
    if path.endswith("/auth/me"):
        data = {"id": 1, "username": "梦桑", "role": "admin"}
    elif path == "/channels":
        data = {"items": CHANNELS, "total": len(CHANNELS), "page": 1, "page_size": 100}
    elif path == "/agents":
        data = {"items": AGENTS, "total": len(AGENTS), "page": 1, "page_size": 100}
    elif "/messages" in path:
        data = {"items": MESSAGES, "total": len(MESSAGES), "page": 1, "page_size": 100}
    elif path.endswith("/context"):
        data = {"channel_id": 1, "channel_type": "group", "thread_id": None, "summary": None,
                "tier1": [], "tier2": [], "tier3": []}
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": data}))


def list_state(page) -> dict:
    return page.evaluate(
        """() => {
          const list = document.querySelector('.feishu-scroll');
          const ta = document.querySelector('textarea');
          return {
            listScroll: list ? Math.round(list.scrollTop) : -1,
            listVisible: !!(list && list.offsetParent !== null),
            chatVisible: !!(ta && ta.offsetParent !== null),
            href: location.href,
            historyLen: history.length,
          };
        }"""
    )


def main() -> int:
    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 375, "height": 812}, has_touch=True, is_mobile=True)
        page.route("**/api/**", stub)
        page.add_init_script("localStorage.setItem('muse_access_token','f-nav'); localStorage.setItem('muse-theme','light')")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(800)

        page.evaluate("() => { const l = document.querySelector('.feishu-scroll'); if (l) l.scrollTop = 120; }")
        page.wait_for_timeout(200)
        before = list_state(page)
        page.screenshot(path=str(SHOTS / "f_375_list_before.png"))

        page.evaluate("() => { const row = [...document.querySelectorAll('.feishu-scroll button')].find((el) => el.textContent.includes('研发群 1')); row && row.click(); }")
        page.wait_for_timeout(600)
        detail = list_state(page)
        page.screenshot(path=str(SHOTS / "f_375_chat_detail.png"))
        if not detail["chatVisible"]:
            failures.append(f"进入详情失败: {detail}")
        if detail["historyLen"] <= before["historyLen"]:
            failures.append(f"详情打开未压入 history 层: {before['historyLen']} → {detail['historyLen']}")

        page.go_back()
        page.wait_for_timeout(600)
        after = list_state(page)
        page.screenshot(path=str(SHOTS / "f_375_back_to_list.png"))
        if after["chatVisible"]:
            failures.append(f"系统返回未退出详情: {after}")
        if after["href"] != before["href"]:
            failures.append(f"系统返回离开了页面: {after['href']}")
        if after["listScroll"] < 100:
            failures.append(f"列表滚动位置丢失: 120 → {after['listScroll']}")

        page.evaluate("() => { const row = [...document.querySelectorAll('.feishu-scroll button')].find((el) => el.textContent.includes('研发群 1')); row && row.click(); }")
        page.wait_for_timeout(500)
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        esc = list_state(page)
        if esc["chatVisible"]:
            failures.append(f"Escape 未退出详情: {esc}")

        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        if overflow > 1:
            failures.append(f"375px 横向溢出 {overflow}px")

        fonts = page.evaluate(
            """() => [...document.querySelectorAll('input, textarea, select')]
              .filter((el) => el.offsetParent !== null)
              .map((el) => ({ tag: el.tagName.toLowerCase(), size: parseFloat(getComputedStyle(el).fontSize) }))
              .filter((item) => item.size < 16)"""
        )
        if fonts:
            failures.append(f"手机端输入控件字号 <16px（聚焦会触发 iOS 缩放）: {fonts}")

        print(json.dumps({"before": before, "detail": detail, "after": after, "escape": esc,
                          "overflow": overflow, "smallFonts": fonts, "failures": failures}, ensure_ascii=False))
        browser.close()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
