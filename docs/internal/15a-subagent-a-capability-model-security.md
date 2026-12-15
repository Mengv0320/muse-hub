# Subagent A 任务书：能力与模型、安全防火墙、凭据库与自定义连接器

> **目标**：补齐「全军团统一总控（能力与模型）」里最关键的缺口，并修复已知的 HITL 写入协议不对齐问题。
> **严禁修改**：`main.py`、`FleetControlDrawer.vue`（由主 Agent 集成阶段挂载子组件）、既有 `fleet_control.py`（除非仅在主 Agent 阶段做最小兼容改动）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/fleet_control_ext.py`
全部走 `transport._session(agent, slot="fleet")`，严格核对 `muse_cli/routes.json` 参数位：
- `get_reasoning_config(agent) -> dict`：调 `config.get`，提取并归一化 `root_effort`、`subagent_effort`（对应 `llm.reasoning.root_agent.effort` / `subagent.effort`）。
- `update_reasoning_config(agent, root_effort: str | None, subagent_effort: str | None) -> dict`：仅允许枚举值 `{"low", "medium", "high"}`，调 `config.update`（`PATCH /config`）。
- `get_permission_defaults(agent) -> dict`：调 `permissions.settings`，返回 `connector_default`、`network_default` 及选项说明。
- `update_permission_defaults(agent, connector_default: str | None, network_default: str | None) -> dict`：仅允许白名单策略值，调 `permissions.settings.update`。
- `list_active_permissions(agent) -> list[dict]`：调 `egress.permissions.active`，归一化每条授权的 `permission_id`、`kind`、`lifetime`、`label`、`scope`。
- `revoke_active_permission(agent, permission_id: str) -> dict`：校验 `permission_id` 非空且 ≤ 240 字符，调 `egress.permissions.revoke`。
- `update_hitl_mode_v2(agent, hitl_mode: str) -> dict`：**先检查 `muse_cli/routes.json` 中 `egress.permissions.hitl` 的真实字段要求**，仅接受白名单模式（如 `full` / `off` / `standard` 等按路由实际值校验）再下发，彻底替换旧的 `{enabled, mode}` 盲写。
- `list_custom_connectors(agent)` / `register_custom_connector(agent, payload)` / `delete_custom_connector(agent, connector_id)`：封装 `custom_connectors.list` / `.register` / `.delete`；注册前校验 URL 仅允许 `http://` 或 `https://`，拒绝内网回环/元数据地址（复用 SSRF 校验规则，若需允许 Hub 自身地址须显式配置白名单）。
- `list_credentials_metadata(agent) -> list[dict]` / `delete_credential(agent, name: str) -> dict`：调 `credentials.list` / `credentials.delete`。**硬红线：仅返回白名单元数据字段 `name`、`domains`、`source`、`has_auth_file`，严禁透传任何 token/secret/cookie/password 键！**
- `get_connector_connect_info(agent, connector_id: str)` / `disconnect_connector(agent, connector_id: str)`：调 `connectors.connect_info` 与 `connectors.disconnect`（`path_params={"id": connector_id}`）。

### 2. `backend/app/services/fleet_control_ext_service.py` 与 `backend/app/routes/fleet_control_ext.py`
路由前缀 `/api`，全部挂 `Depends(require_admin)`，全部用 `asyncio.to_thread` 包装同步 Gateway 调用：
- `GET /api/agents/{agent_id}/reasoning-config`
- `PATCH /api/agents/{agent_id}/reasoning-config`
- `GET /api/agents/{agent_id}/security-advanced`（聚合 `permissions.settings` + `egress.permissions.active` + `credentials.list` 元数据，各分区独立容错）
- `PATCH /api/agents/{agent_id}/permission-defaults`
- `POST /api/agents/{agent_id}/permissions/revoke`
- `PATCH /api/agents/{agent_id}/egress-hitl-v2`
- `GET /api/agents/{agent_id}/custom-connectors`
- `POST /api/agents/{agent_id}/custom-connectors`
- `DELETE /api/agents/{agent_id}/custom-connectors/{connector_id}`
- `DELETE /api/agents/{agent_id}/credentials/{name}`
- `GET /api/agents/{agent_id}/connectors/{connector_id}/connect-info`
- `POST /api/agents/{agent_id}/connectors/{connector_id}/disconnect`

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，禁用 emoji）

1. **`frontend/src/api/fleetControlExt.ts`**：完整 TypeScript 类型 + API 调用封装。
2. **`frontend/src/components/agents/FleetReasoningCard.vue`**：
   - 嵌入总控「模型」Tab 下方；
   - 两行分段切换器：`主 Agent 思考深度`（低 / 中 / 高）与 `子 Agent 思考深度`（低 / 中 / 高），带“低强度更省额度，高强度适合架构与排障”简短中文提示。
3. **`frontend/src/components/agents/FleetSecurityAdvancedPane.vue`**：
   - 嵌入总控「安全审计」Tab；
   - 分三块卡片：① 默认权限策略（连接器默认 / 网络默认）与真实 `hitl_mode` 切换；② 已生效长期授权列表（带一键「撤销」+ 二次确认）；③ 凭据保险库元数据列表（展示域名与来源，支持清理失效凭据，顶部明示“仅展示域名元数据，不暴露密钥”）。
4. **`frontend/src/components/agents/FleetCustomConnectorsPane.vue`**：
   - 嵌入总控「连接器」Tab 的「自定义连接器」子视图；
   - 列出已注册自定义连接器、支持表单新增（名称/端点/描述）与删除，提供“替代已下线的官方技能接口”一句话指引。

---

## 三、单测交付物（`backend/tests/test_v16_fleet_control_ext.py`）

必须覆盖：
1. `config.get` 按真机 JSON `{"llm":{"reasoning":{"root_agent":{"effort":"high"},"subagent":{"effort":"high"}}}}` 解析与非法枚举拦截（400）；
2. `credentials.list` 注入模拟 `secret` / `password` / `cookie` 脏键后确认响应中 100% 被剥离；
3. `connectors.connect_info` / `disconnect` 校验参数是通过 `path_params={"id": ...}` 而非 `body` 发送；
4. 非管理员访问所有新路由均返回 401/403；
5. `security-advanced` 某单个分区抛异常时其余分区仍正常返回。
