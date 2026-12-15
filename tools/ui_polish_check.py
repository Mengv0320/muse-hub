"""F 集成 QA：5 档宽度布局、触控目标、快捷键、弹窗按需加载与横向溢出检查。

前置：`cd frontend && npm run build && npx vite preview --port 4173 --strictPort`
运行：`backend\\.venv\\Scripts\\python.exe tools\\ui_polish_check.py`
"""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:4173"
SHOTS = Path(__file__).resolve().parent / "shots"
LAZY_CHUNKS = ("VmScreenModal", "WorkspaceFilesModal", "AddAgentModal", "SettingsModal")

NOW = "2026-12-14T10:00:00"


def agent(agent_id: int, handle: str, name: str, transport: str = "muse_direct") -> dict:
    return {
        "id": agent_id, "handle": handle, "display_name": name, "role": "dev",
        "system_prompt": "", "transport": transport, "model_id": None,
        "capabilities": [], "status": "idle", "has_muse_cookie": transport == "muse_direct",
        "muse_proxy_url": None, "muse_session_id": f"sess-{agent_id}",
        "approval_policy": "manual", "handshaked_at": NOW, "current_task_id": None,
        "current_step": None, "progress": 0, "last_heartbeat_at": NOW, "created_at": NOW,
    }


AGENTS = [agent(1, "muse", "Muse 小助"), agent(2, "muse1", "Muse 一号"), agent(3, "muse2", "Muse 二号")]

CHANNELS = [
    {
        "id": 1, "slug": "general", "name": "研发群", "topic": "联调",
        "channel_type": "group", "dm_agent_id": None, "is_muted": False, "max_hops": 3,
        "created_at": NOW,
        "members": [{"id": 1, "agent_id": 1, "handle": "muse", "display_name": "Muse 小助", "auto_reply": True, "joined_at": NOW}],
    },
    {
        "id": 2, "slug": "dm-muse1", "name": "Muse 一号", "topic": "",
        "channel_type": "dm", "dm_agent_id": 2, "is_muted": False, "max_hops": 1,
        "created_at": NOW, "members": [],
    },
]


def message(msg_id: int, sender: str, content: str, kind: str = "chat", meta: dict | None = None) -> dict:
    return {
        "id": msg_id, "channel_id": 1, "thread_id": None,
        "sender_type": "agent" if sender != "梦桑" else "human",
        "sender_id": 1 if sender != "梦桑" else None, "sender_name": sender,
        "msg_type": kind, "content": content, "mentions": [], "task_id": None,
        "hop_count": 0, "created_at": NOW, **({"meta": meta} if meta else {}),
    }


MESSAGES = [
    message(1, "梦桑", "早上好，今天把移动端过一遍。"),
    message(2, "Muse 小助", "收到。这里有段很长的一行，用来验证换行不会把整页撑出横向滚动：" + "长文本" * 40),
    message(3, "Muse 小助", "```python\nprint('hello world')\n```"),
    message(4, "Muse 小助", "https://example.com/" + "a" * 120),
    message(5, "Muse 小助", "带附件的一条", meta={"attachments": [
        {"file_id": "f1", "url": "/x.png", "filename": "shot.png", "mime": "image/png", "kind": "image", "size": 1024},
        {"file_id": "f2", "url": "/y.pdf", "filename": "spec.pdf", "mime": "application/pdf", "kind": "file", "size": 2048},
    ]}),
]


def stub(route):
    url = route.request.url
    path = url.split("/api", 1)[-1].split("?")[0]
    data: object = {"items": [], "total": 0, "page": 1, "page_size": 100}
    if path.endswith("/auth/me"):
        data = {"id": 1, "username": "Admin", "role": "admin"}
    elif path == "/channels":
        data = {"items": CHANNELS, "total": len(CHANNELS), "page": 1, "page_size": 100}
    elif path == "/agents":
        data = {"items": AGENTS, "total": len(AGENTS), "page": 1, "page_size": 100}
    elif "/messages" in path:
        data = {"items": MESSAGES, "total": len(MESSAGES), "page": 1, "page_size": 100}
    elif path.endswith("/context"):
        data = {"channel_id": 1, "channel_type": "group", "thread_id": None, "summary": None, "tier1": [], "tier2": [], "tier3": []}
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": data}))


MEASURE = """() => {
  const doc = document.documentElement;
  const overflow = doc.scrollWidth - window.innerWidth;
  const targets = [...document.querySelectorAll('button, a[href], [role="button"]')]
    .filter((el) => el.offsetParent !== null)
    .map((el) => {
      const r = el.getBoundingClientRect();
      return {
        w: Math.round(r.width),
        h: Math.round(r.height),
        label: (el.getAttribute('title') || el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 24),
        cls: (typeof el.className === 'string' ? el.className : '').slice(0, 60),
      };
    })
    .filter((t) => t.w > 0 && t.h > 0);
  const small = targets.filter((t) => t.h < 40 || t.w < 40);
  const offenders = [];
  if (overflow > 1) {
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      if (r.right > window.innerWidth + 1 || r.left < -1) {
        const cls = typeof el.className === 'string' ? el.className : '';
        offenders.push({ tag: el.tagName.toLowerCase(), cls: cls.slice(0, 70), right: Math.round(r.right), width: Math.round(r.width) });
      }
      if (offenders.length >= 6) break;
    }
  }
  return { overflow, targets: targets.length, small: small.slice(0, 12), smallTotal: small.length, offenders };
}"""


def enter_chat(page, width: int) -> None:
    """窄屏先进入会话详情，桌面端直接等输入框。"""
    page.wait_for_timeout(700)
    if page.locator("textarea").first.is_visible():
        return
    page.locator("text=研发群").first.click()
    page.wait_for_selector("textarea", timeout=15000)


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {}
    failures: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for width in (320, 375, 390, 768, 1440):
            page = browser.new_page(viewport={"width": width, "height": 760})
            page.route("**/api/**", stub)
            page.add_init_script("localStorage.setItem('muse_access_token', 'polish')")
            seen: set[str] = set()
            page.on("request", lambda req: seen.add("|".join(n for n in LAZY_CHUNKS if n in req.url)) if any(n in req.url for n in LAZY_CHUNKS) else None)
            page.goto(BASE, wait_until="networkidle")
            enter_chat(page, width)
            page.wait_for_timeout(500)
            page.screenshot(path=str(SHOTS / f"polish_{width}_chat.png"), full_page=False)
            chat = page.evaluate(MEASURE)
            if chat["overflow"] > 1:
                failures.append(f"{width}px 聊天页横向溢出 {chat['overflow']}px")
            if seen:
                failures.append(f"{width}px 首屏已加载弹窗 chunk: {sorted(seen)}")

            report[str(width)] = {"chat": chat}

            if width >= 768:
                page.click('button[title="我的 Muse 军团（接入与备注管理）"]')
                page.wait_for_timeout(500)
                page.screenshot(path=str(SHOTS / f"polish_{width}_agents.png"))
                agents = page.evaluate(MEASURE)
                if agents["overflow"] > 1:
                    failures.append(f"{width}px 成员页横向溢出 {agents['overflow']}px")
                report[str(width)]["agents"] = agents
            page.close()

        page = browser.new_page(viewport={"width": 375, "height": 760})
        page.route("**/api/**", stub)
        page.add_init_script("localStorage.setItem('muse_access_token', 'polish')")
        page.goto(BASE, wait_until="networkidle")
        enter_chat(page, 375)
        page.keyboard.press("Control+k")
        page.wait_for_selector('input[placeholder*="搜索操作"]', timeout=10000)
        page.mouse.click(4, 4)
        page.wait_for_timeout(300)
        page.keyboard.press("Control+k")
        page.wait_for_selector('input[placeholder*="搜索操作"]', timeout=10000)
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        if page.query_selector('input[placeholder*="搜索操作"]'):
            failures.append("375px 命令面板 Escape 未关闭")
        page.screenshot(path=str(SHOTS / "polish_375_palette.png"))
        page.close()

        dark = browser.new_page(viewport={"width": 375, "height": 760})
        dark.route("**/api/**", stub)
        dark.add_init_script("localStorage.setItem('muse_access_token', 'polish'); localStorage.setItem('muse-theme', 'dark')")
        dark.goto(BASE, wait_until="networkidle")
        enter_chat(dark, 375)
        dark.wait_for_timeout(400)
        dark.screenshot(path=str(SHOTS / "polish_375_dark.png"))
        dark_metrics = dark.evaluate(MEASURE)
        if dark_metrics["overflow"] > 1:
            failures.append(f"375px 深色聊天页横向溢出 {dark_metrics['overflow']}px")
        if dark.evaluate("document.documentElement.dataset.theme") != "dark":
            failures.append("深色主题未生效")
        dark.close()
        browser.close()

    (SHOTS / "polish_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for width, data in report.items():
        chat = data["chat"]  # type: ignore[index]
        print(f"{width}px 聊天: 溢出 {chat['overflow']}px, 可点元素 {chat['targets']}, <40px {chat.get('smallTotal', len(chat['small']))}")
        for target in (chat["small"] if int(width) <= 768 else [])[:8]:
            print(f"   小目标: {target['w']}x{target['h']} 「{target['label']}」 class={target.get('cls','')}")
        for offender in chat.get("offenders") or []:
            print(f"   溢出源: <{offender['tag']} class=\"{offender['cls']}\"> right={offender['right']} w={offender['width']}")
    if failures:
        print("FAIL:")
        for item in failures:
            print(" -", item)
        return 1
    print("PASS: 5 档宽度无横向溢出、首屏无弹窗 chunk、快捷键往返正常")
    return 0


if __name__ == "__main__":
    sys.exit(main())
