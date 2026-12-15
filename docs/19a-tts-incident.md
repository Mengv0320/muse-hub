# A · P0 | 朗读 400 与提示失真

先读 [总单](19-polish-dispatch.md)。先查故障，不新增播放器、第三方 TTS 或浏览器语音替代方案。

## 已确认与未知

- 线上容器日志 `2026-12-14 07:48:32 UTC`：`POST /api/agents/3/voice/speak` 返回 Hub HTTP 400。仅能证明 Hub 未正常返回音频；不是上游状态码，不是浏览器播放拒绝的证据。
- `MessageBubble.vue` 对异常统一写死“朗读失败”；`voiceAvatarDiag.ts` 已尝试读取响应详情，但被上层丢弃。`audio.play()` 的异步拒绝也需单独处理。
- `voice_avatar_diag_service.py` 的 `_run` 把非 AppError 异常合并为 400。`error_text.py` 的 `MuseDirectError` 提示是多个链路共用的兜底；第二条提示来源未确定，不能直接与朗读合并归因。
- `voice.speak` 走 Noise 二进制请求；适配层当前发送 `text`、可选 `voice_id`，限制 1200 字。FakeGateway 返回 WAV 只能证明模拟路径。文档中 `voice.active_voice.save` 成功不代表 `voice.speak` 合成可用。

## 文件归属

- `frontend/src/components/chat/MessageBubble.vue`、`frontend/src/components/agents/AvatarIdentityCard.vue`、`frontend/src/api/voiceAvatarDiag.ts`。
- `backend/app/routes/voice_avatar_diag.py`、`backend/app/services/voice_avatar_diag_service.py`、`backend/app/services/muse_direct/voice_avatar_diag.py`。
- 只读公共 transport、error_text 和公共客户端。影响全局的调整交给 F。测试扩展 `MessageBubbleTts.spec.ts`、`test_v17_d_voice_avatar_diag.py`。

## 排查步骤

1. 在授权测试环境同一 Agent 用固定短句“你好，测试朗读”对比消息气泡和身份卡。每次只变一个条件：默认音色、已确认可用音色、短文本、长文本。记录时间、入口、HTTP 状态、脱敏错误分类、响应 MIME/字节数、耗时。不要复制真实消息、鉴权头、完整 URL、异常原文。
2. 查同时间其他失败请求，特别是总控的分项错误（HTTP 200 内也可能有 error）。若提示来自另一个操作，单独登记入口和时间，不能按同一事故处理。
3. 请求前：确认是可用的直连 Agent；核实请求体和 SDK 实际返回类型。Hub 拒绝时分别查文本、Agent 状态、登录、上游能力与传输。只按确证原因提示，不遇到 400 就要求改代理。
4. 请求后：200 空包、非音频错误体、无法解码、浏览器拒绝播放分别验证。不要将 JSON 错误包装成音频。停止操作需真正传递取消信号至请求，拒绝和停止后清理 Object URL、监听器与组件状态。
5. 现有提示位置只显示一次安全中文说明；未知原因给重试建议，不回显上游原文。保持已有接口兼容，错误分类优先沿用现有结构。

## 验收

| 操作 | 必须看到 |
|---|---|
| 点击朗读，生成期间停止，再次点击 | 首次迟到结果不播放，第二次正常，按钮能复位 |
| 权限/参数/超时/上游拒绝 | 按真实证据区分；未知不假称网络异常 |
| 200 空包、不可播放、play 拒绝 | 不假装成功，不残留播放态，不产生未处理 Promise |
| 播放中切频道或卸载 | 旧声音停止，相关资源释放 |
| 当前消息不具备原生朗读条件 | 不把请求发给其他 Agent |

交付附一张故障链表：入口 → Hub 状态 → 上游分类 → 音频 → 播放。缺少真实环境时注明哪一格未验，保留待复现说明。
