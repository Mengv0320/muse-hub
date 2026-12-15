# Subagent D 任务书：全军团模型/技能/连接器/邮箱验证码/出口防火墙/Spaces 统一总控

> **独占文件**（严禁改动 `main.py` / `AgentDirectoryView.vue` / `OverviewView.vue`）：
> - 新增后端：`backend/app/services/muse_direct/fleet_control.py`、`backend/app/services/fleet_control_service.py`、`backend/app/routes/fleet_control.py`、`backend/tests/test_v15_fleet_control.py`
> - 新增前端：`frontend/src/api/fleetControl.ts`、`frontend/src/components/agents/FleetControlDrawer.vue`、`frontend/src/components/agents/FleetEmailInboxModal.vue`

---

## 一、底层 Gateway 适配 `backend/app/services/muse_direct/fleet_control.py`

全部函数 ≤ 50 行，均基于实测官方 `ROUTES` 协议：

1. **模型控制**：
   - `get_model(agent) -> dict`：`gateway.call_json("model.get", body={}, timeout=15)`
   - `set_model(agent, model: str) -> dict`：`gateway.call_json("model.set", body={"model": model}, timeout=15)`
2. **技能（Skills）与连接器（Connectors）**：
   - `list_skills(agent) -> list[dict]`：`gateway.call_json("skills.list", timeout=15)`
   - `set_skill_disabled(agent, skill_id: str, disabled: bool) -> dict`：`gateway.call_json("skills.set_disabled", body={"skill_id": skill_id, "disabled": disabled}, timeout=15)`
   - `list_connectors(agent) -> list[dict]`：`gateway.call_json("connectors.list", timeout=15)`
   - `reconnect_connector(agent, connector_id: str, account_id: str | None = None) -> dict`：按 `account_id` 选择 `connectors.accounts_reconnect` 或 `connectors.reconnect`
3. **专属邮箱收件箱（Email）**：
   - `get_email_inbox(agent, cursor: str | None = None) -> dict`：读取 `email.mailbox.get` + `email.threads.list`
   - `get_email_thread(agent, thread_id: str) -> list[dict]`：读取 `email.threads.get`
4. **出口防火墙与审批审计（Egress Permissions & History）**：
   - `get_egress_overview(agent) -> dict`：读取 `egress.permissions` + `egress.approval.history`（任一失败单字段降级）
   - `update_egress_hitl(agent, payload: dict) -> dict`：`gateway.call_json("egress.permissions.hitl", body=payload, timeout=15)`
5. **Spaces 空间列表与导出**：
   - `list_spaces(agent) -> list[dict]`：`gateway.call_json("spaces.list", timeout=15)`
   - `export_space_html(agent, slug: str) -> bytes`：校验 `slug` 匹配 `^[A-Za-z0-9_-]{1,120}$`，调用 `gateway.request("spaces.export_html", path_params={"slug": slug}, timeout=30)`

---

## 二、业务服务 `backend/app/services/fleet_control_service.py` & 路由 `backend/app/routes/fleet_control.py`

全部路由挂 `Depends(require_admin)`：

- `GET /api/agents/{agent_id}/control-overview`（并发汇总该 Agent 的 `model`、`skills`、`connectors`、`egress`、`spaces`，单项失败返回 `error` 字段绝不整页 500）
- `POST /api/agents/{agent_id}/model`（Body: `{"model": "..."}`）
- `POST /api/agents/{agent_id}/skills/{skill_id}`（Body: `{"disabled": true/false}`）
- `POST /api/agents/{agent_id}/connectors/{connector_id}/reconnect`（Body: `{"account_id": null}`）
- `PATCH /api/agents/{agent_id}/egress-hitl`（透传白名单字段更新 HITL 开关）
- `GET /api/agents/{agent_id}/spaces/{slug}/export`（返回 HTML 下载响应，带安全头 `Content-Security-Policy: sandbox`）
- `GET /api/fleet/emails`（并发聚合所有已登录直连 Muse 的专属邮箱地址与最新邮件主题列表，方便秒查验证码！）
- `GET /api/agents/{agent_id}/emails/threads/{thread_id}`（查看单封邮件线程正文）

---

## 三、前端组件

1. **`frontend/src/api/fleetControl.ts`**：完整 TS 类型与 API 封装。
2. **`frontend/src/components/agents/FleetControlDrawer.vue`**（≤ 280 行）：
   - 右侧滑出抽屉（适配桌面+手机），5 个轻量分区 Tab：「模型」「技能」「连接器」「安全审计」「Spaces」；
   - 支持直接切换模型、一键开关技能、重连掉线连接器、查看出口审批历史、一键导出 Space HTML。
3. **`frontend/src/components/agents/FleetEmailInboxModal.vue`**（≤ 220 行）：
   - 全军团统一邮箱收件箱弹窗：左侧列出所有 Muse 专属邮箱 + 最新邮件列表，右侧展开邮件详情，并自动高亮提取 4~8 位数字验证码支持一键复制！

---

## 四、单测 `backend/tests/test_v15_fleet_control.py`

覆盖：`control-overview` 单项异常隔离、`model.set`、`skills.set_disabled`、`connectors.reconnect`、`spaces/export` 非法 slug 拦截（400/422）与 `CSP: sandbox` 头校验、`fleet/emails` 并发聚合与管理员鉴权。
