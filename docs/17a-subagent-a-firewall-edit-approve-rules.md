# Subagent A 任务书：原生防火墙全形态（审批改稿放行、域名白名单、协议开关、授权资产清单）

> **目标**：完整还原原生 Meta Muse 的 `sentinel` 出口防火墙体验：被拦消息可当场改稿放行、一键把 Muse Hub 域名加进出口白名单、控制 SSH/SMTP 协议直连、按分类审计全量授权资产。
> **严禁修改**：`main.py`、`FleetControlDrawer.vue`、`ApprovalCenterView.vue`（主 Agent 集成阶段统一挂载）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/firewall_native.py`
全部先核对 `docs/16-muse-api-reverse.md` 的 `egress`（`svc:sentinel`）与 `permissions` 路由：
- `get_approval_editable_message(agent, approval_id: str) -> dict`：调 `egress.approval.editable_message`（`path_params={"approval_id": clean}`），返回可编辑消息的 `subject` / `body` / `recipients` / `editable` 状态。
- `edit_and_approve_message(agent, approval_id: str, edits: dict, approve: bool = True) -> dict`：先调 `egress.approval.edit_message`（`path_params={"approval_id": clean}`，`body=edits`），若 `approve=True` 则紧接着在同一次 `_session` 中调 `egress.approval.decide`（`path_params={"approval_id": clean}`，`body={"decision": "approve"}`）完成「改稿即放行」。
- `get_permissions_inventory(agent) -> dict`：调 `permissions.inventory`（真机已验证返回 `sections: [{category, item_count, permission_count, entries}]`），归一化返回各分类授权清单。
- `get_network_and_protocol_rules(agent) -> dict`：同一次 `_session` 调 `egress.permissions` + `permissions.settings`，归一化返回：
  - 当前 `network_rules`（放行域名/主机规则列表）；
  - `protocols`（真机已返回 `ssh` / `email_smtp` 等协议开关，`key`/`title`/`description`/`ports`/`mode`/`mode_options`）；
  - `tproxy_mode` / `mitm_mode` / `sni_rejection_mode` 只读状态。
- `update_network_rules(agent, rules: list[dict]) -> dict`：严格校验每条规则的 host（仅合法域名或 IP，可选端口，禁止空值/换行/控制字符），调 `egress.permissions.network_rules`（`PATCH /permissions/network-rules`）。
- `allow_hub_host_rule(agent, public_base_url: str) -> dict`：从 Hub 配置 `settings.public_base_url` 解析出 host（拒绝空配置或非法 URL），增量并入当前 `network_rules` 并调 `egress.permissions.network_rules`——实现**一键把 Muse Hub 加进出口白名单**，解决 `hubctl.py` 回连弹窗问题。
- `update_protocol_mode(agent, protocol_key: str, mode: str) -> dict`：先读 `permissions.settings` 确认该 `protocol_key` 存在且 `mode` 在其 `mode_options` 白名单内（如 `deny` / `ask`），再调 `permissions.settings.update`。
- `update_connector_policy(agent, connector: str, policy: dict)` / `reset_connector_policy(agent, connector: str)`：分别调 `egress.permissions.connector` 与 `egress.permissions.connector.reset`（`path_params={"connector": clean}`）。

### 2. `backend/app/services/firewall_native_service.py` 与 `backend/app/routes/firewall_native.py`
路由前缀 `/api`，全挂 `Depends(require_admin)`，同步网关调用统一 `asyncio.to_thread`，所有写操作写审计日志：
- `GET /api/agents/{agent_id}/approvals/{approval_id}/editable`
- `POST /api/agents/{agent_id}/approvals/{approval_id}/edit-decide`
- `GET /api/agents/{agent_id}/firewall/overview`（聚合 `inventory` + `network_rules` + `protocols`）
- `PATCH /api/agents/{agent_id}/firewall/network-rules`
- `POST /api/agents/{agent_id}/firewall/allow-hub`
- `PATCH /api/agents/{agent_id}/firewall/protocols/{protocol_key}`
- `DELETE /api/agents/{agent_id}/firewall/connectors/{connector}`

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，移动端友好，禁用 emoji）

1. **`frontend/src/api/firewallNative.ts`**：完整 TS 类型与 API 封装。
2. **`frontend/src/components/agents/FirewallRulesPane.vue`**：
   - 挂载在「全军团总控 → 安全审计」下方；
   - 三块清晰卡片：
     - **网络出口规则**：顶部醒目「一键放行本 Hub 地址」按钮 + 自定义域名白名单增删；
     - **直连协议开关**：展示 SSH / SMTP 等端口与 `拒绝 / 询问` 分段切换（带二次确认）；
     - **全量授权资产清单**：按类别折叠展示 `permissions.inventory`。
3. **`frontend/src/components/tasks/ApprovalEditModal.vue`**：
   - 当审批中心遇到外发邮件/消息类审批时，点「修改后放行」弹出；
   - 拉取 `editable` 内容展示收件人/主题/正文编辑器，底部「仅保存修改」与「保存并放行发送」两个按钮（移动端全屏适配 `h-[100dvh] sm:h-auto`）。

---

## 三、单测交付物（`backend/tests/test_v17_firewall_native.py`）

必须覆盖：
1. `editable_message` / `edit_message` / `decide` 均使用 `path_params={"approval_id": ...}`，`approve=True` 顺序调用编辑+放行；
2. `allow_hub_host_rule` 正确解析 `http://hub.example.com:8910` 并去重写入；非法 host（含换行/空格/空串）返回 400；
3. `update_protocol_mode` 拦截不在 `mode_options` 内的模式返回 400；
4. `permissions.inventory` 按真机 `sections[].entries` 结构解析；
5. 非管理员请求全部返回 401/403。
