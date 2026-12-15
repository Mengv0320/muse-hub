# Muse Hub v1.3 全面体验与能力升级总纲（DeepSeek 执行手册）

> 基线版本：`v1.1.14` | 拆分为 4 个独立批次（`12a` → `12b` → `12c` → `12d`）
> 执行策略：每完成一个 Batch，必须通过构建与测试门禁并停下来提交审计，禁止跨批次混改。

---

## 一、升级目标

1. **移动端从“能打开”升级为“原生级顺手”**：消除底部误触退出、Header 多行挤压、弹窗无法滚动、手机操作 VNC 困难。
2. **PC 端信息架构收口与提效**：精简冗余顶栏按钮，新增全局指挥舱、`Ctrl+K` 命令面板、频道草稿隔离与键盘 `@`/`/` 选择。
3. **补齐多 Agent 编排闭环**：落地任务前置依赖（单层 DAG）、协作剧本（Playbook）、结果安全护栏、Maker-Checker 验收与低额度自动让行。
4. **工程一致性修复**：角色库全面迁移至后端 `/api/role-presets`，统一弹窗/抽屉响应式规范、深色模式 Token 与 PWA 清单。

---

## 二、不可违背的工程红线（审计一票否决项）

| 红线项 | 硬性标准 |
|---|---|
| Python 函数行数 | `backend/app/**/*.py` 任意 `def` / `async def` 严格 **≤ 50 行**（含 docstring/装饰器外函数体） |
| Vue 文件行数 | `frontend/src/**/*.vue` 任意单文件严格 **≤ 300 行**，超标必须拆子组件 |
| 数据库兼容 | SQLite 平滑增量迁移写入 `backend/app/core/db.py`；新增表放 `_create_v11_tables` 或同类建表函数，**不破坏既有 `Base.metadata` 表数量断言** |
| 接口契约 | 所有新增 FastAPI 路由必须带 `response_model=Data[...]` 与 `Depends(require_admin)`；状态迁移必须走 CAS（校验 `rowcount`） |
| 错误与脱敏 | 用户可见错误全部中文且走 `error_text._friendly_error`；禁止回显代理、内网 IP、Cookie、Token、URL Query 或堆栈 |
| 安全与隐私 | 测试与文档禁用真实 IP/密码/Cookie/Webhook，邮箱一律使用 `example.com` |
| 版本号 | 除非最后审计明确要求发版，**各 Batch 中途不要擅自改动 `VERSION`**（避免触发版本一致性测试漂移） |
| 验证命令 | 每批结束必须运行：`cd backend && pytest -q` 与 `cd frontend && npm run build` 全部 0 错通过 |

---

## 三、全站统一响应式与视觉规范

### 1. 视口断点约定（必须全部验收）
- **宽屏桌面 `1440×900`**：三栏工作台完整展开，聊天正文内部限制 `max-w-[900px] mx-auto` 保证舒适阅读行宽。
- **中屏/平板 `1024×768`**：右侧抽屉可收起，顶栏按钮不折行、不溢出。
- **手机竖屏 `390×844`**：零横向滚动条，所有按钮热区 ≥ `40×40px`（底部导航 ≥ `44×44px`），输入框字体 `text-[16px] sm:text-[14px]` 防止 iOS 自动放大。

### 2. 弹窗 / 抽屉统一外壳规范
- **标准表单弹窗（CreateTask / CreateChannel / Secret / AddAgent）**：
  - PC：居中模态框，`max-h-[88vh] flex flex-col`，Header 与 Footer 固定，仅中间表单区 `flex-1 overflow-y-auto feishu-scroll`。
  - Mobile（`< 640px`）：底部抽屉形态（`items-end sm:items-center`，`rounded-t-2xl sm:rounded-2xl`，`max-h-[92dvh]`，`safe-bottom`）。
- **重型工作台弹窗（VmScreen / CloudLogin / WorkspaceFiles / QuotaCenter / InviteCenter）**：
  - Mobile 保持 `h-[100dvh] rounded-none`，Header 严格单行（≤ 48px），次级动作统一收入 `⋯` 菜单。

### 3. 全局导航最终形态
- **PC `AppNavRail`（64px）**：
  - 顶部：头像 + WS 状态点 + 全局搜索按钮（`Ctrl+K`）。
  - 主导航（5 项）：`消息 (chat)` / `总览 (overview)` / `军团 (agents)` / `角色库 (roles)` / `审批 (approvals)`。
  - 底部：主题切换 / 当前频道静音 / 系统设置 / 退出登录（需确认）。
- **Mobile `MobileBottomNav`（56px + `safe-bottom`）**：
  - 5 格：`消息` / `总览` / `军团` / `审批` / `更多`（弹出 `MobileMoreSheet`：角色库、邀请码、全军团档案、系统设置、主题切换、带确认的退出登录）。
  - **关键体验**：手机端进入具体聊天会话正文时隐藏 `MobileBottomNav`，顶栏左侧提供 `←` 返回会话列表，最大化输入与阅读空间。

---

## 四、四批次执行路线图

| 批次 | 规格文档 | 核心交付 | 依赖 |
|---|---|---|---|
| **Batch 1** | `docs/12a-batch1-layout-mobile-roles.md` | 移动端/PC 布局止血 + 聊天草稿与 `@`/`/` 键盘导航 + 角色库后端持久化对齐 | 无（最先执行） |
| **Batch 2** | `docs/12b-batch2-overview-drawer-palette.md` | 全局指挥舱 + 右侧抽屉 4 Tab 分治 + 审批/设置页升级 + `Ctrl+K` 命令面板 | 依赖 Batch 1 导航类型与菜单规范 |
| **Batch 3** | `docs/12c-batch3-vm-live-ux.md` | VM 顶栏瘦身与回收态 + 手机 VNC 操控栏 + `live-status` 站点摘要 + 拖拽上传与消息转任务 | 依赖 Batch 1 |
| **Batch 4** | `docs/12d-batch4-dag-playbook-guardrails-theme.md` | 任务单层 DAG + 协作剧本 + 结果护栏与验收闭环 + 额度让行与失效转派 + 深色模式 & PWA | 依赖 Batch 1~3 |

---

## 五、每批次交付报告格式（DeepSeek 必须附带）

每完成一个 Batch，请在最终回复中给出：
1. **改动文件清单与行数统计**（标明每个新增/修改 `.vue` 文件总行数，以及后端新增/修改函数中最大行数）。
2. **构建与测试实测输出**：`pytest -q` 通过数、`npm run build` 耗时与结果。
3. **三视口自查结论**：说明 `1440×900`、`1024×768`、`390×844` 下每个改动页面的布局表现。
4. **未决风险或兼容说明**（如有）。
