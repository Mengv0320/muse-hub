# Subagent C 任务书：旁聊精准剪枝 + 官方活动时间线 + 子 Agent 状态 + Goals 目标纳管

> **独占文件**（严禁改动 `main.py` / `RightDrawer.vue` / `channels.py`）：
> - 新增后端：`backend/app/services/muse_direct/session_activity.py`、`backend/app/services/native_ops_service.py`、`backend/app/routes/native_ops.py`、`backend/tests/test_v15_sidechat_activity_goals.py`
> - 新增前端：`frontend/src/api/nativeOps.ts`、`frontend/src/components/tasks/NativeActivityGoalsPane.vue`

---

## 一、底层 Gateway 适配 `backend/app/services/muse_direct/session_activity.py`

全部参数经真机与 `muse_cli/cli.py` 实测确认（所有函数 ≤ 50 行）：

1. **旁聊生命周期与剪枝**：
   - `delete_chat_turn(agent, message_id: str, session_id: str | None = None) -> dict`
     - `body = {"message_id": message_id}`（若有 `session_id` 附带），调 `gateway.call_json("chat.delete_turn", body=body, timeout=15)`。
   - `session_op(agent, kind: Literal["archive", "unarchive", "delete", "pin", "unpin"], session_id: str) -> dict`
     - `body = {"method": f"/api/session/{kind}", "session_id": session_id}`，调 `gateway.call_json(f"session.{kind}", body=body, timeout=15)`。
   - `rename_session(agent, session_id: str, title: str) -> dict`
     - `gateway.call_json("session.rename", body={"session_id": session_id, "title": title[:80]}, timeout=15)`。
   - `search_native_chat(agent, query: str, limit: int = 20) -> dict`
     - `gateway.call_json("chat.search", query={"q": query, "limit": limit}, timeout=15)`。
2. **官方活动流 + 子 Agent + 目标（Goals）**：
   - `list_activity(agent, limit: int = 30) -> list[dict]`
     - 调 `gateway.call_json("activity.list", timeout=15)`，归一化每项为 `{"id", "title", "summary", "status", "timestamp", "goal_id"}`。
   - `list_subagents(agent) -> dict`
     - 并发/顺序读 `subagents.list` 与 `subagents.status`（任一不支持则降级空列表），返回 `{"items": [...], "status": {...}}`。
   - `list_goals(agent) -> list[dict]` & `delete_goal(agent, goal_id: str) -> dict`
     - 调 `goals.list` 归一化为 `[{"id", "title", "subtitle", "status", "schedule", "updated_at"}]`；
     - 调 `goals.delete`（`path_params={"id": goal_id}`）删除残留僵尸目标！

---

## 二、业务服务 `backend/app/services/native_ops_service.py` & 路由 `backend/app/routes/native_ops.py`

全部路由挂 `Depends(require_admin)`：

- `POST /api/agents/{agent_id}/meta-sessions/{session_id}/archive`（支持 `archive` / `unarchive` / `delete`）
- `PATCH /api/agents/{agent_id}/meta-sessions/{session_id}`（Body: `{"title": "..."}` 重命名旁聊）
- `POST /api/agents/{agent_id}/meta-sessions/delete-turn`（Body: `{"message_id": "...", "session_id": "..."}` 精准剪掉跑偏的一轮对话）
- `POST /api/channels/{channel_id}/agents/{agent_id}/reset-side-chat`（归档旧旁聊 + 置空 `ChannelMember.meta_session_id`，下次发言自动开一条干净新旁聊，彻底清除上下文污染！）
- `GET /api/agents/{agent_id}/native-activity?limit=30`（返回 `{"activity": [...], "subagents": {...}}`）
- `GET /api/agents/{agent_id}/native-goals`
- `DELETE /api/agents/{agent_id}/native-goals/{goal_id}`

---

## 三、前端组件

1. **`frontend/src/api/nativeOps.ts`**：完整封装上述接口。
2. **`frontend/src/components/tasks/NativeActivityGoalsPane.vue`**（≤ 250 行）：
   - Props：`agents: AgentOut[]`、`channelId: number | null`；Emits：`toast`；
   - 顶部支持切换直连 Muse；
   - 分两个清晰区段：
     1. **官方目标（Goals）**：展示每个 Goal 标题/摘要/状态，支持一键删除（带二次确认，专治“定时任务删了但 Goal 还在提醒”）；
     2. **官方实时活动流 & 子 Agent**：展示右侧同款官方活动日志时间线 + 活跃子 Agent 徽章 +「重置本群旁聊上下文」快捷按钮。

---

## 四、单测 `backend/tests/test_v15_sidechat_activity_goals.py`

覆盖：旁聊 archive/rename/delete-turn 参数透传、`reset-side-chat` 归档并清空 `ChannelMember.meta_session_id`、`native-activity` 归一化及 `subagents` 降级、`native-goals` 列表与删除鉴权。
