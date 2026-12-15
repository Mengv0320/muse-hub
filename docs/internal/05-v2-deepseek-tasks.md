# Muse Hub v2 后端开发任务卡（派发给 DeepSeek）

> **总指挥**：Antigravity（架构 / 审计 / 前端 v2 组件精修 / 老母鸡上线）  
> **执行人**：DeepSeek（完成下列任务卡 #5、#6、#7、#8 后提交总指挥审计）  
> **基准仓库**：`.\backend`（当前 73/73 `pytest` 已通过，所有函数 ≤ 50 行）

---

## 零、强约束（审计必查，违背即打回）
1. **单函数 ≤ 50 行**（按 AST 起止行统计），严禁写超长巨型函数；禁止修改前端 `frontend/`。
2. **统一响应信封**：成功一律 `{"data": ...}`，失败走 `AppError` / HTTPException 返回 `{"detail": "..."}`。
3. **无损迁移**：老母鸡 `muse.db` 已有线上数据，新增列必须在 `app/core/db.py` `init_db()` 中做幂等 `ALTER TABLE` 兼容迁移，严禁删表重建。
4. **安全红线**：`secret-dispatch` 的密码/验证码**严禁**写入数据库任意字段、日志或返回给非目标 Agent；媒体上传必须校验大小、白名单扩展名并使用 UUID 文件名防路径穿越。
5. **测试验收**：每张任务卡补齐对应 `tests/test_task05_*.py` ~ `tests/test_task07_*.py`，最终全量 `backend/.venv/Scripts/pytest.exe -v` 全部通过（且 73 个旧测试零回归）。

---

## 任务卡 #5：防抢话路由 + Meta 原生选择卡 + 主动推送回传

### 5.1 群聊防抢话路由（`app/services/router_service.py`）
- **现状痛点**：普通群聊消息不带 `@` 时，`MAX_AUTO_TARGETS=2` 会同时唤醒 2 个 Agent 抢答，导致未接任务的 Agent 也出来接话。
- **改动要求**：
  1. 仅当 `dispatch_mode == "discuss"` 或内容含 `/discuss` 时才走多目标（最多 2 个）；
  2. 普通 `chat` 且无显式 `@` 时，**严格只选 1 个目标**，按以下优先级择优：
     - ① 消息文本中直接包含某在线成员的 `handle` 或 `display_name`（忽略大小写，按匹配长度降序）；
     - ② 当前频道最近 15 分钟内存在 `pending` / `running` / `waiting_human` 任务的 `assignee_agent_id`；
     - ③ 当前频道最近 10 分钟内最后一条 `sender_type == "agent"` 消息的发言者；
     - ④ 以上皆无则轮询兜底选 **1** 个。

### 5.2 消息结构化元数据（`messages.meta_json` & `agents.last_seen_seq`）
- `app/models/message.py` 增加 `meta_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)`；`MessageOut` 增加 `meta: dict[str, Any] = Field(default_factory=dict)`（反序列化 `meta_json`）。
- `app/models/agent.py` 增加 `last_seen_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)`。
- 在 `app/core/db.py` `init_db()` 增加幂等列检查与 `ALTER TABLE` 迁移。
- `meta` 统一约定以下可选键：
  - `choices`: `[{"id": "widget_id", "options": ["选项A", "选项B"], "selected": null}]`
  - `attachments`: `[{"file_id": "...", "url": "/api/media/...", "filename": "...", "mime": "image/png", "kind": "image", "size": 1234}]`
  - `secret_receipt`: `{"target_agent_id": 2, "target_handle": "muse1", "label": "邮箱登录", "masked_account": "dem***@example.com"}`

### 5.3 Meta 原生选择卡与主动推送（`muse_direct_client.py` / `muse_direct_runner.py` / `routes/channels.py`）
1. `muse_direct_client.py` 新增 `send_message_rich(agent, text, session_id=None, timeout=120.0) -> dict`（保留旧 `send_message` 包装以兼容旧测试）：
   - 解析回复事件时优先调用 `muse_cli.bridge.to_message(ev)`，自动剔除 `[[hatch_widget:...]]` 占位符，返回 `{"text": str, "choices": list[dict], "files": list[dict], "seq": int}`。
2. `muse_direct_runner.py`：
   - 写回复消息时将 `choices` 与下载后的 `attachments` 写入 `Message.meta_json`，并更新 `agent.last_seen_seq = max(agent.last_seen_seq, seq)`；
   - 新增 `sync_proactive_pushes_once()` 并挂入 `_approval_loop`（复用温热 `slot="approval"` 通道）：
     - 首次 `agent.last_seen_seq == 0` 时仅将 `last_seen_seq` 对齐到当前最新 `seq`（**严禁重放历史旧消息**）；
     - 后续发现 `seq > agent.last_seen_seq` 且 `to_message(ev)["push"] == True` 且 `final == True` 的事件（如定时吃药提醒、后台任务完成通知），自动写入该 Agent 所在的 `#general`（或 DM）并广播 `message.created`！
3. 新增接口 `POST /api/messages/{message_id}/choose`（Admin JWT）：
   - 入参：`{"widget_id": str | None, "option": str}`；
   - 校验消息存在且 `meta.choices` 含该选项，将对应 widget 的 `selected` 更新为 `option` 并广播 `message.updated`（含更新后的 `MessageOut`）；
   - 自动在同频道生成一条指向原 `message.sender_id` 的定向回复消息（内容为 `@{handle} {option}`，**只触发这 1 个 Agent**）。

---

## 任务卡 #6：双向图片 / 文件传输（`routes/media.py` + VM 同步）

### 6.1 站内媒体上传与受控读取（新建 `app/routes/media.py` 并注册到 `app/main.py`）
- 存储目录：`Path(settings.db_path).parent / "uploads"`（容器内即 `/app/data/uploads`，自动持久卷）。
- `POST /api/media/upload`（Admin JWT，`multipart/form-data`，字段名 `file`）：
  - 大小上限 **10 MB**（超限返回 413）；
  - 允许扩展名：`png, jpg, jpeg, webp, gif, pdf, txt, md`（不支持返回 400）；
  - 生成安全文件 ID `{uuid4().hex}.{ext}` 保存，返回 `{"data": {"file_id", "url": "/api/media/{file_id}", "filename", "mime", "kind": "image"|"file", "size"}}`。
- `GET /api/media/{file_id}`：
  - 鉴权：支持 `Authorization: Bearer <jwt>` 或查询参数 `?token=<jwt>`（供前端 `<img>` 标签加载）；
  - 严格正则校验 `file_id`（`^[a-f0-9]{32}\.[a-z0-9]{2,5}$`），防止任何路径穿越，返回 `FileResponse`。
- 记得在 `backend/requirements.txt` 补上 `python-multipart==0.0.20`（FastAPI `UploadFile` 必需！）。

### 6.2 人发图给 Muse & Muse 截图回群
1. `MessageCreate`（`app/schemas/message.py`）新增 `attachment_ids: list[str] = Field(default_factory=list, max_length=6)`；
   - 发消息时校验 `attachment_ids` 对应的文件存在，写入 `Message.meta_json["attachments"]`；
   - `muse_direct_client.py` 新增 `download_vm_file(agent, ref) -> bytes`（直接调用 `gateway.download_file(ref, timeout=60)`，复用温热连接）和 `upload_file_to_vm(agent, local_path, remote_name) -> str | None`（优先尝试 `gateway.call_json("fs.write", ...)`，若失败则降级在 prompt 中附带 `{settings.public_base_url}/api/media/{file_id}?token=...` 短期只读链接，保证永不中断主流程！）。
2. 当 `muse_direct_runner` 收到 Meta 返回的 `files`（`sandbox://...` 或 `/media/raw/...`）时：
   - 调用 `download_vm_file` 下载（单文件 ≤ 10 MB），落盘到 `uploads/` 生成 `file_id`，挂进回复消息的 `meta.attachments`，前端即可在气泡里直接渲染 Muse 截的图！

---

## 任务卡 #7：🔒 安全凭证投递（阅后即焚）+ 实用运维接口

### 7.1 阅后即焚安全凭证投递（`POST /api/channels/{channel_id}/secret-dispatch`）
- 鉴权：仅 Admin JWT；入参 Schema：
  - `target_agent_id: int`（必填，必须是该频道成员或有效智能体）
  - `label: str`（2~64 字，如 `"邮箱登录凭证"` / `"验证码"`）
  - `account: str | None = None`（可选，如邮箱/用户名）
  - `secret: str`（1~2000 字，必填，密码/验证码/Token）
  - `note: str | None = None`（可选使用说明）
- 执行逻辑：
  1. 对 `account` 做安全脱敏（如 `user123456@example.com` → `use***@example.com`，普通账号保留首 2 尾 2）；
  2. 在频道内持久化一条 `msg_type="secret_receipt"` 消息，正文仅写脱敏提示（如 `🔒 已向 @muse1 加密投递「邮箱登录凭证」（账号：use***@example.com · 密文阅后即焚）`），`meta_json` 仅存 `secret_receipt`（**严禁包含 `secret` 明文**），广播 `message.created`；
  3. **定向投递（绝不经过 `messages` 落盘，绝不广播给其他 Agent）**：
     - 若目标为 `muse_direct`：后台 `asyncio.create_task` 直接调用 `muse_direct_client.send_message_rich` 将凭证仅发给该目标 VM（回复后按正常消息写入频道并同步状态）；
     - 若目标为 `external_*`：写入进程内一次性内存队列 `_EPHEMERAL_SECRETS[agent_id]`（TTL 120s），`/api/agent-bridge/poll` 返回一次后立即 `pop` 销毁。

### 7.2 实用运维补全（解决 5~6 号日常管理痛点）
1. `DELETE /api/channels/{channel_id}`（Admin JWT）：删除自定义群聊（`slug == "general"` 返回 409 禁止删除），级联清理该频道消息与成员关系。
2. `POST /api/channels/{channel_id}/clear-messages`（Admin JWT，可选 `{"keep_pinned_context": true}`）：清空频道测试聊天记录并广播 `channel.cleared`，保留成员与长期规则。
3. `GET /api/agents/{agent_id}/prompt-preview`（Admin JWT，可选 `?channel_id=1`）：返回该成员下一条发给 Meta Muse 时实际拼装的完整提示词文本（`{"data": {"agent_id": ..., "prompt": "..."}}`），方便主人直观检查人设是否生效。

---

## 任务卡 #8：队列自愈 + 真正打断生成 + 频道独立会话隔离 + 单群防打扰

### 8.1 真正打断正在生成的 Muse（`chat.cancel`）
1. `muse_direct_client.py` 新增 `cancel_chat(agent, session_id: str | None = None) -> dict`：调用 Meta 原生 `chat.cancel`（`body={"session_id": session_id}` 或 `{}`）中止当前 VM 生成轮次。
2. 新增接口 `POST /api/channels/{channel_id}/stop-generating`（Admin JWT，可选 `{"agent_id": int | None}`）：
   - 取消该频道当前所有 `queued` runs；
   - 对当前 `running` 的 `muse_direct` runs 调用 `cancel_chat` 并将 run 标 `cancelled`、将对应 Agent 重置为 `idle`（`current_step="已手动停止"`），广播 `agent.status` 与 `agent.run`。

### 8.2 重启孤儿 Run 自愈 + 瞬断退避重试 + 失败反馈
1. `app/services/bootstrap.py` 新增 `recover_orphaned_runs(db)` 并在 `app/main.py` `lifespan` 启动时调用：把服务重启遗留的 `AgentRun.status == "running"` 标记为 `failed`（`error_detail="server_restarted"`），并把卡在 `working`/`thinking` 的 Agent 恢复为 `idle`（防止重启后一直卡「正在思考」）。
2. `muse_direct_runner.py`：
   - 发生瞬断（`TimeoutError` / `OSError` / HTTP 502/503，不含 `MuseAuthError`）时退避 `1.5s` 自动重试 **1 次**；
   - 仍失败时在目标频道写一条 `msg_type="system"` 中文提示（含 `meta={"retry_message_id": trigger.id, "failed_agent_id": agent.id}`），并支持 `POST /api/channels/{channel_id}/messages/{message_id}/retry`（Admin JWT，可选 `agent_id`）一键重试；
   - 支持 `DELETE /api/messages/{message_id}`（Admin JWT）删除单条错误或冗余消息并广播 `message.deleted`。

### 8.3 频道 × 成员独立 Meta 会话隔离 & 单群 `auto_reply` 开关
1. `channel_members` 表增加幂等列 `meta_session_id TEXT NULL`（`init_db` 自动 `ALTER TABLE`）；
   - `muse_direct_runner` 发消息前：若 `channel.channel_type == "dm"` 或自定义群聊（非 `#general`）且 `channel_member.meta_session_id` 为空，自动调用 `muse_direct_client.create_session(agent, title=channel.name)` 创建独立 Meta 会话并回写 `channel_member.meta_session_id`（创建失败则优雅降级为 `agent.muse_session_id` 或主会话，绝不阻塞主流程），彻底解决群聊与私聊在 Meta 侧串味！
2. 新增 `PATCH /api/channels/{channel_id}/members/{agent_id}`（Admin JWT，body `{"auto_reply": bool}`）：支持单独开关某成员在某群的自动接话（关掉后仅显式 `@` 才响应）。
3. `send_message_rich` 与 `sync_proactive_pushes_once` 同时透传 `muse_cli.bridge.to_message(ev)` 的 `card` 字段（如链接卡、浏览器任务卡）写入 `meta.card`，以及 `GET /api/channels/{channel_id}/messages` 支持可选 `after_id: int` 参数，供前端 WS 重连时自动增量补拉漏掉的消息。

---

## 任务卡 #9：Meta VM 原生灵魂文件读写（`SOUL.md` / `IDENTITY.md` / `AGENTS.md` / `USER.md` / `MEMORY.md`）

> 实测 Meta Muse VM 根目录存在 5 个可写原生人格/记忆文件：`IDENTITY.md`、`SOUL.md`、`AGENTS.md`、`USER.md`、`MEMORY.md`（通过 `muse-cli` 的 `fs.raw` `GET /fs/raw/{*path}` 读取，通过 `fs.write` 写入）。

### 9.1 `muse_direct_client.py` 原生工作区文件读写
- 仅允许白名单文件名：`WORKSPACE_PERSONA_FILES = ("IDENTITY.md", "SOUL.md", "AGENTS.md", "USER.md", "MEMORY.md")`（严格防路径穿越）。
- `read_workspace_file(agent, filename: str) -> str`：校验白名单后通过 `slot="approval"` 调用 `gateway.request("fs.raw", path_params={"*path": filename}, timeout=15)`，解码为 UTF-8 字符串返回。
- `write_workspace_file(agent, filename: str, content: str) -> dict`：校验白名单与长度（≤ 50,000 字符）后调用 `gateway.call_json("fs.write", body={"path": filename, "content": content}, timeout=15)`（注意先兼容 Meta `fs.write` 字段，若需 `offset`/`create` 可按接口返回适配）。

### 9.2 管理端接口（`app/routes/agents.py`，Admin JWT）
1. `GET /api/agents/{agent_id}/workspace-files`：并发读取该 `muse_direct` 成员的 5 个原生文件，返回 `{"data": {"agent_id": ..., "files": {"IDENTITY.md": "...", "SOUL.md": "...", ...}}}`。
2. `PUT /api/agents/{agent_id}/workspace-files`：入参 `{"files": {"SOUL.md": "...", "IDENTITY.md": "...", ...}}`，校验全部 key 均在白名单内，逐个写入目标 Muse VM；若同时包含 `SOUL.md` 或 `IDENTITY.md`，顺带把精炼摘要同步回本地 `agent.system_prompt` 以便列表展示。
3. `POST /api/agents/sync-user-profile`：入参 `{"content": "<USER.md 全文>"}`，并发写入所有已登录的 `muse_direct` 成员 VM 的 `USER.md`，返回 `{"data": {"synced_agent_ids": [...], "failed": [...]}}`。

---

## 验收交付清单（DeepSeek 完成后逐项回报）
- [ ] 新增依赖 `python-multipart` 已写入 `backend/requirements.txt` 并在 `.venv` 安装验证；
- [ ] `pytest -v` 全部通过（旧 73 项 + 新增 v2 测试 ≥ 22 项，0 失败）；
- [ ] AST 扫描 `backend/app/**/*.py` 全部函数 ≤ 50 行；
- [ ] 无任何 `secret` 明文落库或打入日志。
