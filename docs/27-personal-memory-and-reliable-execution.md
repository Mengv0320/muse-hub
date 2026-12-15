# 27 — 个人记忆 v1 与可靠执行 v1

## 个人记忆（所有 Agent 共用）

- 表：`personal_memories`（`category` ∈ profile / preference / rule / fact，`pinned`，`source`）。
- API（管理员）：`GET/POST /api/personal-memories`，`PATCH/DELETE /api/personal-memories/{id}`。
- 注入：`context_service.get_context()` 的结果带 `personal_memory`；
  `prompting._personal_memory_block()` 统一渲染为「【主人长期记忆（所有 Agent 共用）】」，
  直连精简 prompt（task / dm / group）与零人设 fallback prompt 都会带上。
- 前端：系统设置 →「个人记忆」标签页（`SettingsPersonalMemoryTab.vue`）可新增、修正、删除。

## 可靠执行（任务断点续跑）

- `tasks.checkpoint_json` 保存最近一次结构化检查点（`summary` + `saved_at`），`tasks.attempt_count` 记录尝试次数。
- `POST /api/tasks/{task_id}/checkpoint`：任务处于 pending / running / waiting_human 时可保存
  `summary`、可选 `progress`、`current_step`；终态返回 409。
- `task_service.requeue_task()` 重新派发时保留 checkpoint，`attempt_count + 1`。
- `prompting._task_prompt()` 会把 `【上次执行检查点（可续跑）】` 追加到任务提示里，下一轮接手直接续跑。
- 任务看板展开项 `TaskCheckpointCard` 显示最近 `checkpoint.summary`、`saved_at` 与 `attempt_count`。
- 旧 SQLite 库在 `core/db._migrate_task_contract_columns()` 中自动补列，无需手工迁移。
