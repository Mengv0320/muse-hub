# Muse Hub v3 后端开发任务卡（派发给 DeepSeek）

> **说明**：请基于当前 `main` 分支（含 `backend/tests` 98 项已通过单测）继续增量开发。
> 如果 [05-v2-deepseek-tasks.md](./05-v2-deepseek-tasks.md) 中的 **任务卡 #9（VM 原生灵魂文件读写）** 尚未实现，请与本文件的 **任务卡 #10** 一并实现并统一提交验收。
>
> **硬性规范**：
> - 所有 Python 函数（含异步函数）单函数行数 **≤ 50 行**（AST 扫描 0 超标）；
> - 全部接口保持向后兼容，统一 `{"data": ...}` 响应包结构；
> - 严禁明文记录用户密码、Cookie 或 Webhook Secret；
> - 补齐对应 `pytest` 单元测试并确保全量通过。

---

## 任务卡 #10：历史向上分页 + 实时步骤流 + VM 文件浏览器 + 手机端 Webhook + 系统设置

### 10.1 历史消息向上分页（`before_id`）
- 改造 `GET /api/channels/{channel_id}/messages`（`app/routes/channels.py` / `app/services/message_service.py`）：
  1. 新增可选查询参数 `before_id: int | None = None`（与现有 `after_id` 同时传入时优先 `after_id`）。
  2. 当传入 `before_id` 时，查询 `channel_id == cid AND id < before_id`，按 `id DESC` 取 `page_size + 1` 条，判断 `has_more = len(rows) > page_size`，截断为 `page_size` 条后按 `id ASC` 正序返回。
  3. 当不传 `before_id` 和 `after_id` 时，同样返回最新 `page_size` 条并计算准确的 `has_more: bool`（在分页返回字典中新增 `has_more` 字段，兼容原有 `items` / `total` / `page` / `page_size`）。

### 10.2 Meta 执行步骤实时进度推送（告别干等）
- 改造 `app/services/muse_direct_client.py` 中的 `send_message_rich`：
  1. 新增可选回调参数 `on_progress: Callable[[str], None] | None = None`。
  2. 在消费 Meta Gateway 流式事件时，识别工具调用/思考阶段事件（如 `tool.call`、`tool.start`、`delta.status`、`thinking` 等，按 `muse-cli` 事件字段提取简短中文描述，例如 `正在执行工具: python` / `正在检索网页...`），带 **1.5 秒节流** 触发 `on_progress(step_text)`。
- 改造 `app/services/muse_direct_runner.py`：
  1. 将进度回调通过 `loop.call_soon_threadsafe(...)` 转发为异步广播 `agent.status`（更新 `current_step`，不刷盘写 DB 以零开销推送），前端输入栏上方的实时思考提示条会自动展示当前步骤。

### 10.3 Muse VM 工作区文件列表与一键下载
- `app/services/muse_direct_client.py` 新增 `list_workspace_files(agent, subdir: str = "your_files") -> list[dict]`：
  1. 严格校验 `subdir` 仅允许白名单前缀（`""`、`"your_files"`、`"workspace"`、`"output"` 等不含 `..` 与绝对路径的相对路径），防路径穿越。
  2. 通过 `slot="approval"` 调用 `gateway.call_json("fs.list", ...)`（按实测 `muse-cli` 字段解析），返回标准化条目：`{"path", "name", "size", "kind", "is_dir", "modified_at"}`。
- `app/routes/agents.py` 新增管理端接口（Admin JWT）：
  1. `GET /api/agents/{agent_id}/vm-files?subdir=your_files`：列出指定 `muse_direct` 成员 VM 工作区文件清单。
  2. `GET /api/agents/{agent_id}/vm-files/download?path=...`：支持 Header Bearer 或 `?token=`（校验 `admin` 角色），严格校验 `path` 不含 `..` 后调用 `download_vm_file` 返回文件流（带 `Content-Disposition: attachment`）。

### 10.4 手机端外部告警 Webhook + 系统设置 + 在线改密码
- 数据库新增幂等表 `app_settings`（`key TEXT PRIMARY KEY`, `value_json TEXT NOT NULL`, `updated_at DATETIME`），在 `init_db` 自动建表。
- 新增 `app/services/notification_service.py`：
  1. `get_settings(db) -> dict` / `update_settings(db, patch: dict) -> dict`，支持字段：
     - `webhook_url: str`（支持飞书自定义机器人、企微、钉钉、Bark GET/POST 或通用 JSON Webhook）
     - `webhook_type: "auto" | "feishu" | "wecom" | "bark" | "generic"`
     - `webhook_events: list[str]`（默认 `["approval", "proactive_push", "auth_expired"]`）
  2. `notify_webhook(event_type: str, title: str, content: str)`：后台异步发送（`httpx.AsyncClient(timeout=5.0)`），任何异常仅记 warning 日志，**绝不阻塞主业务**。
- 在以下 3 处接入触发：
  1. 产生新的人工审批卡（`approval`）时；
  2. `sync_proactive_pushes_once` 收到 Muse 定时任务主动汇报（`proactive_push`）时；
  3. 捕获 `MuseAuthError` 将 Agent 标记为 `auth_expired` 时。
- 新增 `app/routes/settings.py`（挂载到 `app/main.py`，Admin JWT）：
  1. `GET /api/settings`（返回脱敏后的 `webhook_url` 预览及开关配置）
  2. `PUT /api/settings`（更新配置）
  3. `POST /api/settings/test-webhook`（立即发一条测试通知并返回送达状态）
  4. `POST /api/auth/change-password`（入参 `{"old_password", "new_password"}`，校验旧密码与新密码长度 ≥ 6 后更新 `users.password_hash`）。

### 10.5 频道聊天记录一键导出 Markdown
- `GET /api/channels/{channel_id}/export?format=markdown`（Admin JWT，支持 `?token=` 方便浏览器直下）：
  - 按时间正序导出频道聊天记录为标准 Markdown（包含时间、发送者名称、正文、附件文件名引用；`secret_receipt` 仅输出脱敏摘要），返回 `text/markdown; charset=utf-8` 与 `Content-Disposition: attachment; filename="<slug>.md"`。

---

## 验收交付清单（DeepSeek 完成后回报）
- [ ] 任务卡 #9（VM 原生 5 个灵魂文件读写 + `sync-user-profile`）与任务卡 #10 全部接口实现完成；
- [ ] `pytest -v` 全部通过（覆盖 `before_id` 分页、`vm-files` 路径穿越拦截、`settings/webhook`、`change-password`、`export`）；
- [ ] AST 扫描 `backend/app/**/*.py` 全部函数 ≤ 50 行；
- [ ] 新增代码无任何硬编码密码、Cookie 或明文 Secret 日志。
