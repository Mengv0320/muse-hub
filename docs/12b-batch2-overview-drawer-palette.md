# Batch 2 执行规格：全局指挥舱 + 右侧抽屉四分治 + 审批/设置升级 + `Ctrl+K` 命令面板

> 前置必读：`docs/12-deepseek-v1.3-master-plan.md`，需在 Batch 1 审计通过后执行。
> 范围：前端新增指挥舱与命令面板 + 后端补一个轻量只读聚合接口（也可组合现有接口，推荐新增 `/api/overview` 消除 N+1 多次请求）。

---

## 任务 2.1：后端轻量只读聚合接口 `GET /api/overview`

### 目标文件
- `backend/app/routes/overview.py`（新建）
- `backend/app/services/overview_service.py`（新建，每函数 ≤50 行）
- `backend/app/schemas/overview.py`（新建）
- `backend/app/main.py`（注册 router）
- `backend/tests/test_v13_overview.py`（新建回归测试）

### 接口契约
- `GET /api/overview`（鉴权：`Depends(require_admin)`，`response_model=Data[OverviewOut]`）
- 返回结构 `OverviewOut`：
  - `agents_summary`: `{ total, online, working, auth_expired, low_quota }`（`low_quota` 为直连且缓存周剩余 `< 20%` 且无额外词元的数量）
  - `quota_summary`: `{ average_remaining_percent: float | None, total_topup_balance: int, checked_count: int }`
  - `tasks_summary`: `{ pending, running, waiting_human, done_today, failed_today }`
  - `pending_approvals_count`: `int`
  - `active_tasks`: 最近 10 条跨频道活跃任务（`pending` / `running` / `waiting_human`），含 `id, channel_id, channel_name, title, status, priority, progress, assignee_agent_id, assignee_handle, current_step, updated_at`
  - `upcoming_jobs`: 最近 8 条已启用的本地 `scheduled_jobs`（按 `next_run_at` 升序），含 `id, channel_id, title, target_agent_id, next_run_at, last_status, last_error`
  - `alerts`: 异常优先处置列表（自动聚合：`auth_expired` 成员、`stalled` 运行中的 run、最近 `last_status == 'error'` 的定时任务、额度告急成员），每条含 `kind, severity('high'|'medium'), title, detail, agent_id, channel_id`。
- **注意**：绝不暴露 Cookie、代理 URL、原始堆栈；所有聚合查询走批量 SQL，禁止 N+1。

---

## 任务 2.2：新增全局指挥舱页面 `OverviewView.vue` & 导航最终定型

### 目标文件
- `frontend/src/types/navigation.ts`（扩展 `NavSection = 'chat' | 'overview' | 'agents' | 'roles' | 'approvals'`）
- `frontend/src/api/overview.ts`（新建）
- `frontend/src/components/overview/OverviewView.vue`（新建，≤240 行）
- `frontend/src/components/overview/OverviewAlertsBanner.vue`（新建，≤120 行）
- `frontend/src/components/layout/AppNavRail.vue`
- `frontend/src/components/layout/MobileBottomNav.vue`
- `frontend/src/components/layout/MobileMoreSheet.vue`
- `frontend/src/views/WorkspaceView.vue`

### 排布规格
1. **导航定型**：
   - PC `AppNavRail` 主导航为 5 项：`消息` / `总览` / `军团` / `角色库` / `审批`；移除原来左侧重复的 `看板` / `记忆` 快捷图标；顶部头像下方增加「搜索 (`Ctrl+K`)」图标按钮。
   - Mobile `MobileBottomNav` 5 格定型为：`消息` / `总览` / `军团` / `审批` / `更多`；将 `角色库` 放入 `MobileMoreSheet` 首位。
2. **`OverviewView.vue` 布局**：
   - **Header**：标题「全局指挥舱」+ 刷新按钮 + `一键巡检` + `+ 接入 Muse`。
   - **KPI 四卡**：PC `grid-cols-4`，Mobile `grid-cols-2`：`在线军团`、`平均剩余额度`（点开额度中心）、`活跃任务`、`待处理审批`（点跳审批页）。
   - **异常优先处置带（`OverviewAlertsBanner.vue`）**：仅 `alerts.length > 0` 时高亮渲染，每条异常直接给行动按钮：
     - `auth_expired` → `云端重登`
     - `stalled` → `看 VM 接管`
     - `job_error` → `前往频道`
     - `low_quota` → `看额度`
   - **主区（PC 双列 `lg:grid-cols-[1.15fr_1fr]`，Mobile 分段 Tab 切换 `军团矩阵 | 活跃任务 | 近期定时`）**：
     - 左列：全军团紧凑状态矩阵（头像、名称、状态点、当前步数、周额度微进度条、快捷按钮 `[单聊]` `[VM]`）。
     - 右列：跨频道活跃任务列表（点击跳至对应频道并打开右侧任务抽屉）+ 近期定时排期。

---

## 任务 2.3：右侧抽屉 4 Tab 分治（`任务 / 定时 / 文件 / 记忆`）

### 目标文件
- `frontend/src/components/layout/RightDrawer.vue`
- `frontend/src/components/tasks/TaskBoardPanel.vue`
- `frontend/src/components/tasks/ChannelSchedulePane.vue`（新建，≤180 行）
- `frontend/src/views/WorkspaceView.vue`

### 详细要求
1. `rightTab` 类型扩展为 `'tasks' | 'schedules' | 'files' | 'ctx'`。
2. **`任务` Tab（`TaskBoardPanel.vue` 精简）**：只展示站内结构化任务单（进行中置顶 + 已结束折叠归档 + 重新派发 + 契约与时间线），顶部增加「+ 派任务」快捷按钮。
3. **`定时` Tab（新建 `ChannelSchedulePane.vue`）**：统一承载 `ScheduledJobsSection`（本地定时）+ Meta 原生定时任务（活跃/已到期折叠/一键清理/同步）。
4. `RightDrawer` 顶部 4 个 Tab 带各自数字角标，PC 宽度 `lg:w-[324px]`，移动端保持全高滑出抽屉且 Tab 文字不换行、不溢出。

---

## 任务 2.4：全局审批中心 & 系统设置分组升级

### 目标文件
- `frontend/src/components/tasks/ApprovalCenterView.vue`
- `frontend/src/components/settings/SettingsModal.vue`
- `frontend/src/components/settings/SettingsWebhookTab.vue`（新建，≤120 行）
- `frontend/src/components/settings/SettingsSecurityTab.vue`（新建，≤120 行）

### 详细要求
1. **`ApprovalCenterView.vue`**：
   - 增加分段过滤：`待处理` / `已通过` / `已驳回` / `全部`；增加按频道下拉过滤。
   - 待处理卡片顶部展示「来源频道 · 已等待 N 分钟」+ 右侧提供 `看 VM`（该频道有直连成员时）与 `回原群`。
   - 手机端操作按钮保证足够触控高度（`min-h-[40px]`）。
2. **`SettingsModal.vue` 分组重构**：
   - 改为 4 个清晰分组 Tab（PC 左侧窄菜单 `w-[150px]` + 右侧内容，Mobile 顶部横向可滚动 Tab 条）：
     - `网络与代理`（全局代理保存 + 测速结果）
     - `消息推送`（Webhook 配置与测试，抽到 `SettingsWebhookTab.vue`）
     - `OpenAI 网关`（`/v1` Base URL 复制 + API Key 生成/轮换 + 使用示例）
     - `安全与密码`（修改管理员密码，抽到 `SettingsSecurityTab.vue`，Batch 4 再于此处加额度让行阈值）。
   - 固定弹窗高度与滚动区，彻底解决当前一长串表单滚动繁琐的问题。

---

## 任务 2.5：全局命令面板 `CommandPalette.vue`（`Ctrl+K` / `⌘K`）

### 目标文件
- `frontend/src/components/shared/CommandPalette.vue`（新建，≤200 行）
- `frontend/src/views/WorkspaceView.vue`

### 详细要求
1. 监听全局 `keydown`：`(e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k'` 打开/关闭面板；支持 `ArrowUp` / `ArrowDown` / `Enter` / `Escape` 全键盘操作。
2. 支持即时模糊检索 4 组结果：
   - **快捷动作**：新建群聊、接入新 Muse、派发结构化任务、一键军团巡检、打开额度中心、打开邀请码、打开系统设置、切到指挥舱/审批/角色库。
   - **群聊频道**：回车直接切换频道并进入聊天。
   - **Muse 成员**：回车开启 1v1 单聊；每行右侧提供快捷按钮 `看 VM` / `灵魂`。
3. 桌面端与移动端均可触发（移动端在 `AppNavRail` 隐藏时，可在 `OverviewView` 或 `SessionListPane` 搜索图标旁触发）。

---

## Batch 2 验收清单

- [ ] `backend/tests/test_v13_overview.py` 覆盖空态、多状态聚合、异常 alerts、无敏感信息泄露、鉴权拦截（401）。
- [ ] 所有新增/修改 Python 函数 ≤ 50 行，所有 `.vue` 文件 ≤ 300 行。
- [ ] `pytest -q` 与 `npm run build` 全通过。
- [ ] 三视口验证：指挥舱无溢出、右侧抽屉 4 Tab 切换清晰、设置弹窗 Tab 分组流畅、`Ctrl+K` 全键盘可用。
