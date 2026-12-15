"""Polish C 浏览器证据：移动导航 / 抽屉 / VM 画面（route stub，无后端、无生产数据）。

用法：
  cd frontend && npx vite preview --port 4173 --strictPort
  backend\\.venv\\Scripts\\python.exe tools\\c_nav_vm_check.py

产物：tools/shots/c-375-list.png / c-375-chat.png / c-375-more.png / c-375-vm.png /
      c-812-vm-landscape.png / c-nav-vm-report.json
"""

import json
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://localhost:4173"
ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tools" / "shots"


def channel(cid, name, slug, kind, dm_agent_id=None, member_ids=()):
    members = [
        {
            "id": cid * 10 + aid,
            "agent_id": aid,
            "handle": f"agent-{aid}",
            "display_name": f"成员 {aid}",
            "auto_reply": True,
            "joined_at": "2026-12-01T10:00:00",
        }
        for aid in member_ids
    ]
    return {
        "id": cid,
        "slug": slug,
        "name": name,
        "topic": f"{name} 的说明",
        "channel_type": kind,
        "dm_agent_id": dm_agent_id,
        "is_muted": False,
        "max_hops": 3,
        "created_at": "2026-12-01T10:00:00",
        "members": members,
    }


def agent(aid, name, status="idle"):
    return {
        "id": aid,
        "handle": f"agent-{aid}",
        "display_name": name,
        "role": "assistant",
        "system_prompt": "",
        "transport": "muse_direct",
        "model_id": "muse-1",
        "capabilities": [],
        "status": status,
        "has_muse_cookie": status != "auth_expired",
        "muse_proxy_url": None,
        "muse_session_id": None,
        "approval_policy": "manual",
        "handshaked_at": "2026-12-01T10:00:00",
        "current_task_id": None,
        "current_step": None,
        "progress": 0,
        "last_heartbeat_at": "2026-12-14T15:00:00",
        "created_at": "2026-12-01T10:00:00",
    }


LONG_NAME = "Muse 虚拟机 · 超长账号名称用于验证主操作可见性（生产隔离）"
CHANNELS = [channel(1, "通用", "general", "group")]
CHANNELS += [channel(i, f"产品讨论组 {i:02d} · 移动端回归", f"c{i:02d}", "group") for i in range(2, 17)]
CHANNELS += [
    channel(101, LONG_NAME, "dm-1", "dm", 1, (1,)),
    channel(102, "Muse 虚拟机 · 离线账号", "dm-2", "dm", 2, (2,)),
    channel(103, "Muse 虚拟机 · Key 失效账号", "dm-3", "dm", 3, (3,)),
]
AGENTS = [agent(1, LONG_NAME), agent(2, "离线助手", "offline"), agent(3, "Key 失效助手", "auth_expired")]


def message(mid, cid):
    return {
        "id": mid,
        "channel_id": cid,
        "thread_id": None,
        "sender_type": "agent",
        "sender_id": 1,
        "sender_name": "Muse",
        "msg_type": "chat",
        "content": f"第 {mid} 条消息：移动端打磨轮的上下文内容。",
        "mentions": [],
        "task_id": None,
        "hop_count": 0,
        "created_at": "2026-12-14T15:00:00",
        "meta": {},
    }


def vm_status(active=True):
    return {
        "active": active,
        "agent_id": 1,
        "task_id": "task-1",
        "control_owner": "muse",
        "current_url": "https://example.invalid/remote",
        "page_title": "远端浏览器",
        "width": 1280,
        "height": 720,
        "vnc_url": "data:text/html;charset=utf-8,<body style='margin:0;background:%23141824;color:%239DB4D0;font:14px sans-serif;display:flex;align-items:center;justify-content:center;height:100vh'>VM 屏幕占位</body>",
        "session_token": "stub-token",
        "tasks": [],
    }


def make_stub(calls):
    def stub(route):
        url = route.request.url
        method = route.request.method
        calls.append(f"{method} {url.replace(BASE, '')}")

        def send(payload):
            route.fulfill(status=200, content_type="application/json", body=json.dumps({"data": payload}))

        if "/api/auth/me" in url:
            send({"id": 1, "username": "Admin", "role": "admin"})
        elif "/api/channels/dm/" in url:
            aid = int(url.rsplit("/", 1)[-1])
            send(channel(100 + aid, f"DM {aid}", f"dm-{aid}", "dm", aid, (aid,)))
        elif "/vm-screen/start" in url or "/vm-screen/status" in url:
            send(vm_status(True))
        elif "/vm-screen/takeover" in url:
            send({**vm_status(True), "control_owner": "user"})
        elif "/vm-screen/release" in url:
            send({**vm_status(True), "control_owner": "muse"})
        elif "/vm/wake" in url:
            send({"awake": True, "retryable": False})
        elif url.endswith("/context"):
            send({"channel_id": 1, "channel_type": "group", "thread_id": None, "summary": None,
                  "tier1": [], "tier2": [], "tier3": []})
        elif "/messages" in url:
            items = [message(i, 1) for i in range(1, 13)]
            send({"items": items, "total": len(items), "has_more": False})
        elif "/api/channels?" in url:
            send({"items": CHANNELS, "total": len(CHANNELS)})
        elif "/api/agents?" in url or "/api/agents/status" in url:
            send({"items": AGENTS, "total": len(AGENTS)})
        else:
            send({"items": [], "total": 0})

    return stub


def focus_info(page: Page):
    return page.evaluate(
        """() => {
            const el = document.activeElement
            if (!el) return 'null'
            return [el.tagName, el.getAttribute('title') || '', el.getAttribute('aria-label') || '',
                    (el.textContent || '').trim().slice(0, 20)].join('|')
        }"""
    )


def lock_state(page: Page):
    return page.evaluate(
        """() => ({
            htmlOverflow: document.documentElement.style.overflow || '',
            bodyOverflow: document.body.style.overflow || '',
            flag: document.body.dataset.museScrollLock || '',
        })"""
    )


def list_scroller(page: Page, scroll_top=None):
    return page.evaluate(
        """(top) => {
            const s = [...document.querySelectorAll('div')].find(
                (d) => d.scrollHeight > d.clientHeight + 40 && d.clientHeight > 150
                    && getComputedStyle(d).overflowY !== 'visible' && d.querySelector('button'))
            if (!s) return null
            if (top !== null) s.scrollTop = top
            return { top: Math.round(s.scrollTop), height: s.clientHeight, total: s.scrollHeight }
        }""",
        scroll_top,
    )


def click_row(page: Page, needle: str):
    point = page.evaluate(
        """(needle) => {
            const s = [...document.querySelectorAll('div')].find(
                (d) => d.scrollHeight > d.clientHeight + 40 && d.clientHeight > 150
                    && getComputedStyle(d).overflowY !== 'visible' && d.querySelector('button'))
            if (!s) return null
            const sr = s.getBoundingClientRect()
            const row = [...s.querySelectorAll('button, [role="button"], .cursor-pointer')]
                .find((b) => b.textContent.includes(needle))
            if (!row) return null
            let bb = row.getBoundingClientRect()
            if (bb.top < sr.top || bb.bottom > sr.bottom) {
                row.scrollIntoView({ block: 'center' })
                bb = row.getBoundingClientRect()
            }
            return { x: bb.x + bb.width / 2, y: bb.y + bb.height / 2,
                     visible: bb.top >= sr.top && bb.bottom <= sr.bottom }
        }""",
        needle,
    )
    if not point:
        return None
    page.mouse.click(point["x"], point["y"])
    return point


def box(page: Page, selector: str):
    node = page.query_selector(selector)
    if not node:
        return None
    rect = node.bounding_box()
    return {k: round(v) for k, v in rect.items()} if rect else None


def vm_boxes(page: Page):
    return {
        "modal": box(page, '[role="dialog"][aria-label="Muse 虚拟机实时画面"]'),
        "iframe": box(page, '[role="dialog"][aria-label="Muse 虚拟机实时画面"] iframe'),
        "toolbar": page.evaluate(
            """() => {
                const modal = document.querySelector('[aria-label="Muse 虚拟机实时画面"]')
                if (!modal) return null
                const el = [...modal.querySelectorAll('div')].find(
                    (d) => d.className.includes && String(d.className).includes('shrink-0 border-t')
                        && d.textContent.includes('写入剪贴板'))
                if (!el) return null
                const r = el.getBoundingClientRect()
                const buttons = [...el.querySelectorAll('button')].map((b) => Math.round(b.getBoundingClientRect().height))
                return { top: Math.round(r.top), bottom: Math.round(r.bottom),
                         height: Math.round(r.height), viewport: window.innerHeight,
                         buttonHeights: buttons }
            }"""
        ),
    }


def run(page: Page, report: dict):
    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector('nav[aria-label="底部主导航"]', timeout=15000)
    page.wait_for_timeout(400)
    report["nav_buttons"] = page.evaluate(
        """() => [...document.querySelectorAll('nav[aria-label="底部主导航"] button')].map((b) => ({
            label: b.getAttribute('aria-label') || (b.textContent || '').trim().slice(0, 8),
            height: Math.round(b.getBoundingClientRect().height),
        }))"""
    )
    report["no_horizontal_overflow"] = page.evaluate(
        "() => document.documentElement.scrollWidth <= window.innerWidth + 1"
    )

    # ---- 1. 列表滚到中间 → 进聊天 -------------------------------------------------
    report["list_before"] = list_scroller(page, 260)
    clicked = click_row(page, "产品讨论组 07")
    report["row_clicked"] = clicked
    page.wait_for_timeout(700)
    report["chat_open"] = page.is_visible('button[title="返回会话列表"]')
    report["chat_title"] = page.inner_text("header h1").strip() if page.query_selector("header h1") else None
    page.screenshot(path=str(SHOTS / "c-375-chat.png"))

    # ---- 2. 右抽屉：Escape / 焦点 / 滚动锁 ---------------------------------------
    page.click('button[title="展开/收起右侧任务与上下文"]')
    page.wait_for_timeout(400)
    drawer = '[role="dialog"][aria-label="右侧任务与上下文"]'
    report["drawer_open"] = page.is_visible(drawer)
    report["drawer_lock"] = lock_state(page)
    report["drawer_focus"] = focus_info(page)
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    report["drawer_closed_by_escape"] = not page.is_visible(drawer)
    report["chat_alive_after_drawer"] = page.is_visible('button[title="返回会话列表"]')
    report["focus_after_drawer"] = focus_info(page)
    report["lock_after_drawer"] = lock_state(page)
    report["history_state_after_drawer"] = page.evaluate("() => JSON.stringify(history.state)")

    # 遮罩点击：只关抽屉，不穿透到聊天
    page.click('button[title="展开/收起右侧任务与上下文"]')
    page.wait_for_timeout(350)
    page.mouse.click(8, 30)
    page.wait_for_timeout(350)
    report["drawer_closed_by_backdrop"] = not page.is_visible(drawer)
    report["chat_same_after_backdrop"] = page.is_visible('button[title="返回会话列表"]')

    # ---- 3. 返回列表：滚动位置 + 当前频道 ----------------------------------------
    page.click('button[title="返回会话列表"]')
    page.wait_for_timeout(600)
    report["list_after_back"] = list_scroller(page)
    report["nav_after_back"] = page.is_visible('nav[aria-label="底部主导航"]')
    report["active_channel"] = page.evaluate(
        """() => {
            const row = [...document.querySelectorAll('button')].find((b) =>
                (b.getAttribute('class') || '').includes('bg-[#EBF2FF]') && b.textContent.includes('产品讨论组'))
            return row ? row.textContent.trim().slice(0, 30) : null
        }"""
    )
    report["list_target_after_back"] = page.evaluate(
        """() => {
            const row = [...document.querySelectorAll('button')].find((b) => (b.textContent || '').includes('产品讨论组 07'))
            if (!row) return null
            const r = row.getBoundingClientRect()
            return { top: Math.round(r.top), bottom: Math.round(r.bottom), inViewport: r.top >= 0 && r.bottom <= window.innerHeight }
        }"""
    )
    page.screenshot(path=str(SHOTS / "c-375-list.png"))

    # ---- 4. 更多面板：Escape / 焦点 / 锁 / 系统返回 ------------------------------
    page.click('nav[aria-label="底部主导航"] button[aria-label="更多"]')
    page.wait_for_timeout(400)
    sheet = 'section[aria-label="更多"]'
    report["more_open"] = page.is_visible(sheet)
    report["more_lock"] = lock_state(page)
    report["more_focus"] = focus_info(page)
    page.screenshot(path=str(SHOTS / "c-375-more.png"))
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    report["more_closed_by_escape"] = not page.is_visible(sheet)
    report["list_alive_after_more"] = page.is_visible('nav[aria-label="底部主导航"]')
    report["focus_after_more"] = focus_info(page)
    report["lock_after_more"] = lock_state(page)
    report["history_state_after_more"] = page.evaluate("() => JSON.stringify(history.state)")

    # 系统返回只关弹层，不离开页面
    page.click('nav[aria-label="底部主导航"] button[aria-label="更多"]')
    page.wait_for_timeout(300)
    url_before = page.url
    page.evaluate("history.back()")
    page.wait_for_timeout(600)
    report["system_back_closed_sheet"] = not page.is_visible(sheet)
    report["system_back_kept_page"] = page.url.startswith(url_before.split("?")[0])
    report["history_state_after_system_back"] = page.evaluate("() => JSON.stringify(history.state)")

    # ---- 5. VM 画面（竖屏 375×812） ---------------------------------------------
    click_row(page, "Muse 虚拟机 · 超长账号名称")
    page.wait_for_timeout(700)
    report["chat_after_dm_click"] = page.is_visible('button[title="返回会话列表"]')
    report["header_button_titles"] = page.evaluate(
        "() => [...document.querySelectorAll('header button, header [role=button]')].map((b) => b.getAttribute('title') || (b.textContent || '').trim().slice(0, 12))"
    )
    report["vm_chat_open"] = page.is_visible('button[title="查看并接管 Muse 虚拟机实时屏幕"]')
    report["vm_button_box"] = box(page, 'button[title="查看并接管 Muse 虚拟机实时屏幕"]')
    page.click('button[title="查看并接管 Muse 虚拟机实时屏幕"]')
    page.wait_for_timeout(1400)
    report["vm_open"] = page.is_visible('[role="dialog"][aria-label="Muse 虚拟机实时画面"]')
    report["vm_lock"] = lock_state(page)
    report["vm_portrait"] = vm_boxes(page)
    report["vm_takeover_button"] = page.evaluate(
        """() => {
            const modal = document.querySelector('[aria-label="Muse 虚拟机实时画面"]')
            if (!modal) return null
            const b = [...modal.querySelectorAll('button')].find((x) => /接管|交还/.test(x.textContent || ''))
            if (!b) return null
            const r = b.getBoundingClientRect()
            return { text: (b.textContent || '').trim(), width: Math.round(r.width), height: Math.round(r.height) }
        }"""
    )
    page.click('[aria-label="Muse 虚拟机实时画面"] input[placeholder*="输入文字"]')
    page.evaluate(
        """() => {
            window.__realVV = window.visualViewport
            Object.defineProperty(window, 'visualViewport', {
                configurable: true,
                value: { height: 480, offsetTop: 0, addEventListener() {}, removeEventListener() {} },
            })
            window.dispatchEvent(new Event('resize'))
        }"""
    )
    page.wait_for_timeout(300)
    boxes = vm_boxes(page)
    report["vm_keyboard"] = {
        "modal": boxes["modal"],
        "iframe": boxes["iframe"],
        "toolbar": boxes["toolbar"],
        "keyboardTop": 480,
        "toolbarAboveKeyboard": bool(boxes["toolbar"]) and boxes["toolbar"]["bottom"] <= 480,
        "iframeAboveToolbar": bool(boxes["toolbar"])
        and bool(boxes["iframe"])
        and boxes["iframe"]["y"] + boxes["iframe"]["height"] <= boxes["toolbar"]["top"] + 1,
    }
    page.evaluate(
        """() => {
            Object.defineProperty(window, 'visualViewport', { configurable: true, value: window.__realVV })
            window.dispatchEvent(new Event('resize'))
        }"""
    )
    page.wait_for_timeout(200)
    report["vm_after_keyboard_restore"] = vm_boxes(page)["toolbar"]
    page.screenshot(path=str(SHOTS / "c-375-vm.png"))
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    report["vm_closed_by_escape"] = not page.is_visible('[role="dialog"][aria-label="Muse 虚拟机实时画面"]')
    report["focus_after_vm"] = focus_info(page)
    report["lock_after_vm"] = lock_state(page)

    # ---- 6. VM 画面（横屏 812×375） --------------------------------------------
    page.set_viewport_size({"width": 812, "height": 375})
    page.wait_for_timeout(500)
    page.click('button[title="查看并接管 Muse 虚拟机实时屏幕"]')
    page.wait_for_timeout(1400)
    report["vm_landscape"] = vm_boxes(page)
    report["vm_landscape_lock"] = lock_state(page)
    page.screenshot(path=str(SHOTS / "c-812-vm-landscape.png"))
    page.click('button[title="关闭 VM 画面"]')
    page.wait_for_timeout(400)
    page.set_viewport_size({"width": 375, "height": 812})
    page.wait_for_timeout(500)
    page.click('button[title="返回会话列表"]')
    page.wait_for_timeout(500)

    # ---- 7. 320 / 390 / 768 宽度：无横向溢出，底栏贴底 --------------------------
    widths = {}
    for width in (320, 375, 390, 768):
        page.set_viewport_size({"width": width, "height": 812})
        page.wait_for_timeout(350)
        widths[width] = page.evaluate(
            """() => {
                const nav = document.querySelector('nav[aria-label="底部主导航"]')
                const rect = nav ? nav.getBoundingClientRect() : null
                return {
                    overflow: document.documentElement.scrollWidth - window.innerWidth,
                    navBottomGap: rect ? Math.round(window.innerHeight - rect.bottom) : null,
                    navVisible: rect ? rect.height > 0 : false,
                }
            }"""
        )
    report["widths"] = widths

    # ---- 8. 深色主题 ----------------------------------------------------------
    page.set_viewport_size({"width": 375, "height": 812})
    page.evaluate("() => localStorage.setItem('muse-theme', 'dark')")
    page.reload()
    page.wait_for_timeout(800)
    report["dark_theme_attr"] = page.evaluate("() => document.documentElement.dataset.theme")
    report["dark_nav_visible"] = page.is_visible('nav[aria-label="底部主导航"]')
    page.screenshot(path=str(SHOTS / "c-375-list-dark.png"))

    # ---- 9. 软键盘模拟：visualViewport 缩小时底栏隐藏，恢复后出现 -----------------
    page.evaluate(
        """() => {
            window.__realVV = window.visualViewport
            Object.defineProperty(window, 'visualViewport', {
                configurable: true,
                value: { height: 480, offsetTop: 0, addEventListener() {}, removeEventListener() {} },
            })
            window.dispatchEvent(new Event('resize'))
        }"""
    )
    page.wait_for_timeout(200)
    report["keyboard_nav_display"] = page.evaluate(
        """() => {
            const nav = document.querySelector('nav[aria-label="底部主导航"]')
            return nav ? getComputedStyle(nav).display : null
        }"""
    )
    report["keyboard_nav_aria_hidden"] = page.evaluate(
        "() => document.querySelector('nav[aria-label=\"底部主导航\"]')?.getAttribute('aria-hidden')"
    )
    page.evaluate(
        """() => {
            Object.defineProperty(window, 'visualViewport', { configurable: true, value: window.__realVV })
            window.dispatchEvent(new Event('resize'))
        }"""
    )
    page.wait_for_timeout(200)
    report["keyboard_nav_restored"] = page.is_visible('nav[aria-label="底部主导航"]')


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    report: dict = {}
    calls: list = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        context = browser.new_context(
            viewport={"width": 375, "height": 812},
            is_mobile=True,
            has_touch=True,
            device_scale_factor=2,
            locale="zh-CN",
        )
        page = context.new_page()
        page.route("**/api/**", make_stub(calls))
        page.add_init_script("try { localStorage.setItem('muse_access_token', 'ui-check-token') } catch (e) {}")
        errors: list = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            run(page, report)
        except Exception as exc:  # noqa: BLE001
            report["error"] = repr(exc)
            page.screenshot(path=str(SHOTS / "c-error.png"))
        finally:
            report["page_errors"] = errors
            browser.close()
    report["api_calls"] = calls[-10:]
    out = SHOTS / "c-nav-vm-report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("report:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
