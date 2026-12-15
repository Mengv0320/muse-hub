# Subagent D 任务书：原生语音双向互动 + 动态形象与身份 + 外部渠道状态 + 归档与诊断日志

> **目标**：把原生 Muse 的“声音、形象、多端渠道、排障工具”完整接入 Hub：每条回复可原声朗读、手机/PC 可语音听写派活、展示原生动态形象与多渠道在线态、支持官方主题同步与一键导数据/诊断日志包。
> **严禁修改**：`main.py`、`FleetControlDrawer.vue`、`ChatComposer.vue`、`MessageActionBar.vue`（主 Agent 集成阶段统一挂载）。

---

## 一、后端交付物

### 1. `backend/app/services/muse_direct/voice_avatar_diag.py`
全部对照 `docs/16-muse-api-reverse.md` 与老母鸡真机样本：
- **原生语音双向**：
  - `synthesize_voice_speech(agent, text: str, voice_id: str | None = None) -> tuple[bytes, str]`：校验 `text` 非空且 ≤ 1200 字，走二进制 `gateway.request("voice.speak", body=...)`（`noiseOnly · binary`），嗅探/返回音频字节与合法 audio MIME（如 `audio/mpeg` / `audio/wav` / `audio/ogg`）。
  - `transcribe_voice_audio(agent, audio_bytes: bytes, sample_rate_hz: int = 16000) -> dict`：限制音频体积 ≤ 8 MB，校验 `sample_rate_hz in {8000, 16000, 24000, 44100, 48000}`，调用 `voice.dictation`（`path_params={"sample_rate_hz": str(sample_rate_hz)}`）返回转写文本 `{text, raw}`。
- **原生身份、形象、渠道与主题**：
  - `get_native_profile_bundle(agent) -> dict`：同一次 `_session` 隔离容错读取：
    - `identity`（真机已验证：`name`/`tagline`/`description`/`updated_ms`）
    - `avatar.assets`（真机已验证：`revision`/`avatar.display_id`/`active_id`/`features`）
    - `channels.status`（真机已验证：`channels: [{provider, enabled, linked, running, status}]`）
    - `chat.themes`（真机已验证：`selected_theme_id`/`order`/`options`）
  - `set_chat_theme(agent, theme_id: str) -> dict`：先校验 `theme_id` 在 `chat.themes` 的 `order` 列表中，再调 `chat.themes.set`。
- **数据归档与排障诊断**：
  - `export_agent_dyi(agent) -> tuple[bytes, str]`：调 `gateway.request("dyi.export", body=None, timeout=180)`（注意 `requestBody: empty`，禁止传 body！）。
  - `create_and_download_bug_report(agent) -> tuple[bytes, str]`：调 `bug_report_logs.create` 拿到 `file_id`，再走二进制 `gateway.request("bug_report_logs.download", path_params={"file_id": clean}, timeout=120)`。

### 2. `backend/app/services/voice_avatar_diag_service.py` 与 `backend/app/routes/voice_avatar_diag.py`
路由前缀 `/api`，全挂 `Depends(require_admin)`，二进制下载强制 `Content-Disposition: attachment` + `X-Content-Type-Options: nosniff`：
- `POST /api/agents/{agent_id}/voice/speak`（返回音频流）
- `POST /api/agents/{agent_id}/voice/dictation`（接收 `UploadFile` 音频 ≤ 8 MB，返回 `{text}`）
- `GET /api/agents/{agent_id}/native-profile`（聚合 identity + avatar + channels + themes）
- `POST /api/agents/{agent_id}/chat-theme`
- `POST /api/agents/{agent_id}/diagnostics/dyi-export`（写审计日志，返回压缩包下载）
- `POST /api/agents/{agent_id}/diagnostics/bug-report`（写审计日志，返回诊断包下载）

---

## 二、前端交付物（每个 `.vue` ≤ 300 行，移动端友好，禁用 emoji）

1. **`frontend/src/api/voiceAvatarDiag.ts`**：完整 TS 类型、音频 Blob 播放工具与下载工具。
2. **`frontend/src/components/chat/VoiceDictationButton.vue`**：
   - 嵌入聊天输入框的麦克风按钮（移动端触控 ≥ 40px）；
   - 使用浏览器 `MediaRecorder` 录音，松开/再次点击自动上传至 `/voice/dictation` 转成文字并 `emit('transcribed', text)` 插入输入框；浏览器不支持麦克风或权限被拒时给清晰中文提示。
3. **`frontend/src/components/agents/AgentNativeProfilePane.vue`**：
   - 挂载在「全军团统一总控」的「原生档案与诊断」区域；
   - 展示：Meta 原生身份卡（`name`/`tagline`）、官方形象资产状态、外部渠道在线矩阵（WhatsApp / Peer 等）、8 套官方主题色卡一键切换，以及「导出个人数据归档 (DYI)」「生成 VM 诊断日志包」两个运维按钮（带加载态与确认）。

---

## 三、单测交付物（`backend/tests/test_v17_voice_avatar_diag.py`）

必须覆盖：
1. `voice.speak` 超过 1200 字或空文本返回 400；正常返回音频字节；
2. `voice.dictation` 校验 `path_params={"sample_rate_hz": ...}`，超 8 MB 返回 413；
3. `get_native_profile_bundle` 按真机样本解析 `identity`/`avatar.assets`/`channels.status`/`chat.themes`，单分区失败不影响其他分区；
4. `dyi.export` 校验 `body=None` 且响应头含 `Content-Disposition: attachment` 与 `X-Content-Type-Options: nosniff`；
5. 非管理员全部返回 401/403。
