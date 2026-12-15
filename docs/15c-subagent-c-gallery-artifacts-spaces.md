# Subagent C 任务书：作品墙重构 + 原生 Artifacts + Spaces 生命周期管理

> **目标**：修复作品墙已有下载 Bug 与薄弱交互，并接入真机已实测存活的 `artifacts.*`（9 条原生作品）与 `spaces.*` 管理能力。
> **严禁修改**：`main.py`、`FleetGalleryModal.vue`、`FleetControlDrawer.vue`（集成阶段由主 Agent 统一挂载并修复 `FleetGalleryModal.vue`）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/artifacts_spaces.py`
全部先核对 `muse_cli/routes.json` 路由参数，走 `transport._session(agent, slot="fleet")`：
- `list_artifacts(agent, limit: int = 40) -> list[dict]`：调 `artifacts.list`，解析真机返回结构 `{"total_count": N, "edges": [{"cursor": ..., "node": ...}]}`（同时兼容直接 `items` 列表形态），归一化返回 `id`、`artifact_ref`、`title`、`kind`、`updated_at`、`pinned`、`share_url`、`preview_url`。
- `pin_artifact(agent, artifact_ref: str, pinned: bool) -> dict`：调 `artifacts.pin`。
- `share_artifact(agent, artifact_ref: str) -> dict`：调 `artifacts.share` 返回分享链接或状态。
- `remove_artifact(agent, artifact_ref: str) -> dict`：调 `artifacts.remove`。
- `rename_space(agent, slug: str, name: str) -> dict`：复用 `SPACE_SLUG_PATTERN` 校验 slug，调 `spaces.rename`。
- `delete_space(agent, slug: str) -> dict`：复用 `SPACE_SLUG_PATTERN` 校验 slug，调 `spaces.delete`（**必须通过 `path_params={"slug": slug}`**）。
- `get_space_share_settings(agent, slug: str) -> dict` / `share_space(agent, slug: str, payload: dict) -> dict`：调 `spaces.share.settings` 与 `spaces.share`（均通过 `path_params={"slug": slug}`）。

### 2. `backend/app/services/artifacts_spaces_service.py` 与 `backend/app/routes/artifacts_spaces.py`
路由前缀 `/api`，全部挂 `Depends(require_admin)`，同步操作用 `asyncio.to_thread`：
- `GET /api/fleet/artifacts?agent_id=...&limit=40`：聚合所有已登录直连 Muse（或指定单个 Agent）的原生作品列表，单台离线隔离在 `failed` 中，不阻断整体返回。
- `POST /api/agents/{agent_id}/artifacts/pin`
- `POST /api/agents/{agent_id}/artifacts/share`
- `POST /api/agents/{agent_id}/artifacts/remove`
- `POST /api/fleet/gallery/forward`：**将任意 VM 作品一键转发到指定 Hub 频道**（后端校验管理员权限 + 目标频道存在 + VM 路径安全，拉取文件生成标准 Hub 附件并写入频道消息 + WebSocket 广播）。
- `POST /api/agents/{agent_id}/spaces/{slug}/rename`
- `DELETE /api/agents/{agent_id}/spaces/{slug}`
- `GET /api/agents/{agent_id}/spaces/{slug}/share-settings`
- `POST /api/agents/{agent_id}/spaces/{slug}/share`

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，禁用 emoji）

1. **`frontend/src/api/artifactsSpaces.ts`**：
   - 包含安全的 URL 参数拼接工具函数 `appendDownloadFlag(url: string)`（正确处理 `?` 与 `&`，用于主 Agent 替换 `FleetGalleryModal.vue:85` 的硬编码 `&download=1` Bug）。
2. **`frontend/src/components/agents/GalleryLightboxModal.vue`**：
   - 站内全屏 Lightbox 预览弹窗，支持：
     - **图片**：高清自适应显示 + 左右键盘切换上一张/下一张；
     - **视频**：原生 `<video controls>` 直接播放；
     - **PDF**：内嵌 `<iframe>` 在线预览 + 新标签打开；
   - 底部操作栏：**下载原件**、**转发到频道**（选频道下拉确认发送）、**从 VM 删除**（二次确认，成功后通知列表移除）。
3. **`frontend/src/components/agents/ArtifactsTabPane.vue`**：
   - 挂载为作品墙的第二个顶部 Tab：**「VM 产物文件」 / 「官方原生作品 (Artifacts)」**；
   - 支持按 Agent 筛选、按类型过滤、显示置顶角标、一键「置顶/取消置顶」「获取分享链接」「删除」。
   - 同时导出一份轻量的 Space 卡片扩展操作条（重命名、查看分享状态、删除确认），供总控 `Spaces` Tab 复用。

---

## 三、单测交付物（`backend/tests/test_v16_artifacts_spaces.py`）

必须覆盖：
1. `artifacts.list` 按真机 `edges` 结构解析与单台 Agent 离线容错；
2. `spaces.delete` / `spaces.share.settings` 校验使用 `path_params={"slug": slug}`，非法 slug（含 `../` 或特殊字符）直接报 400；
3. `gallery/forward` 正常转发写入消息与附件，非法路径或不存在频道返回 400/404；
4. `appendDownloadFlag` 对应逻辑对带 `?token=xxx` 与不带 `?` 的 URL 均拼接正确；
5. 非管理员全部返回 401/403。
