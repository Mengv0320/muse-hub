# Subagent B 任务书：交互式 Space 站内沙箱运行 + 灵感卡片 + 长期目标建议

> **目标**：把 Meta Muse 最核心的三大差异化原生体验搬进 Hub：① Space 应用站内安全运行与调试旁聊；② 原生主动灵感卡片（Idea Cards）一键执行；③ 官方长期目标（Goals）编辑、建议采纳与动作流水。
> **严禁修改**：`main.py`、`OverviewView.vue`、`FleetControlDrawer.vue`、`NativeActivityGoalsPane.vue`（主 Agent 集成阶段统一挂载）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/spaces_ideas.py`
全部先核对 `docs/16-muse-api-reverse.md` 契约：
- **交互式 Space 运行与调试**：
  - `render_space_html(agent, slug: str) -> tuple[bytes, str]`：校验 `SPACE_SLUG_PATTERN`，走二进制 `gateway.request("spaces.cvm.render", path_params={"slug": clean}, timeout=30)`；若空或失败则回退 `spaces.export_html`。
  - `get_space_asset(agent, slug: str, subpath: str) -> tuple[bytes, str]`：校验 slug 与 subpath（拒绝 `..`、`\x00`），调 `gateway.request("spaces.cvm.get", path_params={"slug": clean, "*subpath": clean_sub})`。
  - `get_space_debug(agent, slug: str) -> dict`：同一次 `_session` 调 `spaces.debug.summary` + `spaces.debug.log` + `spaces.debug.invocations`（单分区容错），返回可读调试面板数据。
  - `get_space_side_chat(agent, space_id: str)` / `set_space_side_chat(agent, space_id: str, payload: dict)`：调 `spaces.side_chat.get` / `.set`（`path_params={"space_id": clean}`）。
- **原生灵感卡片（Idea Cards）**：
  - `list_idea_cards(agent) -> list[dict]`：调 `api.idea-cards.list`（真机已验证返回 `sections[].cards[]`），展平并归一化 `id`、`section_title`、`title`、`summary`、`prompt`、`layout`。
  - `get_idea_card_detail(agent, card_id: str) -> dict`：调 `api.idea-cards.detail`（`path_params={"ideaCardId": clean}`）。
  - `execute_idea_card(agent, card_id: str) -> dict`：调 `api.idea-cards.execute`（`path_params={"ideaCardId": clean}`）。
- **官方长期目标（Goals）进阶**：
  - `update_goal(agent, goal_id: str, payload: dict) -> dict`：白名单字段（`title`、`status`、`description`、`paused`），调 `goals.update`（`path_params={"id": clean}`）。
  - `decide_goal_suggestion(agent, goal_id: str, suggestion_id: str, decision: str) -> dict`：校验 `decision in {"accept", "dismiss", "reject"}`，调 `goals.suggestions.decide`（`path_params={"goal_id": g, "suggestion_id": s}`）。
  - `list_goal_actions(agent, goal_id: str) -> list[dict]`：调 `activity.goal_actions`（`path_params={"goal_id": g}`），归一化该目标的执行动作流水。

### 2. `backend/app/services/spaces_ideas_service.py` 与 `backend/app/routes/spaces_ideas.py`
路由前缀 `/api`，全挂 `Depends(require_admin)`（`render` 端点同样鉴权或使用短期签名 ticket，绝不裸奔）：
- `GET /api/agents/{agent_id}/spaces/{slug}/render`：**安全红线**：返回 HTML 时必须附加安全头 `Content-Security-Policy: default-src 'self' 'unsafe-inline' data: blob:; frame-ancestors 'self'` 与 `X-Content-Type-Options: nosniff`。
- `GET /api/agents/{agent_id}/spaces/{slug}/debug`
- `GET /api/agents/{agent_id}/spaces/{slug}/side-chat` & `PUT /api/agents/{agent_id}/spaces/{slug}/side-chat`
- `GET /api/fleet/idea-cards?agent_id=...`（并发聚合，单台离线隔离）
- `GET /api/agents/{agent_id}/idea-cards/{card_id}`
- `POST /api/agents/{agent_id}/idea-cards/{card_id}/execute`
- `PATCH /api/agents/{agent_id}/goals/{goal_id}`
- `POST /api/agents/{agent_id}/goals/{goal_id}/suggestions/{suggestion_id}/decision`
- `GET /api/agents/{agent_id}/goals/{goal_id}/actions`

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，移动端友好，禁用 emoji）

1. **`frontend/src/api/spacesIdeas.ts`**：完整 TS 类型与方法。
2. **`frontend/src/components/agents/SpaceRunnerModal.vue`**：
   - 站内安全运行 Space 应用的弹窗（移动端全屏 `h-[100dvh]`）；
   - 通过 `srcdoc` 渲染拉回的 HTML，**硬性安全属性：`sandbox="allow-scripts allow-forms"`（严禁加 `allow-same-origin`！）**；
   - 顶部切换「实时预览 / 调试日志」，带刷新、导出 HTML、关闭按钮。
3. **`frontend/src/components/overview/IdeaCardsStrip.vue`**：
   - 横向可滚动卡片条（挂载到「全局指挥舱」），展示各 Muse 主动生成的灵感任务卡；
   - 支持点卡片看详情、点「立即让 Muse 执行」触发 `execute`（带二次确认防止误耗额度）。
4. **`frontend/src/components/tasks/GoalSuggestionsPane.vue`**：
   - 供「动态」抽屉展开单条 Goal 时使用：支持暂停/恢复/改标题、查看该 Goal 的执行动作流水，以及一键采纳/忽略官方建议。

---

## 三、单测交付物（`backend/tests/test_v17_spaces_ideas.py`）

必须覆盖：
1. `render_space_html` 返回带严格 CSP 响应头，非法 slug 返回 400；
2. `api.idea-cards.list` 按真机 `sections[].cards[]` 嵌套结构正确展平，单台离线不阻断其他 Agent；
3. `idea-cards.execute`、`goals.update`、`goals.suggestions.decide`、`activity.goal_actions` 均通过正确 `path_params` 传参；
4. 非法 `decision` 返回 400；非管理员全部返回 401/403。
