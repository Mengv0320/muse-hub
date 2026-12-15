# Subagent A 任务书：Agent 自主 Pull 只读 API + MCP 工具 + 作用域 JWT 鉴权

> **独占文件**：
> - 修改：`backend/app/core/security.py`、`backend/app/routes/deps.py`、`backend/app/routes/mcp.py`
> - 新增：`backend/app/services/agent_pull_service.py`、`backend/app/routes/agent_pull.py`、`backend/tests/test_v14_agent_pull_api.py`
> - **禁止修改**：`main.py`、`db.py`、`prompting.py`、`runs.py`

---

## 一、作用域 JWT 鉴权（零明文落库 + 随 Token 轮换自动吊销）

1. **`backend/app/core/security.py`** 新增两个函数（每个 ≤ 30 行）：
   - `create_agent_bridge_jwt(agent_id: int, token_hash: str, ttl_days: int = 30) -> str`
     - 使用现有 `settings.jwt_secret` + `JWT_ALGORITHM` 签发，payload：`{"sub": str(agent_id), "scope": "agent_bridge", "th": token_hash[:16], "iat": ..., "exp": ...}`。
   - `decode_agent_bridge_jwt(token: str) -> dict`
     - 解码并校验 `payload.get("scope") == "agent_bridge"`，否则抛 `jwt.InvalidTokenError`。
2. **`backend/app/routes/deps.py`**：
   - 更新 `_agent_from_token(db, token)`：
     - 若 `token.startswith(AGENT_TOKEN_PREFIX)`：走原有 `hash_agent_token` + `verify_agent_token` 逻辑（100% 兼容外部 Agent）；
     - 否则尝试 `decode_agent_bridge_jwt(token)`，取 `agent = db.get(Agent, int(payload["sub"]))`，要求 `agent is not None` 且 `hmac.compare_digest(agent.token_hash[:16], str(payload.get("th") or ""))`，不符一律 `_unauthorized()`。

---

## 二、Pull 查询服务 `backend/app/services/agent_pull_service.py`

所有函数 ≤ 50 行，严格权限隔离与脱敏：

1. `list_channels_for_agent(db: Session, agent: Agent) -> list[dict]`
   - 仅返回 `ChannelMember.agent_id == agent.id` 的频道；
   - 每项包含：`id, slug, name, topic, channel_type, unread_count, active_task_count, last_message_id`；
   - `unread_count` 定义：该频道中 `id > 本 Agent 最后一条发言消息 id`（若未发过言则为最近非 system/非 secret_receipt 消息数，上限 99）的非 `system`、非 `secret_receipt` 消息数。
2. `query_channel_messages(db, agent, channel_id, *, limit=15, before_id=None, since_id=None, unread_only=False, q=None) -> dict`
   - 必须校验 `ChannelMember` 存在，否则抛 `ForbiddenError("你不是该频道成员")`；
   - `limit` 限制 `1..50`；
   - **强制过滤**：排除 `Message.msg_type == "secret_receipt"`；
   - 若 `unread_only=True`：自动计算 `since_id = 本 Agent 在该频道最后一条发言 id`（与显式 `since_id` 取较大值）；
   - 若提供 `q`（非空字符串）：做大小写不敏感子串过滤（`Message.content.ilike(f"%{q.strip()}%")`）；
   - 按时间正序返回 `{"channel_id", "channel_name", "channel_type", "has_more", "messages": [...]}`；
   - 每条消息字段：`id, sender_type, sender_role("owner"|"peer"|"self"|"system"), sender_name, msg_type, content(截断至 2000 字符), created_at, task_id, task_status(若关联任务存在则带实时状态), attachments([{file_id, filename, kind, size}])`。
3. `query_dm_messages(db, agent, *, limit=15, before_id=None, q=None) -> dict`
   - 查找属于该 Agent 的 1v1 私聊频道（`Channel.channel_type == "dm"` 且 `ChannelMember.agent_id == agent.id`）；不存在时返回 `{"channel_id": None, "messages": [], "has_more": False}`；
   - 复用 `query_channel_messages` 过滤与序列化逻辑（绝不跨 Agent 泄露他人 DM）。
4. `query_tasks_for_agent(db, agent, *, channel_id=None, status=None, limit=20) -> list[dict]` & `get_task_for_agent(db, agent, task_id) -> dict`
   - 仅允许查询 `agent` 已加入频道下的任务；跨频道查任务抛 `ForbiddenError`；
   - 返回：`id, channel_id, title, status, priority, progress, assignee_handle, depends_on_task_id, review_mode, current_step, result_summary(限 1500 字), artifacts, updated_at`。
5. `get_media_for_agent(db, agent, file_id: str) -> tuple[Path, dict]`
   - 先用 `media_service.get_file_path(file_id)` 校验文件存在与格式合法；
   - **越权校验**：查询该 Agent 所属频道内是否存在非 `secret_receipt` 消息的 `meta_json` 包含该 `file_id`（解析 `meta.get("attachments")` 精确比对 `att.get("file_id") == file_id`），不存在则抛 `ForbiddenError("无权下载该媒体文件")`。

---

## 三、REST 路由 `backend/app/routes/agent_pull.py` & MCP 工具 `backend/app/routes/mcp.py`

1. `agent_pull.py` 暴露以下路由（全部 `Depends(get_current_agent)`）：
   - `GET /api/agent-bridge/channels`
   - `GET /api/agent-bridge/channels/{channel_id}/messages`（Query: `limit`, `before_id`, `since_id`, `unread_only`, `q`）
   - `GET /api/agent-bridge/dm/messages`（Query: `limit`, `before_id`, `q`）
   - `GET /api/agent-bridge/tasks`（Query: `channel_id`, `status`, `limit`）
   - `GET /api/agent-bridge/tasks/{task_id}`
   - `GET /api/agent-bridge/media/{file_id}`（返回 `FileResponse`，带 `X-Content-Type-Options: nosniff`）
2. `mcp.py` 同步新增 4 个工具并注册进 `TOOL_SCHEMAS` 与 `TOOL_HANDLERS`：
   - `read_channel_messages`（支持 `channel_id, limit, before_id, since_id, unread_only, q`）
   - `read_dm_messages`（支持 `limit, before_id, q`）
   - `list_channel_tasks`（支持 `channel_id, status, limit`）
   - `get_task_detail`（支持 `task_id`）

---

## 四、单测 `backend/tests/test_v14_agent_pull_api.py`

至少覆盖以下用例并全部绿过：
1. 作用域 JWT 认证成功；当 Agent 旋转/修改 `token_hash` 后旧 JWT 立即 401；
2. 非频道成员调用 `channels/{id}/messages` 与 `tasks/{id}` 返回 403；
3. `secret_receipt` 阅后即焚消息在群聊和 DM 查询中被严格过滤；
4. `unread_only=true` 仅返回 Agent 上次发言后的增量消息，且关联任务附带实时 `task_status`（如 `done`）；
5. `q` 关键词搜索、分页 `before_id` 生效；
6. `dm/messages` 仅返回当前 Agent 与主人的私聊，隔离其他 Agent 的私聊；
7. `media/{file_id}`：同频道附件 200 返回真实字节，他频道附件 403 拒绝；
8. `/mcp` 调用 `read_channel_messages` 与 `list_channel_tasks` 返回结构化结果。
