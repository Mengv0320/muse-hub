# Batch 3 执行规格：VM 体验升维 + 实时状态透明化 + 拖拽上传与消息转任务

> 前置必读：`docs/12-deepseek-v1.3-master-plan.md`，需在 Batch 1 审计通过后执行。
> 范围：后端补 `live-status` 脱敏浏览器摘要 + VM 快捷按键/回收态 + 前端 VM 弹窗重构、手机 VNC 操控条、聊天拖拽上传与消息一键转任务。

---

## 任务 3.1：后端 `live-status` 增加脱敏浏览器当前站点摘要

### 目标文件
- `backend/app/services/live_status_service.py`
- `backend/app/services/vm_screen_service.py`（提供只读辅助函数 `get_agent_browser_summary(agent_id: int) -> dict`）
- `backend/app/schemas/run.py`（给 `LiveRunItemOut` 增加可选字段）
- `frontend/src/types/runs.ts`
- `frontend/src/components/chat/LiveProgressBar.vue`
- `backend/tests/test_v13_live_browser_summary.py`（新建）

### 详细要求
1. **URL 脱敏规则（安全红线）**：
   - 新建小函数 `_sanitize_browser_url(raw: str | None) -> str`（≤25 行）：使用 `urllib.parse.urlsplit`，**彻底丢弃 `query`、`fragment` 和 `userinfo`**，仅保留 `scheme://hostname[:port]/path`（截断至 ≤120 字符）；非 `http`/`https` 或非法 URL 返回空串。
   - `page_title` 清洗控制字符后截断 ≤80 字符。
2. **数据来源优先级**：
   - 先读 `detail.get("current_url")` / `detail.get("page_title")`（如有）；若为空则调用 `vm_screen_service.get_agent_browser_summary(run.agent_id)` 读取内存活跃 `VmScreenSession` 的 `current_url` / `page_title`。
   - `LiveRunItemOut` 新增：`browser_url: str | None = None`、`browser_title: str | None = None`。
3. **前端 `LiveProgressBar.vue` 呈现**：
   - 当 `row.stalled` 为 true 或存在 `browser_url` 时，在单行状态条或展开明细里以轻量标签展示站点域名/标题（如 `卡在 accounts.google.com`），并配醒目的 **`看 VM 接管`** 按钮（点击直接打开该对应 `agent_id` 的 VM 屏幕，不再总是打开频道里第一个 agent！请将 `openVmScreen` 事件升级为支持可选 `agentId?: number`）。

---

## 任务 3.2：`VmScreenModal` 顶栏瘦身 + 回收态处理 + 移动端 VNC 快捷操控栏

### 目标文件
- `frontend/src/components/vm/VmScreenModal.vue`
- `frontend/src/components/vm/VmHeaderBar.vue`（新建，≤130 行）
- `frontend/src/components/vm/VmMobileToolbar.vue`（新建，≤140 行）
- `frontend/src/components/vm/VmSideChatPane.vue`
- `backend/app/services/vm_screen_service.py` & `backend/app/routes/vm_screen.py`（如需后端 RFB/按键支持，见下）

### 详细要求
1. **顶栏瘦身（拆为 `VmHeaderBar.vue`）**：
   - 单行展示：`[←/关闭]` + `成员切换下拉` + `状态徽章（观战/已接管）` + 主 CTA（`接管控制` / `交还给 Muse`）+ 桌面端 `实时对话` 开关 + **`⋯` 更多菜单**（内含：`重连画面`、`新标签全屏`、`关闭 VM 浏览器`）。
   - 移动端（`< 1024px`）在顶栏下方固定一条 `36px` 分段切换条：`[ 实时画面 ]` ｜ `[ 1v1 实时指挥 ]`，`iframe` 始终 `v-show` 保活不重连。
2. **接入浏览器回收态（解决 `09-ux-audit-report.md` 遗留项）**：
   - 当 `onRelease(true)` 返回 `active: false` 或轮询 `refreshStatus()` 收到 `st.active === false` 时，明确清空 `iframe` 并渲染「VM 浏览器已回收」提示卡 + **`重新唤起浏览器`** 按钮，不再残留最后冻结帧。
   - 切换多浏览器窗口 `connectVm(t.task_id)` 时强制递增 `iframeKey`，避免复用旧 `session_token`。
3. **移动端 VNC 快捷操控栏（`VmMobileToolbar.vue`）**：
   - 位于画面区域底部（移动端默认展开紧凑单行，PC 端折叠可选展开），包含：
     - **一键粘贴模式**：输入框 + `写入剪贴板` 按钮（调用现有 `vmScreenApi.clipboard`）。
     - **常用按键条**：通过同源 noVNC iframe 的 `contentWindow`（若可访问 noVNC UI/RFB 实例）或后端 `POST /api/agents/{agent_id}/vm-screen/key` 兜底发送：`Ctrl+V`、`Enter`、`Esc`、`Backspace`、`刷新画面`。
     - *实现稳妥性说明*：先检查 `/novnc/vnc.html` 同源页面是否暴露 `UI.rfb.sendKey(...)`；若支持则前端零侵入直发 RFB KeySym（`0xFFE3`+`0x0076`、`0xFF0D`、`0xFF1B`、`0xFF08`），不支持时优雅降级为 toast 引导 + 剪贴板写入，绝不报错崩溃。
4. **`VmSideChatPane.vue` 增加快捷指令芯片**：
   - 输入框上方增加一行可横向滑动的快捷短语芯片：`截当前页面图`、`汇报卡在哪一步`、`继续下一步`（点击填入或一键发送，提升分屏边看边指挥效率）。

---

## 任务 3.3：聊天区拖拽上传 & 消息一键转为结构化任务

### 目标文件
- `frontend/src/components/chat/ChatStage.vue`
- `frontend/src/components/chat/ChatComposer.vue`
- `frontend/src/components/chat/MessageActionBar.vue`
- `frontend/src/components/chat/MessageBubble.vue`
- `frontend/src/components/tasks/CreateTaskModal.vue`
- `frontend/src/views/WorkspaceView.vue`

### 详细要求
1. **拖拽文件上传**：
   - 在 `ChatStage.vue` 外层监听 `dragenter / dragover / dragleave / drop`（用计数器避免子元素触发闪烁）。
   - 拖入文件时覆盖半透明蓝色虚线蒙层「松手上传图片或文件到当前频道」；松手后调用 `composerRef.value?.uploadFiles(files)`（由 `ChatComposer` 通过 `defineExpose` 暴露 `uploadFiles`）。
2. **消息一键转任务**：
   - `MessageActionBar.vue` 新增按钮 `ClipboardList`（「转为任务」），向 `ChatStage` → `WorkspaceView` 冒泡 `createTaskFromMessage(msg)`。
   - `WorkspaceView` 打开 `CreateTaskModal` 并传入可选 prop `initialDraft?: { title?: string; instruction?: string; assigneeId?: number | null }`：
     - 标题自动取消息首行前 40 字；执行指令填入完整消息正文；若消息来自某 Agent，可保留待认领或提示指派。
3. **常用指令片（Prompt Snippets）**：
   - `ChatComposer.vue` 增补 `/s` 或输入工具栏中的「指令模板」轻量 Popover，内置 4 条高频指令（`汇报进度与卡点`、`截图发群里`、`整理成表格结论`、`代码审计与风险清单`），点击一键插入输入框。

---

## Batch 3 验收清单

- [ ] `backend/tests/test_v13_live_browser_summary.py` 验证 query token / userinfo 彻底剥离、无活跃 VM 返回 `None`、超长 URL/标题截断正常。
- [ ] `VmScreenModal`、`VmHeaderBar`、`VmMobileToolbar` 均 ≤ 300 行；Python 函数均 ≤ 50 行。
- [ ] 关闭 VM 浏览器后显示回收空态而非冻结残帧；切换多窗口强制刷新 iframe。
- [ ] 拖入图片/文件到聊天区可正常上传并进入待发附件栏；消息气泡点「转为任务」能预填任务弹窗。
- [ ] `pytest -q` 与 `npm run build` 全部通过，`390×844` 下 VM 弹窗顶栏单行不折行。
