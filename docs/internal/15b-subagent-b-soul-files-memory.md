# Subagent B 任务书：灵魂与文件深度升级（在线预览编辑、目录操作、记忆整理与 hubctl 体检）

> **目标**：把「VM 灵魂与文件」弹窗从“只能改 5 个 `.md` + 浅层列表下载”升级为真正顺手的 Agent 大脑与工作区管理台。
> **严禁修改**：`main.py`、`WorkspaceFilesModal.vue`（主 Agent 在集成阶段替换内部 Tab 内容并保持总行数 ≤ 300）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/fs_ops_ext.py`
严格复用 `app.services.muse_direct.files._normalize_vm_path`，拒绝 `..`、绝对路径、`\x00` 和隐藏 dotfiles（除受控白名单探测 `.hub/hubctl.py` 仅作只读存在性检测，绝不返回其令牌文件内容）：
- `read_vm_text_file(agent, path: str, max_bytes: int = 524288) -> dict`：先 `fs.stat` 检查类型与体积，超 `512 KB` 报 413 提示改用下载；调用 `fs.read`（或 `fs.raw` 兜底）并按 UTF-8 解码，检测二进制字节（含 `\x00`）时返回 `is_binary: true` 拒绝当作文本编辑。
- `write_vm_text_file(agent, path: str, content: str) -> dict`：限制内容 ≤ 512 KB，先校验路径合法且非 `.hub/` 敏感凭据，调用 `fs.write`。
- `mkdir_vm_dir(agent, path: str) -> dict`：调用 `fs.mkdir`。
- `rename_vm_path(agent, src_path: str, dst_path: str) -> dict`：双路径均做 `_normalize_vm_path` 校验，调用 `fs.rename`。
- `check_hubctl_health(agent) -> dict`：只读 `fs.stat` 检查 `your_files/.hub/hubctl.py` 与 `AGENTS.md` 是否存在及其字节数/更新时间，返回 `{installed: bool, hubctl_size: int, agents_md_has_hubctl: bool}`（**绝不读取或返回 `.hub` 下的任何 Token/配置原文**）。

### 2. `backend/app/services/workspace_ext_service.py` 与 `backend/app/routes/workspace_ext.py`
路由前缀 `/api`，全部挂 `Depends(require_admin)`，同步操作用 `asyncio.to_thread`：
- `GET /api/agents/{agent_id}/vm-files/read?path=...`：读取文本/代码/JSON/Markdown 文件内容用于站内查看与编辑。
- `PUT /api/agents/{agent_id}/vm-files/write`：保存编辑后的普通工作区文本文件。
- `POST /api/agents/{agent_id}/vm-files/mkdir`：在当前目录新建子文件夹。
- `POST /api/agents/{agent_id}/vm-files/rename`：重命名或同工作区移动文件/目录。
- `GET /api/agents/{agent_id}/hubctl-status`：返回该 Muse 的 `hubctl.py` 安装与健康状态。
- `POST /api/agents/{agent_id}/hubctl-repair`：复用既有 `hubctl_service` 一键重新安装/修复 `hubctl.py` 与 `AGENTS.md` 对接说明。

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，禁用 emoji）

1. **`frontend/src/api/workspaceExt.ts`**：完整类型定义与请求方法。
2. **`frontend/src/components/vm/SoulToolsBar.vue`**：
   - 挂载在「灵魂/记忆」Tab 工具栏中；
   - 提供 4 个高频动作：
     - **编辑 / 预览 / Diff 切换**：Markdown 实时渲染预览，以及当前草稿与上次保存内容的逐行增删高亮对比；
     - **一键整理记忆**：直接调用已有 `fleetMemoryApi.consolidate(agent.id)`；
     - **重建记忆索引**：直接调用已有 `fleetMemoryApi.reindex(agent.id)`；
     - **hubctl 体检徽章**：显示“Pull API 已就绪 / 未安装”，点击一键修复重装。
3. **`frontend/src/components/vm/VmFilesBrowserPane.vue`**：
   - 替代 `WorkspaceFilesModal.vue` 内联的简陋文件列表；
   - 顶部支持**可点击路径面包屑**（`根目录 / your_files / sub...`）+「新建文件夹」+「上传文件」+「搜索过滤」；
   - 每行文件支持：图片/文本/代码点击**站内预览或编辑**、重命名、下载、删除（带二次确认）；
   - 按扩展名区分图标（文件夹、图片、视频、代码、PDF、压缩包），使用 `lucide-vue-next`。
4. **`frontend/src/components/vm/VmFilePreviewModal.vue`**：
   - 二级弹窗，支持直接查看图片、播放视频、在线查看/编辑并保存文本/代码/JSON/Markdown（带只读/编辑切换与字符统计）。

---

## 三、单测交付物（`backend/tests/test_v16_workspace_ext.py`）

必须覆盖：
1. 路径穿越拦截（`../etc/passwd`、`/etc/passwd`、`.hub/config.json`、`a\x00b`）全部返回 400；
2. 超过 512 KB 文件读取返回 413；含 `\x00` 二进制文件返回 `is_binary: true` 而不强行解码崩溃；
3. `mkdir` 与 `rename` 正确透传归一化路径给 `fs.mkdir` / `fs.rename`；
4. `hubctl-status` 仅返回状态元数据，不含任何 token/secret；
5. 非管理员请求全部返回 401/403。
