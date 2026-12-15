# Muse Hub v1.6 闭环 + v1.7 原生 Muse 全能力还原主开发与审计计划

> **目标**：分两阶段一次性完成：**① 彻底闭环 v1.6 审计打回的 7 处问题与历史遗留**；**② 基于 `docs/16-muse-api-reverse.md` 真机探活成果，尽可能 1:1 完整还原原生 Meta Muse 的全部存活能力**。
>
> **分工**：DeepSeek 严格按本文档与 `17a~17d` 任务书执行开发与自测；**移动端整体组件优化由主控架构师同步负责**（严禁随意改动主界面壳组件布局）；全部完成后由审计官按第四章硬红线终审。

---

## 一、阶段零：v1.6 闭环 + 历史遗留清零（必须先修完并跑绿 `pytest`）

以下 10 项全经真机与源码核实，逐条清零后方可启动阶段一：

1. **安全默认策略枚举对齐真机**（`backend/app/services/muse_direct/fleet_control_ext.py`、`FleetSecurityAdvancedPane.vue`、`test_v16_fleet_control_ext.py`）
   - 真机 `permissions.settings` 返回 `connector_default: "auto_allow"`、`network_default: "auto_allow"`，真实选项位于 `default_content.connector.options` / `default_content.network.options`（键为 `auto_allow` / `always_ask`）。
   - 后端动态提取真实选项（兜底 `("auto_allow", "always_ask")`），校验白名单兼容 `("auto_allow", "always_ask", "allow", "ask", "deny")`；前端补齐中文标签（`auto_allow`: 部分操作询问、`always_ask`: 每次操作都询问）。
2. **原生作品 `artifacts.list` 真机字段补齐**（`backend/app/services/muse_direct/artifacts_spaces.py`、`test_v16_artifacts_spaces.py`）
   - `title` 优先读 `display_name / title / name`；`updated_at` 兼容 `updated_at / updatedAt / modified_at / updated_at_ms / last_activity_at_ms`（毫秒整数转 ISO-8601 UTC 字符串），并同步解析 `spaces.list` 的 `is_shared`、`construction_status`、`preview_image.preview_card_url`。
3. **作品墙挂载 `GalleryLightboxModal.vue`**（`frontend/src/components/agents/FleetGalleryModal.vue`）
   - 点击素材卡片或「预览」打开站内 `GalleryLightboxModal`，接通 `@removed` 与 `@toast`；支持按 Agent 下拉筛选（保持 ≤ 300 行）。
4. **邮件正文透出 `attachments` 字段**（`backend/app/services/muse_direct/fleet_control.py`）
   - `_normalize_message` 提取并归一化 `attachments` 数组（`index`、`filename`、`size`、`mime_type`），让 `EmailSettingsDrawer.vue` 附件下载真正可用。
5. **连接器「接入 / 断开」接线**（`frontend/src/components/agents/FleetControlDrawer.vue`）
   - 调用已有 `fleetControlExtApi.connectInfo` / `disconnectConnector`，为未连接卡片加「授权接入」、已连接卡片加「断开（二次确认）」。
6. **Spaces「发布分享」接线**（`frontend/src/components/agents/ArtifactsTabPane.vue`）
   - 接入已有 `artifactsSpacesApi.shareSpace`，支持一键发布分享并复制链接。
7. **清理重复旧 HITL 表单 & 消除灵魂重复拉取**（`FleetControlDrawer.vue`、`WorkspaceFilesModal.vue`）
   - 删掉 `FleetControlDrawer.vue` 中旧的 `{enabled, mode}` HITL 表单，统一交由 `FleetSecurityAdvancedPane`；
   - `WorkspaceFilesModal.vue` 缓存 `originalFilesMap` 并通过 `:original` 传给 `<SoulToolsBar>`，保存后同步更新基准。
8. **补齐 `fs.export` 目录/产物打包导出**（`fs_ops_ext.py` + `workspace_ext.py` + `VmFilesBrowserPane.vue`）
   - 调用 `gateway.request("fs.export", body={"path": clean})` 流式/字节返回并强制 `Content-Disposition: attachment`。
9. **补齐邮箱设置保存 & 开通前重名探测**（`native_extras.py` + `EmailSettingsDrawer.vue` + `FleetMailboxStatePanel.vue`）
   - 接 `email.settings.update`（修改 `include_signature` / `background_sync`）与 `email.mailbox.address_availability`（输入前缀失焦/点击检测可用性）。
10. **优化 `IDENTITY.md` 的 `vibe` 字段**（`backend/app/services/workspace_service.py`）
    - 按角色定位自动映射贴合的中文/英文风格描述（不再所有研发角色都硬编码 `"Warm and friendly"`），保留可选 `vibe` 参数。

---

## 二、阶段一：v1.7 原生 Muse 全功能还原（4 个并发 Subagent 独占文件矩阵）

严禁实现真机已证死/受限的接口：`skills.list`(404)、`shared_agents.list`(404)、`peers.list`(503)、`saved.default_status`(404)、`vault.luks_status`(401)、`browser.local_testing`(403)。

| Subagent | 任务书 | 独占新增文件（禁止越界改公共壳文件） |
|---|---|---|
| **A：防火墙改稿 & 白名单 & 协议开关** | `docs/17a-subagent-a-firewall-edit-approve-rules.md` | `backend/app/services/muse_direct/firewall_native.py`、`backend/app/services/firewall_native_service.py`、`backend/app/routes/firewall_native.py`、`frontend/src/api/firewallNative.ts`、`frontend/src/components/agents/FirewallRulesPane.vue`、`frontend/src/components/tasks/ApprovalEditModal.vue`、`backend/tests/test_v17_firewall_native.py` |
| **B：交互式 Space & 灵感卡片 & 目标建议** | `docs/17b-subagent-b-interactive-spaces-ideas-goals.md` | `backend/app/services/muse_direct/spaces_ideas.py`、`backend/app/services/spaces_ideas_service.py`、`backend/app/routes/spaces_ideas.py`、`frontend/src/api/spacesIdeas.ts`、`frontend/src/components/agents/SpaceRunnerModal.vue`、`frontend/src/components/overview/IdeaCardsStrip.vue`、`frontend/src/components/tasks/GoalSuggestionsPane.vue`、`backend/tests/test_v17_spaces_ideas.py` |
| **C：Noise 实时推送 & VM 唤醒 & 云端会话** | `docs/17c-subagent-c-realtime-push-wake-sessions.md` | `backend/app/services/muse_direct/realtime_sessions.py`、`backend/app/services/realtime_sessions_service.py`、`backend/app/routes/realtime_sessions.py`、`frontend/src/api/realtimeSessions.ts`、`frontend/src/components/agents/CloudSessionsModal.vue`、`backend/tests/test_v17_realtime_sessions.py` |
| **D：原生语音双向 & 动态形象 & 渠道诊断** | `docs/17d-subagent-d-voice-avatar-channels-diagnostics.md` | `backend/app/services/muse_direct/voice_avatar_diag.py`、`backend/app/services/voice_avatar_diag_service.py`、`backend/app/routes/voice_avatar_diag.py`、`frontend/src/api/voiceAvatarDiag.ts`、`frontend/src/components/agents/AgentNativeProfilePane.vue`、`frontend/src/components/chat/VoiceDictationButton.vue`、`backend/tests/test_v17_voice_avatar_diag.py` |

> **主 Agent 集成阶段（A/B/C/D 全部绿灯后统一执行）**：挂载 4 个新 router 到 `main.py`；将新子组件按需挂入 `FleetControlDrawer`、`ApprovalCenterView`、`OverviewView`、`ChatComposer`、`MessageActionBar`、`NativeActivityGoalsPane` 与 `VmScreenModal`，严格确保每个 `.vue` ≤ 300 行。

---

## 三、审计官（Audit Gate）终验红线

1. **硬门禁**：不改 `VERSION`；全仓 `.vue` ≤ 300 行；全仓 Python 函数 ≤ 50 行；`pytest -q` 0 failed；`npm run build` 0 error；禁止 emoji 图标。
2. **协议契约**：每个新路由对照 `docs/16-muse-api-reverse.md` 验证 HTTP method、service、`path_params`、`requestBody: empty`、`responseType: binary`（二进制走 `request()` 而非 `call_json()`）。
3. **安全硬红线**：
   - 所有新增路由挂 `Depends(require_admin)`；
   - Space 站内沙箱渲染（`spaces.cvm.render`）必须使用隔离 `iframe sandbox="allow-scripts allow-forms"`（严禁 `allow-same-origin` 与 `allow-scripts` 同时开启导致偷取 Hub localStorage token！），代理响应强制加严格 CSP；
   - `dyi.export`、`bug_report_logs.download`、`fs.export` 强制 `Content-Disposition: attachment` + `X-Content-Type-Options: nosniff`；
   - `egress.permissions.network_rules` 仅允许合法主机名/域名/IP:Port，拦截换行、通配滥用与空规则；
   - Noise 实时订阅必须带并发连接上限、空闲超时自动断开与重连退避，禁止僵尸连接泄漏。
4. **移动端兼容**：所有新建弹窗/抽屉遵循移动端全屏 `h-[100dvh] sm:h-[86vh]`、按钮触控 ≥ 40px、输入框字体 `text-[16px] sm:text-xs` 防 iOS 缩放、底部 `safe-bottom`。
