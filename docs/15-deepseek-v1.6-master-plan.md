# Muse Hub v1.6 主开发与审计计划：能力深化 + 未开发 Muse 原生特性全盘点

> **编写与审计角色**：架构规划与最终代码审计（不代写实现代码，由 DeepSeek 并发开发后逐项验收）。
>
> **真机核验基准**：基于 `muse_cli/routes.json` 全量 **457 条**原生路由（当前已用 54 条，未用 403 条）及老母鸡 `@as1` 真机只读实测结果，只纳入**已实测存活**的高价值接口，明确剔除已下线/未开放接口。

---

## 一、真机路由盘点结论（防踩坑清单）

### 1. 已验证存活且高价值（纳入 v1.6）

| 能力域 | 实测可用路由 | 真机返回特征 / 业务价值 |
|---|---|---|
| **推理深度** | `config.get` / `config.update` | 返回 `llm.reasoning.root_agent.effort` 与 `subagent.effort`（当前均 `high`），可在模型页直接调思考强度省额度 |
| **防火墙默认策略 & 授权撤销** | `permissions.settings` / `.update`、`egress.permissions.active` / `.revoke` | 控制连接器与网络默认审批策略，列出并一键撤销持久授权（如 Gmail 授权） |
| **自定义连接器** | `custom_connectors.list` / `.register` / `.delete` | 替代已下线的 `/skills`，支持把 Hub 或外部 HTTP API 注册为原生连接器 |
| **凭据保险库** | `credentials.list` / `.delete` | 查看每个 Muse 已保存的域名凭据（仅元数据，无明文密码），支持清理失效凭据 |
| **原生作品流** | `artifacts.list` / `.pin` / `.share` / `.remove` | 真机实测返回 9 条原生作品（含文件/报告/Slides），补齐作品墙生态 |
| **文件系统补全** | `fs.mkdir` / `fs.rename` / `fs.read` / `fs.export` | 补齐 VM 文件浏览器的建目录、改名、在线查看/编辑文本代码与导出 |
| **邮箱增强** | `email.owners.list` / `.revoke`、`email.settings.get`、`email.attachment.get`、`email.messages.delete` | 查看授权发件人白名单、邮箱签名/后台同步设置、下载附件与删垃圾邮件 |
| **设备节点 & 音色** | `node.list`、`voice.active_voice` / `.available_voices` / `.active_voice.save` | 展示绑定的手机/外部节点能力清单，支持切换 Muse 语音音色 |

### 2. 真机实测不可用（严禁写进功能，避免重演 `/skills` 踩坑）

- `skills.list` / `skills.set_disabled` → 实测 `404 route not found`（Meta 已下线，保留现状说明提示即可）
- `shared_agents.list` → 实测 `404 route not found`（当前版本未开放）
- `peers.list` → 实测 `503 peer_operation_unavailable`（`peers.status` 显示 `availability: disabled`）
- `ads` / `hotels` / `shopping` / `travelers` / `whatsapp` / `messenger` / `feed` / `podcasts` → 个人消费娱乐类路由，不纳入多 Agent 研发工作台。

---

## 二、现有三大模块审计发现的已知缺陷（必须优先修复）

1. **能力与模型（`FleetControlDrawer.vue` + `fleet_control.py`）**
   - `PATCH /api/agents/{id}/egress-hitl` 写入仍发送 `{enabled, mode}`，未核对并兼容 Meta 真实字段 `hitl_mode`（读取已修正，写入未验证）。
   - `模型` Tab 缺少 `config.get/update` 的推理思考深度（Root / Subagent Effort）调节；账号仅开放 `auto/auto` 时面板价值偏低。
   - `连接器` Tab 只能点重连，不能触发首次 OAuth 接入（`connectors.connect_info` / `connectors.connect`）或断开（`connectors.disconnect`）。
   - `Spaces` Tab 仅支持导出 HTML，缺少改名、删除与分享设置。
2. **灵魂与文件（`WorkspaceFilesModal.vue` + `workspace_service.py`）**
   - 灵魂页缺少 Markdown 预览与版本 Diff 对比；后端已有的 `memory.consolidate` / `memory.reindex` 在此弹窗里无一键入口；无 `hubctl.py` 健康探测与一键修复按钮。
   - VM 文件页仅支持固定 4 个快捷目录的浅层浏览、上传、下载、删除；缺少面包屑回退、新建目录、重命名、在线文本/代码预览编辑。
3. **作品墙（`FleetGalleryModal.vue` + `vm_media_ops.py`）**
   - **确定 Bug**：`FleetGalleryModal.vue:85` 的 `download()` 硬编码 `${item.download_url}&download=1`，若 URL 不带 `?` 会拼出非法路径导致下载失败。
   - 点预览直接 `window.open` 跳裸标签页，无站内 Lightbox（大图缩放/视频播放/PDF 预览）；不能按单个 Agent 筛选、不能删除垃圾产物、不能一键转发到当前频道；未融合官方 `artifacts.list`。

---

## 三、4 个并发 Subagent 文件独占矩阵（零冲突）

| Subagent | 任务书 | 独占新增/修改文件（禁止越界改共享壳文件） |
|---|---|---|
| **A：能力/模型/防火墙** | `docs/15a-subagent-a-capability-model-security.md` | `backend/app/services/muse_direct/fleet_control_ext.py`（新）、`backend/app/services/fleet_control_ext_service.py`（新）、`backend/app/routes/fleet_control_ext.py`（新）、`frontend/src/api/fleetControlExt.ts`（新）、`frontend/src/components/agents/FleetReasoningCard.vue`（新）、`frontend/src/components/agents/FleetSecurityAdvancedPane.vue`（新）、`frontend/src/components/agents/FleetCustomConnectorsPane.vue`（新）、`backend/tests/test_v16_fleet_control_ext.py`（新） |
| **B：灵魂与文件升级** | `docs/15b-subagent-b-soul-files-memory.md` | `backend/app/services/muse_direct/fs_ops_ext.py`（新）、`backend/app/services/workspace_ext_service.py`（新）、`backend/app/routes/workspace_ext.py`（新）、`frontend/src/api/workspaceExt.ts`（新）、`frontend/src/components/vm/VmFilePreviewModal.vue`（新）、`frontend/src/components/vm/VmFilesBrowserPane.vue`（新）、`frontend/src/components/vm/SoulToolsBar.vue`（新）、`backend/tests/test_v16_workspace_ext.py`（新） |
| **C：作品墙/Artifacts/Spaces** | `docs/15c-subagent-c-gallery-artifacts-spaces.md` | `backend/app/services/muse_direct/artifacts_spaces.py`（新）、`backend/app/services/artifacts_spaces_service.py`（新）、`backend/app/routes/artifacts_spaces.py`（新）、`frontend/src/api/artifactsSpaces.ts`（新）、`frontend/src/components/agents/GalleryLightboxModal.vue`（新）、`frontend/src/components/agents/ArtifactsTabPane.vue`（新）、`backend/tests/test_v16_artifacts_spaces.py`（新） |
| **D：邮箱/节点/音色/浏览器** | `docs/15d-subagent-d-email-nodes-voice-browser.md` | `backend/app/services/muse_direct/native_extras.py`（新）、`backend/app/services/native_extras_service.py`（新）、`backend/app/routes/native_extras.py`（新）、`frontend/src/api/nativeExtras.ts`（新）、`frontend/src/components/agents/EmailSettingsDrawer.vue`（新）、`frontend/src/components/agents/AgentDeviceVoicePane.vue`（新）、`backend/tests/test_v16_native_extras.py`（新） |

> **主 Agent 集成阶段（A/B/C/D 全通过后再统一接线）**：注册 4 个新 router 到 `main.py`；将新子组件挂载到 `FleetControlDrawer.vue`、`WorkspaceFilesModal.vue`、`FleetGalleryModal.vue`、`FleetEmailInboxModal.vue` 与 `VmControlBar`，确保每个既有 `.vue` 仍严格 ≤ 300 行。

---

## 四、审计官（Audit Gate）终验硬标准

开发完成后提交审计，以下任意一条不通过即**打回重做**：

1. **硬门禁**：不改 `VERSION`；全仓 `.vue` ≤ 300 行；全仓 Python 函数（含 `async def`）≤ 50 行；`pytest -q` 0 failed；`npm run build` 0 error。
2. **协议真实性**：每一个新调的 Meta Gateway 路由必须先核对 `muse_cli/routes.json` 的 HTTP method、path_params 与 body/query 结构；**所有含 `{id}` / `{slug}` / `{message_id}` 的路由严禁错塞进 `body`**。
3. **安全与脱敏**：
   - 所有新增路由必须挂 `Depends(require_admin)`；
   - `credentials.list` 严禁向前端透出任何密码/Cookie/Secret 字段，只返回白名单字段（`name`/`domains`/`source`/`has_auth_file`）；
   - `fs.read` / `fs.mkdir` / `fs.rename` 必须复用 `_normalize_vm_path` 拦截路径穿越、绝对路径、`\x00` 与 dotfiles，且 `fs.read` 限制返回体积 ≤ 512 KB；
   - 任何写入操作（修改 `hitl_mode`、撤销授权、删除凭据/文件/Space/邮件、清空浏览器 Cookie）必须有二次确认弹窗并写审计日志。
4. **体验与视觉**：中文界面、禁用 emoji 图标（统一用 `lucide-vue-next`）、深浅主题 `[data-theme='dark']` 映射齐全、移动端不溢出、不覆盖用户正在输入的内容。
