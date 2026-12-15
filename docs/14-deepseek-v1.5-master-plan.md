# Muse Hub v1.5 主开发计划：Meta Muse 官方原生全能力深度掌控

> **前置条件**：请在 **v1.4 验收通过后** 再启动本计划。
>
> **目标**：把真机浏览器与官方 `muse_cli.gateway.ROUTES` 中实测核实的 12 组高价值原生协议全部接入 Muse Hub，实现从“多 Agent 聊天聚合器”升级为“**全军团大脑记忆 + 多机实时画面墙 + 真剪贴板直通 + 旁聊精准剪枝 + 模型/技能/连接器/邮箱/防火墙一站式总控台**”。

---

## 一、硬门禁（全仓强制）

1. **不要修改根目录 `VERSION` 文件**。
2. **所有 `.vue` 文件 ≤ 300 行**；**所有 Python 函数（含 `async def`）≤ 50 行**。
3. **安全红线**：
   - 所有新增管理员管理接口必须挂 `Depends(require_admin)`；
   - 任何 `email` / `memory` / `git` / `fs` 返回给前端的内容均不得泄露 `muse_cookie_enc` 或明文 `token_hash`；
   - `git.show_file`、`fs.thumbnail`、`fs.stat` 必须复用路径白名单/防穿越校验（拒绝 `..`、绝对路径、`\x00`、dotfiles）；
   - `clipboard.paste` 仅限已登录管理员调用，限制单次文本 ≤ 16KB，避免滥用。
4. **交付必跑**：
   - `cd backend && .venv/Scripts/pytest.exe -q`（0 failed）
   - `cd frontend && npm run build`（`vue-tsc --noEmit && vite build` 0 error）
   - 全仓 `.vue` ≤ 300 行与 Python 函数 ≤ 50 行扫描均为空列表。

---

## 二、4 个并发 Subagent 独占文件矩阵（零冲突）

主 Agent 并行派生 **4 个 Subagent（A / B / C / D）**，严格遵守各自独占文件，**禁止改动 `main.py`、`muse_direct_client.py`、`WorkspaceView.vue`、`OverviewView.vue`、`RightDrawer.vue`、`VmMobileToolbar.vue`、`AgentDirectoryView.vue`、`SettingsModal.vue` 等共享文件**（由主 Agent 在阶段二统一集成）：

| Subagent | 任务书 | 独占新增/修改文件 |
|---|---|---|
| **Subagent A** | `docs/14a-subagent-a-memory-git-ops.md` | `backend/app/services/muse_direct/memory_git.py`（新）、`backend/app/services/fleet_memory_service.py`（新）、`backend/app/routes/fleet_memory.py`（新）、`frontend/src/api/fleetMemory.ts`（新）、`frontend/src/components/agents/FleetMemoryModal.vue`（新）、`frontend/src/components/agents/WorkspaceHistoryPane.vue`（新）、`backend/tests/test_v15_memory_and_git.py`（新） |
| **Subagent B** | `docs/14b-subagent-b-vm-clipboard-preview-thumbs.md` | `backend/app/services/muse_direct/vm_media_ops.py`（新）、`backend/app/services/vm_media_ops_service.py`（新）、`backend/app/routes/vm_media_ops.py`（新）、`frontend/src/api/vmMediaOps.ts`（新）、`frontend/src/components/overview/VmPreviewWall.vue`（新）、`frontend/src/components/agents/FleetGalleryModal.vue`（新）、`backend/tests/test_v15_vm_clipboard_preview.py`（新） |
| **Subagent C** | `docs/14c-subagent-c-sidechat-activity-goals.md` | `backend/app/services/muse_direct/session_activity.py`（新）、`backend/app/services/native_ops_service.py`（新）、`backend/app/routes/native_ops.py`（新）、`frontend/src/api/nativeOps.ts`（新）、`frontend/src/components/tasks/NativeActivityGoalsPane.vue`（新）、`backend/tests/test_v15_sidechat_activity_goals.py`（新） |
| **Subagent D** | `docs/14d-subagent-d-models-skills-connectors-email-firewall.md` | `backend/app/services/muse_direct/fleet_control.py`（新）、`backend/app/services/fleet_control_service.py`（新）、`backend/app/routes/fleet_control.py`（新）、`frontend/src/api/fleetControl.ts`（新）、`frontend/src/components/agents/FleetControlDrawer.vue`（新）、`frontend/src/components/agents/FleetEmailInboxModal.vue`（新）、`backend/tests/test_v15_fleet_control.py`（新） |

---

## 三、主 Agent 统一集成清单（A/B/C/D 全部完成后执行）

1. **`backend/app/main.py`**：挂载 4 个新 router：`fleet_memory.router`、`vm_media_ops.router`、`native_ops.router`、`fleet_control.router`。
2. **`backend/app/services/workspace_service.py`**：在 `write_workspace` / `burn_persona_files` 写入 `MEMORY.md` 或 `SOUL.md` 成功后，best-effort 调用 `memory_git.reindex_memory(agent)`（捕获异常不阻断保存）。
3. **`backend/app/services/muse_direct_runtime/attachments.py`**：在 `_save_vm_attachments` 下载前先 best-effort 调 `vm_media_ops.stat_vm_file(agent, ref)` 预检大小，超上限直接生成 `vm_direct` 下载卡，绝不白下载上百 MB 进内存！
4. **`backend/app/routes/channels.py`**：在清空/重置频道或提供可选参数 `prune_meta_session=true` 时，best-effort 归档/重建对应直连成员的 Meta 旁聊会话。
5. **前端入口接线**（每个修改文件务必 ≤ 300 行）：
   - `OverviewView.vue`：顶部或中部嵌入 `VmPreviewWall.vue`（多机浏览器实时监控缩略图墙）+ 快捷入口打开「军团记忆联搜」「军团邮箱收件箱」「军团作品墙」；
   - `VmMobileToolbar.vue`：剪贴板按钮优先调用真·原生接口 `vmMediaOpsApi.pasteClipboard` / `copyClipboard`，仅在非接管状态回退浏览器剪贴板；
   - `WorkspaceFilesModal.vue`：增加「版本历史」切换按钮挂载 `WorkspaceHistoryPane.vue`（Git 时光机回滚）；
   - `RightDrawer.vue`：在「任务」或「原生动态」处挂载 `NativeActivityGoalsPane.vue`；
   - `AgentDirectoryView.vue`：每张直连卡片加「能力与模型」入口打开 `FleetControlDrawer.vue`，顶部加「军团记忆搜索」「作品墙」「统一邮箱」快捷按钮。
6. **全量跑门禁**：`pytest -q` + `npm run build` + Vue≤300 / Py≤50 AST 检查。
