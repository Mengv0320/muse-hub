"""B 单手机端聊天验收：320/375/390 布局、横向溢出、输入区、键盘模拟、长回复截图。

前置：cd frontend && npm run build && npx vite preview --port 4173 --strictPort
运行：backend\\.venv\\Scripts\\python.exe tools\\chat_mobile_b_check.py
"""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:4173"
SHOTS = Path(__file__).resolve().parent / "shots"
NOW = "2026-12-14T10:00:00"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def agent(agent_id: int, handle: str, name: str, transport: str = "muse_direct") -> dict:
    return {
        "id": agent_id, "handle": handle, "display_name": name, "role": "dev",
        "system_prompt": "", "transport": transport, "model_id": None,
        "capabilities": [], "status": "idle", "has_muse_cookie": transport == "muse_direct",
        "muse_proxy_url": None, "muse_session_id": f"sess-{agent_id}",
        "approval_policy": "manual", "handshaked_at": NOW, "current_task_id": None,
        "current_step": None, "progress": 0, "last_heartbeat_at": NOW, "created_at": NOW,
    }


AGENTS = [agent(1, "muse", "Muse 小助"), agent(2, "muse1", "Muse 一号")]
CHANNELS = [
    {"id": 1, "slug": "general", "name": "研发群", "topic": "移动端验收",
     "channel_type": "group", "dm_agent_id": None, "is_muted": False, "max_hops": 3,
     "created_at": NOW, "members": [{"id": 1, "agent_id": 1, "handle": "muse",
     "display_name": "Muse 小助", "auto_reply": True, "joined_at": NOW}]},
    {"id": 2, "slug": "dm-muse1", "name": "Muse 一号", "topic": "",
     "channel_type": "dm", "dm_agent_id": 2, "is_muted": False, "max_hops": 1,
     "created_at": NOW, "members": []},
]


def message(msg_id: int, sender: str, content: str, kind: str = "chat", meta: dict | None = None) -> dict:
    return {
        "id": msg_id, "channel_id": 1, "thread_id": None,
        "sender_type": "agent" if sender != "梦桑" else "human",
        "sender_id": 1 if sender != "梦桑" else None, "sender_name": sender,
        "msg_type": kind, "content": content, "mentions": [], "task_id": None,
        "hop_count": 0, "created_at": NOW, **({"meta": meta} if meta else {}),
    }


def image(file_id: str, name: str) -> dict:
    return {"file_id": file_id, "url": f"/api/media/{file_id}.png", "filename": name,
            "mime": "image/png", "kind": "image", "size": 2048}


MESSAGES = [
    message(1, "梦桑", "移动端长内容与输入区验收开始。"),
    message(2, "Muse 小助", "连续 200 字符 URL：https://example.com/" + "a" * 200),
    message(3, "Muse 小助", "```js\nconst longLine = '" + "x" * 180 + "'\n```"),
    message(4, "Muse 小助", "四附件混排：", meta={"attachments": [
        image("f1", "现场截图-登录页.png"), image("f2", "现场截图-聊天页.png"),
        {"file_id": "f3", "url": "/api/media/f3.pdf", "filename": "移动端验收报告.pdf",
         "mime": "application/pdf", "kind": "file", "size": 4096},
        {"file_id": "f4", "url": "/api/media/f4.mp4", "filename": "录屏-键盘弹起.mp4",
         "mime": "video/mp4", "kind": "video", "size": 8192},
    ]}),
    message(5, "Muse 小助", "表格行：| 场景 | 320px | 375px | 390px |\n| 输入区 | 通过 | 通过 | 通过 |\n| 长内容 | 局部横滚 | 局部横滚 | 局部横滚 |"),
] + [message(i, "梦桑" if i % 2 else "Muse 小助", f"历史消息 {i}：用于制造滚动上下文。") for i in range(6, 18)] + [
    message(18, "Muse 小助", "长回复：第一段说明流式渲染不能抢滚动位置。" + "流式文本" * 24 +
            "\n第二段包含代码：\n```python\nprint('" + "y" * 120 + "')\n```\n结尾。" + "长内容" * 20),
]


def stub(route):
    request = route.request
    path = request.url.split("/api", 1)[-1].split("?")[0]
    if path.startswith("/media/") and path != "/media/upload":
        route.fulfill(status=200, content_type="image/png", body=PNG)
        return
    data: object = {"items": [], "total": 0, "page": 1, "page_size": 100}
    if path.endswith("/auth/me"):
        data = {"id": 1, "username": "Admin", "role": "admin"}
    elif path == "/channels":
        data = {"items": CHANNELS, "total": 2, "page": 1, "page_size": 100}
    elif path == "/agents":
        data = {"items": AGENTS, "total": 2, "page": 1, "page_size": 100}
    elif path == "/media/upload":
        data = {"file_id": "up1", "url": "/api/media/up1.pdf",
                "filename": "2026年Q4-移动端聊天输入区超长文件名验收材料.pdf",
                "mime": "application/pdf", "kind": "file", "size": 1024}
    elif path.endswith("/messages") and request.method == "POST":
        data = message(99, "梦桑", "发送成功")
    elif "/messages" in path:
        data = {"items": MESSAGES, "total": len(MESSAGES), "page": 1, "page_size": 100}
    elif path.endswith("/context"):
        data = {"channel_id": 1, "channel_type": "group", "thread_id": None,
                "summary": None, "tier1": [], "tier2": [], "tier3": []}
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": data}))


MEASURE = """() => {
  const box = (el) => { const r = el.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width),
             h: Math.round(r.height), bottom: Math.round(r.bottom), right: Math.round(r.right) }; };
  const feed = document.querySelector('[data-testid="chat-feed"]');
  const pre = document.querySelector('pre');
  const buttons = [...document.querySelectorAll('[aria-label="消息工具"] button')]
    .filter((el) => el.offsetParent !== null && el.getBoundingClientRect().width > 0)
    .map((el) => ({ label: (el.getAttribute('aria-label') || el.title || el.textContent || '').trim(), ...box(el) }));
  const ta = document.querySelector('textarea');
  const send = document.querySelector('button[aria-label="发送消息"]');
  return {
    viewport: innerWidth, docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    bodyOverflow: document.body.scrollWidth - innerWidth,
    scrollX: scrollX,
    feed: feed ? { clientWidth: feed.clientWidth, scrollWidth: feed.scrollWidth } : null,
    pre: pre ? { clientWidth: pre.clientWidth, scrollWidth: pre.scrollWidth,
                 overflowX: getComputedStyle(pre).overflowX } : null,
    buttons, textarea: ta ? box(ta) : null, send: send ? box(send) : null,
    focused: document.activeElement === ta,
  };
}"""


def enter_chat(page) -> None:
    page.wait_for_timeout(700)
    if page.locator("textarea").first.is_visible():
        return
    page.locator("text=研发群").first.click()
    page.wait_for_selector("textarea", timeout=15000)


def check_width(browser, width: int, report: dict, failures: list[str]) -> None:
    page = browser.new_page(viewport={"width": width, "height": 760})
    page.route("**/api/**", stub)
    page.add_init_script("localStorage.setItem('muse_access_token', 'polish')")
    page.goto(BASE, wait_until="networkidle")
    enter_chat(page)
    page.wait_for_timeout(500)
    data = page.evaluate(MEASURE)
    if data["docOverflow"] > 1:
        failures.append(f"{width}px 文档横向溢出 {data['docOverflow']}px")
    if data["bodyOverflow"] > 1:
        failures.append(f"{width}px body 横向溢出 {data['bodyOverflow']}px")
    page.mouse.wheel(0, 400)
    page.evaluate("window.scrollTo(500, 0)")
    if page.evaluate("scrollX") != 0:
        failures.append(f"{width}px 页面可横向滚动")
    small = [b for b in data["buttons"] if b["h"] < 40 or b["w"] < 40]
    if width < 768 and small:
        failures.append(f"{width}px 输入区触控不足 40: {small}")
    if data["send"]["bottom"] > 760 or data["send"]["right"] > width:
        failures.append(f"{width}px 发送键超出视口")

    page.locator("[data-msg-id='4']").scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"chat_b_{width}_attachments.png"))
    page.evaluate("""() => { const feed = document.querySelector('[data-testid="chat-feed"]');
      const msg = document.querySelector("[data-msg-id='18']");
      feed.scrollTop += msg.getBoundingClientRect().top - feed.getBoundingClientRect().top - 8; }""")
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"chat_b_{width}_long_reply.png"))
    kb = None
    if width < 768:
        page.locator("textarea").fill("键盘弹起模拟：光标与发送键必须可见")
        page.locator("textarea").focus()
        page.screenshot(path=str(SHOTS / f"chat_b_{width}_keyboard_before.png"))
        page.set_viewport_size({"width": width, "height": 380})
        page.wait_for_timeout(350)
        kb = page.evaluate(MEASURE)
        if not kb["focused"]:
            failures.append(f"{width}px 键盘模拟后输入框失焦")
        if kb["textarea"]["bottom"] > 380 or kb["send"]["bottom"] > 380:
            failures.append(f"{width}px 键盘模拟后光标/发送键不可见")
        page.screenshot(path=str(SHOTS / f"chat_b_{width}_keyboard_after.png"))
        page.set_viewport_size({"width": width, "height": 760})
    report[str(width)] = {"base": data, "keyboard": kb}
    page.close()


def check_attachment(page, report: dict, failures: list[str]) -> None:
    posts: list[str] = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" and "/messages" in r.url else None)
    page.set_input_files("input[type=file]", [{
        "name": "2026年Q4-移动端聊天输入区超长文件名验收材料.pdf",
        "mimeType": "application/pdf", "buffer": b"polish-b",
    }])
    page.wait_for_selector("text=2026年Q4", timeout=10000)
    name = page.locator("text=2026年Q4").first
    metrics = name.evaluate("el => ({ text: el.textContent, cw: el.clientWidth, sw: el.scrollWidth, overflow: getComputedStyle(el).textOverflow })")
    page.screenshot(path=str(SHOTS / "chat_b_320_attachment.png"))
    if "…" not in metrics["text"] or not metrics["text"].endswith(".pdf") or metrics["cw"] > 132:
        failures.append(f"长文件名未截断: {metrics}")
    before = len(posts)
    page.locator("button[aria-label^='移除']").first.click()
    page.wait_for_timeout(300)
    if len(posts) != before:
        failures.append("移除附件触发了发送请求")
    if page.locator("text=2026年Q4").count():
        failures.append("移除附件后仍在列表")
    report["attachment"] = {"name": metrics, "posts": len(posts)}


def check_actions(page, report: dict, failures: list[str]) -> None:
    trigger = page.locator("button:has-text('操作')").first
    if trigger.count() == 0:
        failures.append("移动端缺少常驻操作入口")
        return
    trigger.click()
    page.wait_for_timeout(200)
    sizes = page.evaluate("""() => [...document.querySelectorAll('[data-testid="message-actions"] button')]
      .filter((el) => el.offsetParent !== null && ['复制','引用','重试','删除','钉选','任务'].some((t) => (el.title || el.textContent || '').includes(t)))
      .map((el) => ({ label: el.title || el.textContent.trim().slice(0, 8), h: Math.round(el.getBoundingClientRect().height),
                      w: Math.round(el.getBoundingClientRect().width) }))""")
    if not sizes or any(s["h"] < 40 or s["w"] < 40 for s in sizes):
        failures.append(f"操作按钮触控不足/缺失: {sizes}")
    report["actions"] = sizes


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    report: dict = {}
    failures: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for width in (320, 375, 390, 768, 1440):
            check_width(browser, width, report, failures)
        page = browser.new_page(viewport={"width": 320, "height": 760})
        page.route("**/api/**", stub)
        page.add_init_script("localStorage.setItem('muse_access_token', 'polish')")
        page.goto(BASE, wait_until="networkidle")
        enter_chat(page)
        page.wait_for_timeout(400)
        check_attachment(page, report, failures)
        check_actions(page, report, failures)
        page.close()
        browser.close()
    report["failures"] = failures
    report["pass"] = not failures
    (SHOTS / "chat_b_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"pass": not failures, "failures": failures,
                      "report": str(SHOTS / "chat_b_report.json")}, ensure_ascii=False))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
