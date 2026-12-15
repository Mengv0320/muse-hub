# Batch 1 执行规格：移动端/PC 布局止血 + 聊天提效 + 角色库持久化对齐

> 前置必读：`docs/12-deepseek-v1.3-master-plan.md`
> 范围：以纯前端改造为主（复用现有 `/api/role-presets` 接口），不破坏任何现有后端路由与测试。

---

## 任务 1.1：重构移动端导航 & 二级消息流转

### 目标文件
- `frontend/src/components/layout/MobileBottomNav.vue`
- `frontend/src/components/layout/MobileMoreSheet.vue`（新建，≤140 行）
- `frontend/src/components/layout/AppNavRail.vue`
- `frontend/src/views/WorkspaceView.vue`

### 详细要求
1. **`MobileBottomNav.vue` 移除直接退出按钮**：
   - 改为 5 格：`消息 (chat)` / `军团 (agents)` / `角色库 (roles)` / `审批 (approvals)` / `更多 (more)`（注：Batch 2 上线 `总览` 时再将 `角色库` 移入 `更多`，由 `总览` 占据第 2 格）。
   - 「更多」角标在 WS 断连时显示橙点；点击触发 `emit('openMore')`。
2. **新建 `MobileMoreSheet.vue`（底部 Sheet 抽屉）**：
   - 包含菜单项：`系统设置`、`额度总览`、`邀请码中心`、`全军团档案`、分隔线、红色 `退出登录`（点击后需内联二次确认或 `window.confirm('确认退出当前登录？')`，禁止单点直接退出）。
   - `WorkspaceView.vue` 中接入 `MobileMoreSheet`，让移动端任意页面都能进设置与退出。
3. **移动端消息工作台两级流转（`< 768px`）**：
   - 新增状态 `mobileChatDetailOpen = ref(false)`（默认进入 `chat` tab 时在移动端直接展示全宽 `SessionListPane` 作为一级列表页，点击某群聊/单聊后 `mobileChatDetailOpen = true` 进入 `ChatStage` 正文页）。
   - 当 `activeNav === 'chat' && mobileChatDetailOpen` 且视口 `< 768px` 时：**隐藏 `MobileBottomNav`**，将底部 58px 还给聊天区与软键盘。
   - `ChatHeader` 左侧原汉堡按钮在移动端改为 `ArrowLeft` 返回图标，点击返回会话列表（`mobileChatDetailOpen = false`）。桌面端（`md:` 及以上）行为与三栏展示完全不变。

---

## 任务 1.2：`ChatHeader` 与 `AgentDirectoryView` Header 瘦身

### 目标文件
- `frontend/src/components/chat/ChatHeader.vue`
- `frontend/src/components/chat/ChatHeaderMenu.vue`（新建，≤100 行）
- `frontend/src/components/agents/AgentDirectoryView.vue`
- `frontend/src/components/agents/AgentCard.vue`（新建，≤160 行，从 `AgentDirectoryView` 拆分保持 ≤300 行）

### 详细要求
1. **`ChatHeader.vue` 收口**：
   - 左侧：移动端 `←` 返回键 + 头像 + 标题（确保 390px 下至少展示 6~8 个中文字不被挤成 2 字）；静音时显示可点击红色「已静音」小胶囊（点一下解除静音）。
   - 右侧主动作区最多保留 4 个按钮（移动端仅露 3 个）：`看 VM`（直连频道显示）、`搜索`（`hidden sm:flex`）、`群设置/成员`（`hidden sm:flex`）、`侧栏开关 (PanelRight)`、以及 **`⋯` 更多按钮**（打开 `ChatHeaderMenu`）。
   - `ChatHeaderMenu.vue` 收纳：频道内搜索（手机端可用）、群设置/邀请、静音/恢复、导出 Markdown、清空聊天记录、删除自定义群聊（`slug !== 'general'`）。点击外部或按 `Esc` 关闭。
2. **`AgentDirectoryView.vue` 瘦身 + 筛选 + 卡片重构**：
   - Header 右侧精简为：**`一键巡检`**、**`工具 ▾` Popover**（内含：额度总览、邀请码、全军团档案、角色模板库、系统设置）、主 CTA **`+ 接入新 Muse`**。移动端 Header 严格 ≤ 2 行（最好单行：`标题 + 巡检 + 工具 + 接入`）。
   - Header 下方新增轻量筛选条：搜索框（按备注名/handle/role）+ 状态筛选胶囊（`全部` / `在线` / `执行中` / `异常`）。
   - 拆出 `AgentCard.vue`：
     - 顶区：头像 + 备注名 + role 标签 + 状态徽章 + 右上角 `⋯` 菜单（云端登录、备注/配置、直连官方网页 `mode='browse'`）。
     - 中区：人设摘要（2 行）+ 内联元数据（直连模式 / 审批策略 / 是否独立代理）+ `AgentQuotaInline` + 巡检健康条。
     - 底区固定 3 个等宽主按钮：
       - 若 `status === 'auth_expired'`：首个主按钮高亮红色 **`去云端重登`**，其余为 `1v1 单聊`、`配置`；
       - 正常态：**`1v1 单聊`** ｜ **`看 VM`**（非直连则显示 `配置`） ｜ **`灵魂/文件`**。

---

## 任务 1.3：`CreateTaskModal` 滚动修复与表单分层

### 目标文件
- `frontend/src/components/tasks/CreateTaskModal.vue`

### 详细要求
1. 修复外层容器与滚动：外层蒙层使用 `items-end sm:items-center p-0 sm:p-4`，弹窗容器加 `max-h-[92dvh] sm:max-h-[88vh] rounded-t-2xl sm:rounded-2xl flex flex-col overflow-hidden`，Header 与底部按钮栏 `shrink-0`，表单主体 `flex-1 overflow-y-auto feishu-scroll`。
2. 表单分层：默认展示「任务标题」「执行指令」「指派智能体 + 优先级」「智能调度预览」；将「期望产出」「验收标准」「能力标签」归入可折叠区块「任务契约与能力标签（可选）」（默认在 PC 展开或点击一行即可展开，移动端默认折叠，减少首屏压迫感）。
3. 移动端所有 `<input>` / `<textarea>` / `<select>` 使用 `text-[16px] sm:text-xs` 避免 iOS 缩放。

---

## 任务 1.4：`ChatComposer` 键盘 `@`/`/` + 频道草稿隔离 + 手机 `[+]` 面板 + 气泡移动端操作表

### 目标文件
- `frontend/src/components/chat/ChatComposer.vue`
- `frontend/src/components/chat/ComposerToolSheet.vue`（新建，≤100 行）
- `frontend/src/components/chat/ChatStage.vue`
- `frontend/src/components/chat/MessageActionBar.vue`
- `frontend/src/components/layout/SessionListPane.vue`

### 详细要求
1. **频道级草稿隔离**：`ChatComposer` 内部维护 `draftByChannel: Record<number, string>`（或按 `props.channel?.id` 切换时存取），切换频道不串稿、不丢稿。
2. **`@` 实时联想与全键盘导航**：
   - 输入框尾部匹配 `(?:^|\s)@([a-zA-Z0-9_-]*)$` 时自动弹出成员筛选列表（含 `@all`），按匹配串过滤 `handle` / `display_name`。
   - 支持 `ArrowDown` / `ArrowUp` 移动高亮项、`Enter` 或 `Tab` 补全（替换刚输入的 `@xxx` 为 `@handle `）、`Escape` 关闭菜单。`/` 快捷指令菜单同样支持 `↑/↓/Enter/Esc`。
3. **移动端 `[+]` 工具宫格（`ComposerToolSheet.vue`）**：
   - `< 640px` 时输入框左侧仅保留一个 `[+]` 图标按钮与右侧圆形 `[发送]` 按钮，点击 `[+]` 展开 2×3 宫格工具栏（`@提及`、`传文件/图片`、`阅后即焚密文`、`/discuss 讨论`、`派任务`、`清空输入`）；`sm:` 及以上保持现有桌面单行工具条。
4. **阅读舒适宽度 & 气泡移动端操作**：
   - `ChatStage` 消息流列表外包 `max-w-[900px] mx-auto w-full space-y-4 sm:space-y-5`。
   - `MessageActionBar` 在移动端（`< 640px`）改为气泡下方/点击展开的紧凑操作行，避免 `-top-8` 被顶部 Header 截断或无法 hover 触发。
5. **`SessionListPane` 轻量增强**：新增「仅看未读」小开关；会话按最新消息活跃度排序（收到新 WS 消息自动浮到顶部）。

---

## 任务 1.5：角色库全面接入后端 `/api/role-presets` 持久化

### 目标文件
- `frontend/src/components/roles/RoleGalleryView.vue`
- `frontend/src/components/roles/RoleCardCreator.vue`（新建，≤120 行）
- `frontend/src/constants/rolePresets.ts`

### 详细要求
1. 挂载 `RoleGalleryView` 时调用 `rolePresetApi.list()` 加载服务端自定义角色卡，合并展示在内置 `ROLE_PRESETS` 之前（按 `key` 去重，服务端优先）。
2. 新建/删除自定义角色卡分别调用 `rolePresetApi.create(...)` 与 `rolePresetApi.remove(id)`：
   - **关键约束（来自 `backend/app/schemas/role_preset.py`）**：
     - `key` 必须匹配 `^[A-Za-z0-9][A-Za-z0-9_-]*$`（例如 `custom-${Date.now()}`）。
     - `accent` 最大长度 **32 字符**！统一传入如 `#3370FF` 或不超过 32 字符的渐变预设（`from-[#1B2336] to-[#3370FF]` 刚好 31 字符）。渲染卡片头部时兼容 `#hex`（用 inline `background`）与 `from-...` Tailwind 类。
3. **平滑迁移旧本地数据**：若检测到 `localStorage` 中 `muse_custom_role_presets_v1` 有旧数据，在顶部展示轻量提示条「检测到本机旧版自定义角色卡 N 张，点击一键同步到服务器」，同步成功后清空本地旧 key。
4. 增强筛选与信息展示：增加搜索框 + 标签筛选；每张卡片右上/底部展示当前使用相同 `role` 的 Muse 成员数量徽章；支持「克隆为新模板」预填创建表单。
5. 移动端适配：Header 只留标题 + `烧录设置 ▾` + `+ 新建`；烧录 `SOUL.md` 开关收纳进下拉或应用确认条，不再占满 3 行。

---

## Batch 1 验收清单（自测通过后再交付审计）

- [ ] 所有改动/新建 `.vue` 文件行数均 **≤ 300 行**。
- [ ] `cd frontend && npm run build` 零报错、零 TS 错误；`cd backend && pytest -q` 全绿。
- [ ] `390×844`：底部无误触退出；进聊天隐藏底栏、点 `←` 返回列表；`CreateTaskModal` 可顺畅滚动到底部提交；`AgentDirectoryView` / `ChatHeader` / `RoleGalleryView` 无按钮挤压。
- [ ] `1440×900`：三栏工作台正常，切频道草稿隔离，输入 `@` 与 `/` 支持键盘上下键回车选中。
- [ ] 角色库新建/刷新页面/跨端均从 `/api/role-presets` 读取，无 422 校验错误。
