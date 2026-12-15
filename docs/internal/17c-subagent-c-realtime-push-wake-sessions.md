# Subagent C 任务书：Noise 实时推送中枢 + 休眠 VM 自动唤醒 + 云端会话全管理

> **目标**：把 Hub 从“定时轮询 + 502 干报错”升级为原生级别的实时响应：① 接入 `stream:subscription` 实时推送；② 接入控制面 `/api/hatch/vm/wake` 休眠秒唤醒；③ 还原原生 Muse 云端会话管理与消息轻戳/撤回/表情反应。
> **严禁修改**：`main.py`、`VmScreenModal.vue`、`FleetControlDrawer.vue`、`MessageActionBar.vue`（主 Agent 集成阶段统一挂载）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/realtime_sessions.py`
全部对照 `docs/16-muse-api-reverse.md` 第一章与第四章契约：
- **休眠 VM 唤醒（控制面）**：
  - `wake_agent_vm(agent, retry_count: int = 0) -> dict`：复用控制面认证链（cookie → `/api/check` + `/api/session` 拿 `vm_id` 与 `access_token`），调用 `POST https://muse.ai/api/hatch/vm/wake`（`{"vm_id": vm_id, "retry_count": retry_count}`），返回 `{vm_id, status, awake, retryable, detail}`，不泄露 cookie/token。
- **云端会话全生命周期管理**：
  - `list_cloud_sessions(agent) -> list[dict]`：调 `sessions.list`（真机已验证返回 `sessions: [{id, title, channel, pinned, archived, is_primary, is_thread, created_at_ms, updated_at_ms}]`），统一归一化。
  - `manage_cloud_session(agent, session_id: str, action: str, title: str | None = None) -> dict`：仅允许动作白名单 `{"pin", "unpin", "archive", "unarchive", "delete", "rename"}`，分别映射到 `session.pin` / `session.unpin` / `session.archive` / `session.unarchive` / `session.delete` / `session.rename`。
- **原生聊天交互增强**：
  - `poke_cloud_session(agent, session_id: str | None = None) -> dict`：调 `chat.poke` 轻戳唤醒卡住的对话。
  - `toggle_native_reaction(agent, message_id: str, emoji: str) -> dict`：校验 `emoji` 长度 ≤ 16 字符，调 `reactions.toggle`。
- **Noise 实时订阅快照/事件流桥接**：
  - `poll_subscription_events(agent, topic: str, max_events: int = 20, max_seconds: float = 12.0) -> list[dict]`：仅允许白名单主题 `{"activity": "activity.subscribe", "computer": "computer.subscribe", "fs": "fs.subscribe", "tasks": "tasks.subscribe"}`；使用 `gateway.subscribe(...)` 并严格强制 `max_seconds` 超时与 `max_events` 上限（防止僵尸连接泄漏），返回结构化事件列表供 Hub SSE/WS 转发。

### 2. `backend/app/services/realtime_sessions_service.py` 与 `backend/app/routes/realtime_sessions.py`
路由前缀 `/api`，全挂 `Depends(require_admin)`，内置单 Agent 实时流并发信号量（每 Agent 最多 2 条并发订阅，超限返回 429 保护 Noise 隧道）：
- `POST /api/agents/{agent_id}/vm/wake`：手动或自动唤醒休眠 VM。
- `GET /api/agents/{agent_id}/cloud-sessions`：列出该 Muse 云端全部原生会话。
- `POST /api/agents/{agent_id}/cloud-sessions/{session_id}/action`：置顶 / 取消置顶 / 归档 / 取消归档 / 重命名 / 删除（写审计日志）。
- `POST /api/agents/{agent_id}/cloud-sessions/poke`：轻戳催促当前会话。
- `POST /api/agents/{agent_id}/native-reactions`：原生表情反应切换。
- `GET /api/agents/{agent_id}/realtime-stream?topic=activity|computer|fs|tasks`：返回 SSE (`text/event-stream`) 实时推送流（最长 25 秒自动收尾由前端按需重连，确保无泄漏）。

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，移动端友好，禁用 emoji）

1. **`frontend/src/api/realtimeSessions.ts`**：完整 TS 类型、API 方法与带自动退避/卸载清理的 SSE 订阅工具函数 `openAgentRealtimeStream`。
2. **`frontend/src/components/agents/CloudSessionsModal.vue`**：
   - 云端原生会话管理弹窗（移动端全屏 `h-[100dvh] sm:h-[82vh]`）；
   - 按「全部 / 置顶 / 已归档」筛选，显示每条会话所属渠道（主对话 / WhatsApp / 旁聊线程）、时间与状态；
   - 支持一键「置顶」「归档/还原」「重命名」「轻戳唤醒」「删除（二次确认）」；
   - 顶部附带「唤醒休眠 VM」按钮（显示唤醒耗时与状态），以及实时事件指示灯。

---

## 三、单测交付物（`backend/tests/test_v17_realtime_sessions.py`）

必须覆盖：
1. `sessions.list` 按真机 `sessions[]` 结构解析，`manage_cloud_session` 拦截非法 action 返回 400；
2. `wake_agent_vm` 正常返回唤醒状态且响应中绝不含 `access_token` 或 `cookie`；
3. `poll_subscription_events` 拦截白名单外的 topic 返回 400，且在达到 `max_events` 时准时停止；
4. 并发订阅信号量超限时返回 429；
5. 非管理员访问全部返回 401/403。
