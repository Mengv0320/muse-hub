# Subagent D 任务书：图片/视频传回 4 项硬优化 + Range 206 流 + 大屏视频弹窗

> **独占文件**：
> - 修改：`backend/app/services/muse_direct/chat.py`、`backend/app/services/muse_direct_runtime/attachments.py`、`backend/app/services/media_service.py`、`backend/app/routes/agents.py`、`frontend/src/components/chat/MessageAttachmentGrid.vue`
> - 新增：`frontend/src/components/chat/MediaLightboxModal.vue`、`backend/tests/test_v14_media_and_video.py`
> - **禁止修改**：`runs.py`、`ChatStage.vue`、`MessageBubble.vue`（由主 Agent 集成）

---

## 一、修复 `chat.py`：2 秒媒体事件聚拢窗口 + 长耗时生图/生视频防误超时

在 `backend/app/services/muse_direct/chat.py`（所有函数 ≤ 50 行）：

1. 新增轻量判断 `_expects_media_followup(rich: dict, saw_media_tool: bool) -> bool`：
   - 仅当 `not rich.get("files")` 且（`saw_media_tool` 为真，或 `rich.get("text")` 命中正则 `r"(?:media-generation-[\w.-]+|your_files/[\w./-]+)\.(?:mp4|webm|mov|png|jpg|jpeg|webp|gif|pdf)"`）时返回 `True`；
   - **普通纯文本回复（如“在吗”）返回 `False`，保持 0 延迟秒回！**
2. 新增 `_collect_followup_files(gateway, scope: dict, after_seq: int, grace_seconds: float = 2.0, cancel_event=None) -> tuple[list[dict], int]`：
   - 在 `grace_seconds`（2.0s，每 0.35s 轮询一次）内拉取 `chat.history`，收集 `seq > after_seq` 且带 `files` 的后续事件，去重合并后返回 `(files, max_seq)`；若首轮即拿到文件立刻返回，不傻等满 2 秒。
3. 更新 `_await_rich`：
   - 追踪 `saw_media_tool`（事件名或载荷包含 `media` / `video` / `image` / `presentation` / `generate` 时置 True）；
   - 一旦 `saw_media_tool=True`，将 `hard_deadline` 放宽至 `now_wall + max(timeout, 600.0)`（10 分钟），并在 `_progress_text` 识别视频/图片生成事件输出中文「正在生成图片/视频中...」；
   - 收到 `rich` 后若 `_expects_media_followup(rich, saw_media_tool)` 为真，调用 `_collect_followup_files` 把紧随其后的视频/图片附件合并进 `rich["files"]` 并更新 `rich["seq"]`。

---

## 二、修复 `attachments.py` & `media_service.py`：12 附件 + 150MB 视频缓存 + VM 文件名嗅探兜底 + 跨 Agent 接力

1. **`backend/app/services/media_service.py`**：
   - 新增常量 `MAX_VM_VIDEO_BYTES = 150 * 1024 * 1024`（150MB，专用于视频本地落盘以天然获得 `FileResponse` Range 206 播放能力）。
2. **`backend/app/services/muse_direct_runtime/attachments.py`**：
   - `_save_vm_attachments(agent, files)`：
     - 上限从 `files[:6]` 放宽为 `files[:12]`；
     - 根据扩展名决定本地缓存上限：视频走 `media_service.MAX_VM_VIDEO_BYTES`（150MB），其他走 `media_service.MAX_VM_ATTACHMENT_BYTES`（50MB）；
     - 去重（按归一化 `path` 去重，避免聚拢和嗅探重复下载同一文件）。
   - 新增公开辅助 `sniff_reply_vm_files(agent: Agent, text: str, existing_files: list | None = None) -> list[dict]`：
     - 从 `text` 中提取所有媒体文件名/路径（支持 `media-generation-...\.(mp4|webm|mov|png|jpg|jpeg|webp|gif)` 和 `your_files/...\.(mp4|webm|mov|png|jpg|jpeg|webp|gif|pdf)`）；
     - 过滤掉 `existing_files` 中已有的文件名；
     - 若有遗漏，调用 `muse_direct_client.list_workspace_files(agent, "your_files")` 精确匹配文件名（容错 `try/except`），返回标准 `[{"path": entry["path"], "label": entry["name"], "mime": ...}]`（最多补 6 个）。
   - `_stage_trigger_attachments(agent, trigger)`：
     - 兼容人类消息和队友 Agent 消息携带的 `attachments`（支持 `/api/media/` 落盘到目标 VM `your_files/hub_inbox/{name}`），实现跨 Agent 生图/审图/转视频媒体接力！

---

## 三、修复 `backend/app/routes/agents.py`：VM 直连下载支持 HTTP Range（206）

- 升级 `download_vm_file`（增加 `request: Request` 参数，拆一个 ≤ 35 行的 `_range_response(data, media_type, headers, range_header)` 辅助函数）：
  - 响应头始终带 `Accept-Ranges: bytes`；
  - 若无 `Range` 头：返回 `200` 全量；
  - 若有合法 `Range: bytes=start-end`（含 `bytes=0-`、`bytes=100-199`、`bytes=-500`）：返回 `206 Partial Content` + `Content-Range: bytes {start}-{end}/{total}` + `Content-Length`；
  - 若越界：返回 `416 Range Not Satisfiable` + `Content-Range: bytes */{total}`；
  - 媒体预览（视频/图片/音频）使用 `inline` 而非强制 `attachment`（仍支持 `?download=1` 强制下载），彻底解决 Safari/iOS 视频黑屏。

---

## 四、前端看片体验升级

1. **`frontend/src/components/chat/MessageAttachmentGrid.vue`**（≤ 150 行）：
   - 新增 emit：`(e: 'previewVideo', payload: { url: string; filename: string }): void`；
   - 视频卡片底部栏增加「放大播放」按钮（点击触发 `previewVideo`），图片右上角悬停增加便捷下载链接，保留全部原有功能。
2. **新增 `frontend/src/components/chat/MediaLightboxModal.vue`**（≤ 100 行）：
   - Props：`imageUrl: string | null`、`video: { url: string; filename: string } | null`；Emits：`close`；
   - 支持 Esc 关闭、遮罩点击关闭、图片高清缩放展示、视频大屏居中播放器（`max-w-[92vw] max-h-[82vh]` + `controls autoplay playsinline`）以及右上角原文件下载按钮。

---

## 五、单测 `backend/tests/test_v14_media_and_video.py`

至少覆盖：
1. `_await_rich` 收到提到 `media-generation-demo.mp4` 的文本且初始 `files=[]` 时，聚拢紧随其后的媒体事件并合并 `files`；
2. `_await_rich` 收到普通纯文本（“在吗”）时不进入等待窗口，立即返回；
3. `sniff_reply_vm_files` 从回复文本识别漏挂的 `media-generation-*.mp4`，去重已有文件，匹配 VM `your_files/` 路径；
4. `_save_vm_attachments` 支持 12 个附件且按路径去重；
5. `GET /api/agents/{id}/vm-files/download`：`Range: bytes=0-9` 返回 `206` 及正确 `Content-Range` 与 10 字节切片；越界 Range 返回 `416`；无 Range 返回 `200` + `Accept-Ranges: bytes`；
6. `_stage_trigger_attachments` 支持队友 Agent 产出的媒体消息自动上传到目标 VM `your_files/hub_inbox/`。
