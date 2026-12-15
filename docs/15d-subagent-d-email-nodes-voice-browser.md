# Subagent D 任务书：未开发的 Muse 原生高价值能力（邮箱进阶、设备节点、音色、浏览器清理）

> **目标**：把盘点中真机实测存活的其余高价值 Muse 原生能力模块化接入，填补邮箱管理、外设节点监控、音色切换与浏览器会话运维空白。
> **严禁修改**：`main.py`、`FleetEmailInboxModal.vue`、`FleetControlDrawer.vue`（主 Agent 在集成阶段统一挂载）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/native_extras.py`
全部先核对 `muse_cli/routes.json` 路由与参数位，走 `transport._session(agent, slot="fleet")`：
- **邮箱进阶**：
  - `get_email_settings(agent) -> dict`：调 `email.settings.get`，返回 `include_signature`、`background_sync` 等字段。
  - `list_email_owners(agent) -> list[dict]`：调 `email.owners.list`，归一化授权发件人邮箱列表（`id`、`email_address`、`confirmed_at`、`created_at`）。
  - `revoke_email_owner(agent, owner_id: str) -> dict`：调 `email.owners.revoke`（`path_params={"owner_id": owner_id}`）。
  - `delete_email_message(agent, message_id: str) -> dict`：调 `email.messages.delete`（`path_params={"message_id": message_id}`）。
  - `download_email_attachment(agent, message_id: str, index: int) -> tuple[bytes, str, str]`：校验 `index >= 0`，调 `email.attachment.get`（`path_params={"message_id": message_id, "index": str(index)}`），流式/字节返回并强制加 `Content-Disposition: attachment` 防 XSS。
- **配对设备节点**：
  - `list_paired_nodes(agent) -> list[dict]`：调 `node.list`，解析每个节点的名称、在线状态、`capabilities` 与 `commands_v2` 指令摘要清单。
- **原生音色**：
  - `get_voice_profile(agent) -> dict`：并行/顺序调 `voice.active_voice` 与 `voice.available_voices`，返回当前 `voice_id`、`voice_name`、`sample_line` 及可选音色列表。
  - `set_active_voice(agent, voice_id: str) -> dict`：调 `voice.active_voice.save`。
- **云端浏览器运维**：
  - `clear_browser_cookies(agent) -> dict`：调 `browser.cookies.clear`（用于解决云端浏览器登录态串号/卡死）。
  - `get_browser_task_lease(agent, task_id: str) -> dict` / `refresh_browser_environment(agent, task_id: str) -> dict`：调 `browser_task.lease_info` 与 `browser_task.refresh_environment`（`path_params={"task_id": task_id}`）。

### 2. `backend/app/services/native_extras_service.py` 与 `backend/app/routes/native_extras.py`
路由前缀 `/api`，全部挂 `Depends(require_admin)`，同步调用用 `asyncio.to_thread`：
- `GET /api/agents/{agent_id}/email-settings`（聚合 `email.settings.get` + `email.owners.list`）
- `DELETE /api/agents/{agent_id}/email-owners/{owner_id}`
- `DELETE /api/agents/{agent_id}/email-messages/{message_id}`
- `GET /api/agents/{agent_id}/email-messages/{message_id}/attachments/{index}`
- `GET /api/agents/{agent_id}/device-voice`（聚合 `node.list` + `voice.active_voice` / `available_voices`）
- `POST /api/agents/{agent_id}/voice`
- `POST /api/agents/{agent_id}/browser/clear-cookies`
- `POST /api/agents/{agent_id}/browser-tasks/{task_id}/refresh-env`

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，禁用 emoji）

1. **`frontend/src/api/nativeExtras.ts`**：完整 TypeScript 类型 + 请求方法 + 附件下载 URL 生成器。
2. **`frontend/src/components/agents/EmailSettingsDrawer.vue`**：
   - 嵌入军团邮箱弹窗右上角「邮箱设置」抽屉；
   - 展示签名/后台同步状态、授权发件人（Owners）白名单与一键撤销（带二次确认）；
   - 同时提供邮件正文内的附件下载条组件接口与删除单封邮件按钮回调。
3. **`frontend/src/components/agents/AgentDeviceVoicePane.vue`**：
   - 挂载在「全军团统一总控」新增的「设备与音色」Tab；
   - 上半区：**配对设备节点列表**（展示已绑定的手机/桌面设备及其支持的 `commands_v2` 能力标签）；
   - 中半区：**原生音色切换**（展示当前音色名、示例台词与可选音色列表一键切换）；
   - 下半区：**云端浏览器运维**（一键「清空云端浏览器 Cookie」带红色二次确认，提示会退出浏览器内各网站登录态）。

---

## 三、单测交付物（`backend/tests/test_v16_native_extras.py`）

必须覆盖：
1. `email.owners.list` 按真机结构解析，`revoke` / `delete_message` / `attachment` 全部通过 `path_params` 传参；
2. 附件下载响应头强制包含 `Content-Disposition: attachment` 且对文件名做安全清理防 header 注入；
3. `node.list` 按真机 `nodes[].commands_v2` 结构正确提取指令名称列表；
4. `voice.active_voice` 解析真机 `{"voice_id": "avocado_v2:MAI_01", "voice_name": "Aria", ...}`；
5. 非管理员访问全部返回 401/403。
