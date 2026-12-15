# Subagent B 任务书：VM `fs.stat`/`fs.thumbnail`/`fs.library` + 剪贴板直通 + 多机监控墙

> **独占文件**（严禁改动 `main.py` / `attachments.py` / `OverviewView.vue` / `VmMobileToolbar.vue`）：
> - 新增后端：`backend/app/services/muse_direct/vm_media_ops.py`、`backend/app/services/vm_media_ops_service.py`、`backend/app/routes/vm_media_ops.py`、`backend/tests/test_v15_vm_clipboard_preview.py`
> - 新增前端：`frontend/src/api/vmMediaOps.ts`、`frontend/src/components/overview/VmPreviewWall.vue`、`frontend/src/components/agents/FleetGalleryModal.vue`

---

## 一、底层 Gateway 适配 `backend/app/services/muse_direct/vm_media_ops.py`

所有函数 ≤ 50 行，严格复用 `_normalize_vm_path` / `_session`：

1. `stat_vm_file(agent, path: str) -> dict | None`
   - 调用 `gateway.call_json("fs.stat", body={"path": _normalize_vm_path(path)}, timeout=10)`；
   - 返回 `{"kind": str, "size": int}`，失败返回 `None`。
2. `get_vm_thumbnail(agent, path: str) -> tuple[bytes, str]`
   - 调用 `gateway.request("fs.thumbnail", path_params={"*path": _normalize_vm_path(path)}, timeout=15)`，返回 `(bytes, "image/webp" 或嗅探出的 image/jpeg|image/png)`。
3. `list_vm_library(agent, limit: int = 40, query: str | None = None) -> list[dict]`
   - 当 `query` 非空时调用 `gateway.call_json("fs.search", body={"query": query, "limit": limit}, timeout=15)`，否则调用 `gateway.call_json("fs.library", body={"limit": limit}, timeout=15)`；
   - 归一化返回 `[{"name", "path", "size", "kind", "modified_at"}]`，过滤 dotfiles。
4. `paste_browser_clipboard(agent, task_id: str, text: str, takeover_id: str | None = None) -> dict`
   - 校验 `1 <= len(text) <= 16384`；
   - 生成 `op_id = str(uuid4())`，调用 `gateway.call_json("browser_task.clipboard.paste", path_params={"task_id": task_id}, body={"operation_id": op_id, "expected_takeover_id": takeover_id or "", "text": text}, timeout=15)`。
5. `copy_browser_clipboard(agent, task_id: str, takeover_id: str | None = None) -> dict`
   - 调用 `gateway.call_json("browser_task.clipboard.copy", path_params={"task_id": task_id}, body={"operation_id": str(uuid4()), "expected_takeover_id": takeover_id or ""}, timeout=15)`，返回 `{"outcome", "text"}`。
6. `get_computer_preview_meta(agent) -> list[dict]` & `fetch_computer_preview_image(agent, task_id: str, sha256: str) -> bytes`
   - `get_computer_preview_meta` 读 `computer.context`，提取正在运行浏览器任务的 `browser_task_id`、当前 `domain`、`page_title`、`preview_sha256`（兼容 `preview.sha256` / `screenshot_sha256` / `sha256` 字段）、`step_count`、`display_status`；
   - `fetch_computer_preview_image` 校验 `sha256` 匹配 `^[a-fA-F0-9]{16,64}$`，调用 `gateway.request("computer.preview", path_params={"task_id": task_id, "sha256": sha256}, timeout=15)` 返回图片字节。

---

## 二、业务服务 `backend/app/services/vm_media_ops_service.py` & 路由 `backend/app/routes/vm_media_ops.py`

全部路由要求管理员鉴权（其中图片类 GET 端点支持 `_media_user` 的 ticket/Bearer/token 鉴权，方便 `<img>` 直连展示）：

- `GET /api/agents/{agent_id}/vm-files/thumbnail?path=...` → 返回缩略图（带 `Cache-Control: private, max-age=300`、`X-Content-Type-Options: nosniff`）
- `GET /api/fleet/gallery?q=...&limit=40` → 并发聚合所有直连 Muse 的 `fs.library` / `fs.search`（带 `agent_id`、`handle`、`thumbnail_url`、`download_url`）
- `POST /api/agents/{agent_id}/vm-screen/clipboard/paste`（Body: `{"task_id", "text", "takeover_id"}`）
- `POST /api/agents/{agent_id}/vm-screen/clipboard/copy`（Body: `{"task_id", "takeover_id"}`）
- `GET /api/fleet/vm-previews` → 并发获取所有直连 Muse 当前浏览器任务快照元数据（含 `preview_url`）
- `GET /api/agents/{agent_id}/vm-preview/{task_id}/{sha256}` → 返回浏览器实时监控缩略图二进制

---

## 三、前端组件

1. **`frontend/src/api/vmMediaOps.ts`**：完整封装上述 6 个端点。
2. **`frontend/src/components/overview/VmPreviewWall.vue`**（≤ 200 行）：
   - 展示当前所有运行浏览器的 Muse 实时小屏卡片网格（显示 `@handle`、当前网站标题/域名、步数、实时缩略图、一键「接管 VM」按钮）；无活跃浏览器时优雅折叠为单行提示，支持手动刷新与 15s 自动刷新（组件卸载清理 timer）。
3. **`frontend/src/components/agents/FleetGalleryModal.vue`**（≤ 240 行）：
   - 军团媒体作品墙弹窗：支持按关键词搜索、按类型筛选（全部/图片/视频/文档）、卡片用缩略图秒开、点击预览或下载原文件。

---

## 四、单测 `backend/tests/test_v15_vm_clipboard_preview.py`

覆盖：`stat_vm_file` 正常与越界路径拒绝、`get_vm_thumbnail` 路径防穿越、`clipboard/paste` 超 16KB 拦截与正常转发 `operation_id/expected_takeover_id/text`、`clipboard/copy` 返回文本、`vm-previews` 并发聚合与非法 `sha256` 拦截。
