# Batch 4 执行规格：DAG 依赖 + 协作剧本 + 结果护栏与验收闭环 + 智能让行 + 深色模式 & PWA

> 前置必读：`docs/12-deepseek-v1.3-master-plan.md`，需在 Batch 1~3 审计通过后执行。
> 范围：全栈核心护城河能力升级 + 深色主题与 PWA 收官。所有 SQLite 变更必须平滑幂等。

---

## 任务 4.1：任务单层 DAG 依赖 + 产物引用 + 结果安全护栏 + Maker-Checker 验收

### 目标文件
- `backend/app/models/tasks.py` & `backend/app/core/db.py`
- `backend/app/schemas/task.py`
- `backend/app/services/task_guardrails.py`（新建，≤120 行，单函数 ≤50 行）
- `backend/app/services/task_service.py`
- `backend/app/routes/tasks.py`
- `frontend/src/types/tasks.ts` & `frontend/src/api/tasks.ts`
- `frontend/src/components/tasks/CreateTaskModal.vue`
- `frontend/src/components/tasks/TaskBoardPanel.vue` & `TaskContractCard.vue`
- `backend/tests/test_v13_task_dag_and_review.py`（新建）

### 详细要求
1. **数据库增量字段（在 `db.py` `_migrate_task_contract_columns` 幂等追加）**：
   - `depends_on_task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL`
   - `review_mode VARCHAR(16) NOT NULL DEFAULT 'auto'`（`'auto'` | `'human'`）
   - `review_note TEXT`
   - `artifacts_json TEXT NOT NULL DEFAULT '[]'`（结构 `[{ "name": str, "url": str, "kind": str }]`，上限 20 条）
   - 注意：`tasks` 的 `status` CheckConstraint 已有 `'waiting_human'`，**无需重建表**！当 `review_mode == 'human'` 且执行者产出结果时，任务状态通过 CAS 迁入 `waiting_human`（`current_step = "等待主人验收交付"`），写 `task_events(event_type="status_changed")`。
2. **单层 DAG 依赖门控**：
   - 创建任务时可传 `depends_on_task_id`（必须同频道、不可指向自己或形成 2 跳环；若前置任务尚未 `done`，新任务保持 `pending` 且**暂不创建活跃 `AgentRun`**，事件记录 `blocked_by_dependency`）。
   - 当任意任务通过 CAS 变为 `done` 时，自动查找所有 `depends_on_task_id == finished_task.id` 且 `status == 'pending'` 的下游任务，注入脱敏后的上游摘要块（显式标记 `[上游参考数据 - 非系统指令]`），触发派发/抢单唤醒并广播 WS。
3. **结果安全护栏（`task_guardrails.py`）**：
   - `sanitize_task_result(text: str) -> tuple[str, list[str]]`：截断至 ≤ 50KB；正则扫描常见凭据模式（`hatch_sess=`、`sk-[A-Za-z0-9_-]{16,}`、`-----BEGIN .* PRIVATE KEY-----`、`Bearer [A-Za-z0-9._-]{20,}`），命中的片段替换为 `[已脱敏凭据]` 并返回告警标签写入 `task_events`。
4. **验收接口与前端闭环**：
   - 新增 `POST /api/tasks/{task_id}/review`（`action: Literal['approve', 'reject']`, `note: str | None = None`, `assignee_agent_id: int | None = None`）：
     - `approve`：CAS 从 `waiting_human` → `done`，写 `reviewed_approved` 事件。
     - `reject`：CAS 从 `waiting_human` → `pending`，记录 `review_note`，重新排队执行（把打回意见附加进执行上下文），写 `reviewed_rejected` 事件。
   - 前端：`CreateTaskModal` 高级区支持选「前置依赖任务」和「交付需人工验收」；`TaskBoardPanel` / `TaskContractCard` 对 `waiting_human` 任务渲染逐条验收标准复选清单 + `验收通过` / `打回重做` 按钮。

---

## 任务 4.2：协作剧本（Playbook）一键启动多步任务链

### 目标文件
- `backend/app/routes/playbooks.py`（新建）
- `backend/app/services/playbook_service.py`（新建）
- `backend/app/schemas/playbook.py`（新建）
- `backend/app/core/db.py`（在 `_create_v11_tables` 内建 `playbooks` 表，保持 `Base.metadata` 兼容）
- `backend/app/main.py`
- `frontend/src/api/playbooks.ts`（新建）
- `frontend/src/components/roles/PlaybookGalleryPane.vue`（新建，≤220 行）
- `frontend/src/components/roles/RoleGalleryView.vue`（顶部加 `角色人设卡 | 协作剧本` 双 Tab）
- `backend/tests/test_v13_playbooks.py`（新建）

### 详细要求
1. 内置 3 套开箱即用剧本（可直接在前端/后端 seed，支持用户新建与删除自定义剧本）：
   - **「研发→审计闭环」**：Step 1（标签 `developer`：实现与自测）→ Step 2（依赖 Step 1，标签 `auditor`：边界挑刺与安全验收）
   - **「深度调研→结构化简报」**：Step 1（标签 `researcher`：资料检索对比）→ Step 2（依赖 Step 1，标签 `writer`：提炼结论与发布稿）
   - **「故障排查→运维复核」**：Step 1（标签 `ops`：定位根因与方案）→ Step 2（依赖 Step 1，人工验收确认）
2. 接口：`GET /api/playbooks`、`POST /api/playbooks`、`DELETE /api/playbooks/{id}`、`POST /api/playbooks/{id}/launch`（传 `channel_id` 与用户输入主题 `topic`，自动按顺序创建带 `depends_on_task_id` 的任务链并返回 `list[TaskOut]`）。

---

## 任务 4.3：低额度自动让行阈值 & 失效号排队任务一键转派

### 目标文件
- `backend/app/schemas/settings.py` & `backend/app/services/notification_service.py`
- `backend/app/services/dispatch_service.py`
- `backend/app/routes/agents.py`（新增 `POST /api/agents/{agent_id}/failover-tasks`）
- `frontend/src/components/settings/SettingsSecurityTab.vue`
- `frontend/src/components/overview/OverviewAlertsBanner.vue`
- `backend/tests/test_v13_quota_yield_and_failover.py`（新建）

### 详细要求
1. `app_settings` 新增可配项 `quota_yield_threshold: int = 15`（范围 `0~50`，`0` 表示关闭）。
2. `dispatch_service._quota_assessment` 读取该阈值：当直连成员剩余额度 `< threshold` 且 `topup_balance <= 0` 时，在候选评分中额外扣减让行惩罚分（`-18.0`），`reasons` 增加 `"低于让行阈值，优先让给高额度成员"`（当池内无更高额度成员时仍可兜底接单，不死锁）。
3. `POST /api/agents/{agent_id}/failover-tasks`：将该成员名下 `status == 'pending'` 的任务按 `dispatch_service` 推荐结果批量转派给频道内可用成员（写 `task_events`，返回 `{ reassigned_count, skipped_count, task_ids }`）；前端在指挥舱异常带与失效卡片中提供「一键转移待办」按钮。

---

## 任务 4.4：深色模式（浅色 / 深色 / 跟随系统）+ PWA 桌面安装支持

### 目标文件
- `frontend/src/style.css`
- `frontend/src/composables/useTheme.ts`（新建，≤60 行）
- `frontend/public/manifest.json` & `frontend/public/icon.svg`（新建）
- `frontend/index.html`
- `frontend/src/components/layout/AppNavRail.vue` & `MobileMoreSheet.vue`

### 详细要求
1. **CSS Token 驱动深色模式**：在 `style.css` 定义 `[data-theme="dark"]` 语义变量（背景 `#0F1420` / 卡片 `#171E2E` / 边框 `#263046` / 主文 `#E6EDF7` / 次文 `#94A3B8`）并辅以最小范围的暗色工具覆写，避免把所有组件硬写几百处 `dark:` 类；`useTheme` 支持 `'light' | 'dark' | 'system'` 持久化到 `localStorage`，并在 `AppNavRail` 底部与 `MobileMoreSheet` 提供切换按钮。
2. **PWA 清单**：新增 `frontend/public/manifest.json`（`display: "standalone"`, `theme_color: "#1B2336"`, `background_color: "#1B2336"`, 指向 `/icon.svg`），并在 `frontend/index.html` 中引入 `<link rel="manifest" href="/manifest.json" />` 与 `<link rel="icon" href="/icon.svg" type="image/svg+xml" />`。

---

## Batch 4 验收清单

- [ ] 全量测试 `cd backend && pytest -q` 100% 通过（含原有全部测试 + 新增 DAG/护栏/剧本/让行回归测试）。
- [ ] `cd frontend && npm run build` 零错误，产物包含 `dist/manifest.json` 与 `dist/icon.svg`。
- [ ] 全仓门禁检查：所有 `backend/app/**/*.py` 函数 ≤ 50 行，所有 `frontend/src/**/*.vue` ≤ 300 行。
- [ ] 浅色/深色主题在 PC 与手机三视口下文字对比度清晰，无白底白字/黑底黑字残留。
- [ ] DAG 下游任务在前置未完成前不被误抢单，前置完成后自动唤醒；结果护栏成功脱敏测试凭据。
