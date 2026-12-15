# Muse 接口 API 逆向报告

- 分析对象：`muse_cli` 0.3.32（`backend/.venv/Lib/site-packages/muse_cli`）
- 分析方式：静态还原 `gateway.py` / `bridge.py` / `routes.json`，运行期实例化真实 gateway 验证
- 证据等级：协议常量、字段名、服务 ID、路由表均为源码直读（可直接复现）；实际响应体以真机调用为准，见文末「验证记录」

## 一、两层 API 结构

Muse 的接口不是单一 REST 服务，而是「控制面 HTTPS + 数据面加密隧道」两层。

### 1. 控制面：`https://muse.ai/api/*`（普通 HTTPS）

| 端点 | 方法 | 入参 | 出参 | 作用 |
| --- | --- | --- | --- | --- |
| `/api/auth/check` | POST | Cookie | `{access_token}` | 用浏览器 cookie 换 access token |
| `/api/session` | GET | Cookie | `{vm_id, ...}` | 定位用户专属 VM；VM 掉线时返回 `{status:"unavailable", vm_resolution_issue:{kind:"retryable"}}` |
| `/api/hatch/token` | POST | Cookie + `Authorization: Bearer <access_token>` + `{vm_id}` | `{token}` | 换 gateway hatch token（一次性，进 WebSocket URL） |
| `/api/hatch/vm/wake` | POST | Cookie + Bearer + `{vm_id, retry_count}` | HTTP status + JSON | 唤醒休眠 VM（休眠 VM 的 WS 会先回 502） |
| `/api/hatch/voice/voyager-token` | POST | Cookie | `{token}` | Dictation（语音转写）WebSocket 短时令牌 |

鉴权链：

```
浏览器 cookie（含 hatch_sess）
   ├─ POST /api/auth/check      → access_token
   ├─ GET  /api/session         → vm_id
   └─ POST /api/hatch/token     → hatch_token（带 Bearer access_token）
                                   ↓
                     wss://hatch.metaaivm.com/v1/noise
                        ?vm_id=<vm_id>
                        &auth_token=<hatch_token>
                        &app_id=hatch-web
```

- 令牌缓存 15 分钟（`tokens.json`，0600）；被拒即重取。
- 所有控制面请求走 `curl_cffi` + `impersonate="chrome"`（JA3/TLS 指纹伪装）。
- cookie 存储：`~/.config/muse-cli/cookies.txt`，三种格式都解析（`a=b; c=d` 行、`{"cookies":{...}}` JSON、Netscape jar）。

### 2. 数据面：`wss://hatch.metaaivm.com/v1/noise`（Noise 加密 RPC）

不是 HTTP over WS，而是自定义二进制帧协议：

```
WebSocket 文本/二进制
  └─ Noise_XX_25519_AESGCM_SHA256 加密（NoiseConnection, initiator, 随机静态密钥对）
       └─ NoiseTransportFrame { chunk_id:int64, chunk_index:int32, total_chunks:int32, payload:bytes }
            └─ ServiceRequest { service:int32, payload:bytes }
                 └─ ServiceFrame { stream_id:int32, kind: oneof{request, response, body_chunk, reset} }
                      └─ ApplicationRequest { verb:string, path:string, body:bytes, end_body:bool,
                                              headers: repeated {key, value} }
```

关键点：

- Noise 握手 3 帧（XX 模式：→e, ←e,ee,s,es, →s,se）。
- 单条 Noise 消息上限 65535 字节，超过则按 `chunk_id` 分片，接收端拼完才算一个 `ServiceResponse`。
- `stream_id` 是请求编号（从 1 递增），响应按 `stream_id` 回关；乱序/交错的响应靠它路由。
- 二进制大响应走 `body_chunk` 帧续传，直到 `end_body=true`。
- 错误走 `reset` 帧：`{code, reason}`。

### 3. 服务 ID 表（`SERVICE_IDS`）

| service | id | 用途 |
| --- | --- | --- |
| daemon | 0 | 默认服务，绝大多数 `/api/*` 路由 |
| sentinel | 1 | 安全/红队/审计类 |
| vault | 2 | 密钥、迁移、凭据 |
| authd | 3 | 认证相关 |
| ssh_access | 4 | SSH 访问 |
| yolk | 5 | 运行时/任务执行（路径常带 `/yolk/v1/` 前缀） |

路由记录里的 `service` 字段决定装进哪个 `ServiceRequest.service`；缺省归 daemon。

## 二、请求构造规则

`Gateway._open()` 的确定性行为（可视为接口契约）：

1. **路径占位符**：`{name}` 用 `quote(v)` 填充；`{*name}` 视为通配段，保留 `/`；未填完的占位符直接 `ValueError`。
2. **query**：`urlencode(doseq=True)`，`None` 值丢弃；列表变重复键（`gender=F&gender=M`）。
3. **body**：`requestBody == "empty"` 的路由强制 `body=None`；GET 路由若传 dict body，会被并入 query 后清空 body。
4. **默认头**：每次请求必带 `x-request-id: <uuid4>`；有 body 时补 `content-type: application/json`；`voice.calls.media_endpoint` / `voice.calls.join` / `voice.end_call` 额外带 `x-app-id: hatch-web`。
5. **超时**：路由自带 `requestTimeoutMs`（缺省 30s）。
6. **响应包装**：`call_json()` 会剥掉 `{"ok":true,"result":...}` 外壳只返回 `result`；`{"ok":false,"error":{...}}` 直接抛 `GatewayError(-1, ...)`。

## 三、错误语义

- 传输层失败：`GatewayError(status, payload)`，`status` 是 VM 内部 HTTP 状态码；`-1` 表示「网关侧语义错误/流被重置」。
- 业务错误体形如 `{"ok":false,"error":{"code":"...","message":"..."}}`；`bridge.server_reason()` 提取 `(code, message)`。
- 特例：`404 + code=email_upstream_rejected` 时，`message` 本身是 JSON 字符串，内层 `{"type":"emailMailboxNotFound"}` 会被提升为独立错误码 `emailMailboxNotFound`。
- CLI 到调用方的错误分类（`error_of`）：`bad_request` / `auth` / `not_found` / `gateway` / `timeout` / `internal`。
- `AuthError` 只在控制面拿不到 token 时出现（cookie 过期），语义是「重新导出 cookie」，不是 VM 侧权限问题。

## 四、路由表（457 条）

字段：`method` = RPC 名；`http` + `path` = 在 VM 内部等价 HTTP 语义；`requestBody: empty` 表示禁止 body；`noiseOnly: true` 表示该路由只能走 Noise 隧道（不能直接打 VM 的 HTTPS 边缘）；`service` 非 daemon 时需路由到对应服务。

共 **457** 条，按 RPC 命名空间分组。


### peers（39 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `peers.activity.dismiss` | POST | `/peers/activity/{activity_id}/dismiss` | 无 body · noiseOnly · svc:daemon |
| `peers.activity.list` | GET | `/peers/activity` | noiseOnly · svc:daemon |
| `peers.avatar` | GET | `/peers/{muse_id}/avatar/{sha256}` | noiseOnly · svc:daemon · binary |
| `peers.connections.connect` | POST | `/peers/connections/{connection_id}/connect` | 无 body · noiseOnly · svc:daemon |
| `peers.connections.disconnect` | POST | `/peers/connections/{connection_id}/disconnect` | 无 body · noiseOnly · svc:daemon |
| `peers.connections.get` | GET | `/peers/connections/{connection_id}` | noiseOnly · svc:daemon |
| `peers.connections.list` | GET | `/peers/connections` | noiseOnly · svc:daemon |
| `peers.connections.related` | GET | `/peers/connections/{connection_id}/related` | noiseOnly · svc:daemon |
| `peers.connections.resources` | GET | `/peers/connections/{connection_id}/resources` | noiseOnly · svc:daemon |
| `peers.disconnect` | DELETE | `/peers/{muse_id}?relationship_generation_id={relationship_generation_id}&relationship_revision={relationship_revision}&relationship_started_at_ms={relationship_started_at_ms}&request_expires_at_ms={request_expires_at_ms}` | 无 body · noiseOnly · svc:daemon |
| `peers.discretion.write` | POST | `/fs/write` | noiseOnly |
| `peers.groupPicture` | GET | `/peers/{connection_id}/photo/{sha256}` | noiseOnly · svc:daemon · binary |
| `peers.inbox.acceptById` | POST | `/peers/inbox/{delivery_id}/accept` | 无 body · noiseOnly · svc:daemon |
| `peers.inbox.decline` | POST | `/peers/inbox/decline` | noiseOnly · svc:daemon |
| `peers.inbox.deliver` | POST | `/peers/inbox/deliver` | noiseOnly · svc:daemon |
| `peers.inbox.list` | GET | `/peers/inbox` | noiseOnly · svc:daemon |
| `peers.invites.accept` | POST | `/peers/invites/accept` | noiseOnly · svc:daemon |
| `peers.invites.create` | POST | `/peers/invites` | noiseOnly · svc:daemon |
| `peers.invites.decline` | POST | `/peers/invites/decline` | noiseOnly · svc:daemon |
| `peers.invites.delivery` | POST | `/peers/invites/{invite_id}/delivery` | noiseOnly · svc:daemon |
| `peers.invites.link` | GET | `/peers/invites/{invite_id}/link` | noiseOnly · svc:daemon |
| `peers.invites.list` | GET | `/peers/invites` | noiseOnly · svc:daemon |
| `peers.invites.open` | POST | `/peers/invites/open` | noiseOnly · svc:daemon |
| `peers.invites.opened` | GET | `/peers/invites/opened` | noiseOnly · svc:daemon |
| `peers.invites.revoke` | DELETE | `/peers/invites/{invite_id}` | 无 body · noiseOnly · svc:daemon |
| `peers.list` | GET | `/peers` | noiseOnly · svc:daemon |
| `peers.photo` | GET | `/peers/{muse_id}/photo/{sha256}` | noiseOnly · svc:daemon · binary |
| `peers.requests.confirm` | POST | `/peers/requests/{relationship_generation_id}/confirm` | 无 body · noiseOnly · svc:daemon |
| `peers.requests.list` | GET | `/peers/requests` | noiseOnly · svc:daemon |
| `peers.requests.sas` | GET | `/peers/requests/{relationship_generation_id}/sas` | noiseOnly · svc:daemon |
| `peers.requests.sas.confirm` | POST | `/peers/requests/{relationship_generation_id}/sas/confirm` | noiseOnly · svc:daemon |
| `peers.reset_conversation` | POST | `/peers/{muse_id}/reset_conversation` | noiseOnly · svc:daemon |
| `peers.rules.delete` | DELETE | `/peers/{muse_id}/rules/{rule_id}` | 无 body · noiseOnly · svc:daemon |
| `peers.rules.list` | GET | `/peers/{muse_id}/rules` | noiseOnly · svc:daemon |
| `peers.shared.target` | GET | `/peers/shared/{share_id}/target` | noiseOnly · svc:daemon |
| `peers.status` | GET | `/peers/status` | noiseOnly · svc:daemon |
| `peers.suggestions` | GET | `/peers/suggestions` | noiseOnly · svc:daemon |
| `peers.suggestions.search` | POST | `/peers/suggestions/search` | noiseOnly · svc:daemon |
| `peers.update` | PATCH | `/peers/{muse_id}` | noiseOnly · svc:daemon |

### spaces（32 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `spaces.audience.get` | GET | `/spaces/share/{slug}/audience` |  |
| `spaces.audience.set` | POST | `/spaces/share/{slug}/audience/update` |  |
| `spaces.cvm.get` | GET | `/spaces/cvm/{slug}/{*subpath}` | binary |
| `spaces.cvm.post` | POST | `/spaces/cvm/{slug}/{*subpath}` | binary |
| `spaces.cvm.render` | GET | `/spaces/cvm/{slug}/` | binary |
| `spaces.debug.invocation` | GET | `/spaces/{slug}/debug/invocations/{invocation_id}` |  |
| `spaces.debug.invocations` | GET | `/spaces/{slug}/debug/invocations` |  |
| `spaces.debug.log` | GET | `/spaces/{slug}/debug/log` |  |
| `spaces.debug.summary` | GET | `/spaces/{slug}/debug/summary` |  |
| `spaces.delete` | DELETE | `/spaces/v2/{slug}` |  |
| `spaces.export_html` | GET | `/spaces/{slug}/export.html` | binary |
| `spaces.glyph` | GET | `/api/spaces/icons/{asset}` | binary |
| `spaces.list` | GET | `/spaces/v2` |  |
| `spaces.owned.delete` | DELETE | `/spaces/v2/{slug}?source=space` |  |
| `spaces.rename` | POST | `/spaces/rename` |  |
| `spaces.save` | POST | `/spaces/v2/{slug}/save` |  |
| `spaces.saved.delete` | DELETE | `/spaces/v2/{slug}?source=saved_space` |  |
| `spaces.share` | POST | `/spaces/share/{slug}` |  |
| `spaces.share.fix` | POST | `/spaces/share/{slug}/fix` |  |
| `spaces.share.review` | GET | `/spaces/share/{slug}/review` |  |
| `spaces.share.settings` | GET | `/spaces/share/{slug}/settings` |  |
| `spaces.share.settings.save` | POST | `/spaces/share/{slug}/settings` |  |
| `spaces.share.status` | GET | `/spaces/share/{slug}` |  |
| `spaces.share.template.publish` | POST | `/api/spaces/share/{slug}/template` | noiseOnly |
| `spaces.share.template.tables` | POST | `/api/spaces/share/{slug}/template/tables` | noiseOnly |
| `spaces.share.template.withdraw` | DELETE | `/api/spaces/share/{slug}/template` | noiseOnly |
| `spaces.sharing.settings` | GET | `/spaces/share/{slug}/settings` |  |
| `spaces.side_chat.get` | GET | `/api/spaces/{space_id}/side-chat` | noiseOnly |
| `spaces.side_chat.set` | PUT | `/api/spaces/{space_id}/side-chat` | noiseOnly |
| `spaces.subscribe` | POST | `/spaces/subscribe` | noiseOnly · stream:subscription |
| `spaces.templates.card` | POST | `/api/spaces/templates/card` | noiseOnly |
| `spaces.unshare` | DELETE | `/spaces/share/{slug}` |  |

### voice（25 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `voice.active_voice` | GET | `/api/voice/active-voice` |  |
| `voice.active_voice.save` | POST | `/api/voice/active-voice` |  |
| `voice.announcement` | GET | `/api/voice/announcement` |  |
| `voice.available_voices` | GET | `/api/voice/available-voices` |  |
| `voice.avatar_video.prepare` | POST | `/api/voice/avatar-video/prepare` | noiseOnly |
| `voice.calls.join` | POST | `/voice/calls/join` |  |
| `voice.calls.media_endpoint` | GET | `/api/voice/calls/media-endpoint` |  |
| `voice.calls.user_speech` | POST | `/api/voice/calls/user-speech` |  |
| `voice.catalog` | GET | `/api/voice/catalog` |  |
| `voice.catalog_filters` | GET | `/api/voice/catalog/filters` |  |
| `voice.companion_models` | GET | `/api/voice/companion-models` |  |
| `voice.custom_voices.delete` | DELETE | `/api/voice/custom-voices/{saved_voice_id}` | 无 body |
| `voice.custom_voices.list` | GET | `/api/voice/custom-voices` |  |
| `voice.custom_voices.rename` | PATCH | `/api/voice/custom-voices/{saved_voice_id}` |  |
| `voice.dictation` | POST | `/api/voice/dictation?sample_rate_hz={sample_rate_hz}` | noiseOnly |
| `voice.end_call` | POST | `/api/voice/end-call` |  |
| `voice.onboarding.reset` | POST | `/api/voice/onboarding/reset` |  |
| `voice.pipeline_profiles` | GET | `/api/voice/pipeline-profiles` |  |
| `voice.s2s_prompts` | GET | `/api/voice/s2s-prompts` |  |
| `voice.select_companion_model` | POST | `/api/voice/companion-model` |  |
| `voice.select_pipeline_profile` | POST | `/api/voice/pipeline-profile` |  |
| `voice.select_s2s_prompt` | POST | `/api/voice/s2s-prompt` |  |
| `voice.speak` | POST | `/api/voice/speak` | noiseOnly · binary |
| `voice.start_call` | POST | `/api/voice/start-call` |  |
| `voice.user_speech_started` | POST | `/api/voice/user-speech-started` |  |

### egress（21 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `egress.approval` | GET | `/approvals/{approval_id}` | svc:sentinel |
| `egress.approval.decide` | POST | `/approvals/{approval_id}/decide` | svc:sentinel |
| `egress.approval.edit_message` | POST | `/approvals/{approval_id}/edit-message` | svc:sentinel |
| `egress.approval.editable_message` | GET | `/approvals/{approval_id}/editable-message` | svc:sentinel |
| `egress.approval.history` | GET | `/approvals/history` | svc:sentinel |
| `egress.approvals` | GET | `/approvals` | svc:sentinel |
| `egress.permissions` | GET | `/permissions` | svc:sentinel |
| `egress.permissions.active` | GET | `/permissions/active` | svc:sentinel |
| `egress.permissions.active.update` | PATCH | `/permissions/active` | svc:sentinel |
| `egress.permissions.connector` | PATCH | `/permissions/connectors/{connector}` | svc:sentinel |
| `egress.permissions.connector.reset` | DELETE | `/permissions/connectors/{connector}` | svc:sentinel |
| `egress.permissions.hitl` | PATCH | `/permissions/hitl` | svc:sentinel |
| `egress.permissions.hitl.snooze.delete` | DELETE | `/permissions/hitl/snooze` | svc:sentinel |
| `egress.permissions.mitm` | PATCH | `/permissions/mitm` | svc:sentinel |
| `egress.permissions.network_rules` | PATCH | `/permissions/network-rules` | svc:sentinel |
| `egress.permissions.reset` | POST | `/permissions/reset` | svc:sentinel |
| `egress.permissions.revoke` | POST | `/permissions/revoke` | svc:sentinel |
| `egress.permissions.scoped` | GET | `/permissions/scopes/{scope_type}/{scope_id}` | svc:sentinel |
| `egress.permissions.scoped.update` | PATCH | `/permissions/scopes/{scope_type}/{scope_id}` | svc:sentinel |
| `egress.permissions.sni_rejection` | PATCH | `/permissions/sni-rejection` | svc:sentinel |
| `egress.permissions.tproxy` | PATCH | `/permissions/tproxy` | svc:sentinel |

### email（19 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `email.attachment.get` | GET | `/api/email/messages/{message_id}/attachments/{index}` | noiseOnly · svc:daemon |
| `email.mailbox.address_availability` | GET | `/api/email/mailbox/address-availability` | noiseOnly · svc:daemon |
| `email.mailbox.create` | POST | `/api/email/mailbox` | noiseOnly · svc:daemon |
| `email.mailbox.delete` | DELETE | `/api/email/mailbox` | 无 body · noiseOnly · svc:daemon |
| `email.mailbox.get` | GET | `/api/email/mailbox` | noiseOnly · svc:daemon |
| `email.mailbox.setup` | GET | `/api/email/mailbox/setup` | noiseOnly · svc:daemon |
| `email.mailbox.setup.end` | POST | `/api/email/mailbox/setup/end` | 无 body · noiseOnly · svc:daemon |
| `email.mailbox.update` | PATCH | `/api/email/mailbox` | noiseOnly · svc:daemon |
| `email.messages.delete` | DELETE | `/api/email/messages/{message_id}` | 无 body · noiseOnly · svc:daemon |
| `email.messages.get` | GET | `/api/email/messages/{message_id}` | noiseOnly · svc:daemon |
| `email.owner_candidates.list` | GET | `/api/email/owner-candidates` | noiseOnly · svc:daemon |
| `email.owner_challenges.create` | POST | `/api/email/owners/challenges` | noiseOnly · svc:daemon |
| `email.owner_challenges.verify` | POST | `/api/email/owners/challenges/{challenge_id}/verify` | noiseOnly · svc:daemon |
| `email.owners.list` | GET | `/api/email/owners` | noiseOnly · svc:daemon |
| `email.owners.revoke` | DELETE | `/api/email/owners/{owner_id}` | 无 body · noiseOnly · svc:daemon |
| `email.settings.get` | GET | `/api/email/settings` | noiseOnly · svc:daemon |
| `email.settings.update` | PATCH | `/api/email/settings` | noiseOnly · svc:daemon |
| `email.threads.get` | GET | `/api/email/threads/{thread_id}` | noiseOnly · svc:daemon |
| `email.threads.list` | GET | `/api/email/threads` | noiseOnly · svc:daemon |

### connectors（18 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `connectors.accounts` | GET | `/connectors/{id}/accounts` |  |
| `connectors.accounts_link` | POST | `/connectors/{id}/accounts/link?capabilities={capabilities}` |  |
| `connectors.accounts_reconnect` | POST | `/connectors/{id}/accounts/{account_id}/reconnect` |  |
| `connectors.accounts_unlink` | POST | `/connectors/{id}/accounts/{account_id}/unlink` |  |
| `connectors.connect` | POST | `/connectors/{id}/connect` |  |
| `connectors.connect_info` | GET | `/connectors/{id}/connect/info` |  |
| `connectors.disconnect` | POST | `/connectors/{id}/disconnect` |  |
| `connectors.get` | GET | `/connectors/{id}` |  |
| `connectors.homepage` | GET | `/connectors/homepage` |  |
| `connectors.list` | GET | `/connectors` |  |
| `connectors.permissions` | GET | `/connectors/{id}/permissions` |  |
| `connectors.reconnect` | POST | `/connectors/{id}/reconnect` |  |
| `connectors.scope_link` | POST | `/connectors/{id}/scopes/{method}/link` |  |
| `connectors.scope_status` | POST | `/connectors/{id}/scopes/{method}/status` |  |
| `connectors.webhook_setup_cancel` | POST | `/connectors/{id}/webhooks/setups/{binding_id}/cancel` |  |
| `connectors.webhook_setup_retry` | POST | `/connectors/{id}/webhooks/setups/{binding_id}/retry` |  |
| `connectors.webhook_setup_start` | POST | `/connectors/{id}/webhooks/{source_id}/setup` |  |
| `connectors.webhooks` | GET | `/connectors/{id}/webhooks` |  |

### chat（16 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `chat.cancel` | POST | `/chat/cancel` | noiseOnly |
| `chat.delete_message` | POST | `/api/chat/delete-message` | noiseOnly |
| `chat.delete_turn` | POST | `/api/chat/delete-turn` | noiseOnly |
| `chat.history` | GET | `/chat/history` |  |
| `chat.history_window` | GET | `/chat/history-window` | noiseOnly |
| `chat.mark_seen` | POST | `/api/chat/{thread_id}/seen` |  |
| `chat.message_get` | GET | `/chat/message` | noiseOnly |
| `chat.poke` | POST | `/chat/poke` |  |
| `chat.search` | GET | `/chat/search` | noiseOnly |
| `chat.stream` | POST | `/chat/stream` | noiseOnly · stream:subscription |
| `chat.stream_events` | POST | `/chat/stream-events` | noiseOnly · stream:subscription |
| `chat.subscribe` | POST | `/chat/subscribe` | noiseOnly · stream:subscription |
| `chat.sxs.select` | POST | `/api/chat/sxs/select` |  |
| `chat.themes` | GET | `/api/chat/themes` |  |
| `chat.themes.set` | POST | `/api/chat/themes/set` |  |
| `chat.unread_count` | GET | `/chat/unread-count` |  |

### feed（16 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `feed.infinite` | GET | `/api/feed/infinite` | noiseOnly · stream:records |
| `feed.list` | GET | `/api/feed` |  |
| `feed.prompt.get` | GET | `/api/feed/prompt` |  |
| `feed.prompt.update` | PATCH | `/api/feed/prompt` |  |
| `feed.prompts.delete` | DELETE | `/api/feed/prompts/{prompt_id}` |  |
| `feed.regenerate` | POST | `/api/feed/regenerate` |  |
| `feed.reorder` | POST | `/api/feed/reorder` |  |
| `feed.search` | GET | `/api/feed/search` |  |
| `feed.social_source_icon` | GET | `/api/feed/social-source-icon/{source}` | binary |
| `feed.status` | GET | `/api/feed/status` |  |
| `feed.unit` | GET | `/api/feed/units/{unit_id}` |  |
| `feed.unit.delete` | DELETE | `/api/feed/units/{unit_id}` |  |
| `feed.unit.media` | GET | `/api/feed/units/{unit_id}/media/{handle}` | binary |
| `feed.unit.reaction` | POST | `/api/feed/units/{unit_id}/reaction` |  |
| `feed.unit.tap` | POST | `/api/feed/units/{unit_id}/tap` |  |
| `feed.units.seen` | POST | `/api/feed/units/seen` |  |

### fs（15 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `fs.delete` | POST | `/fs/delete` |  |
| `fs.export` | POST | `/fs/export` | binary |
| `fs.library` | POST | `/fs/library` |  |
| `fs.list` | POST | `/fs/list` |  |
| `fs.mkdir` | POST | `/fs/mkdir` |  |
| `fs.raw` | GET | `/fs/raw/{*path}` | binary |
| `fs.read` | POST | `/fs/read` |  |
| `fs.reads` | POST | `/fs/reads` |  |
| `fs.rename` | POST | `/fs/rename` |  |
| `fs.search` | POST | `/fs/search` |  |
| `fs.stat` | POST | `/fs/stat` |  |
| `fs.stats` | POST | `/fs/stats` |  |
| `fs.subscribe` | POST | `/api/fs/subscribe` | noiseOnly · stream:subscription |
| `fs.thumbnail` | GET | `/fs/thumbnail/{*path}` | binary |
| `fs.write` | POST | `/fs/write` |  |

### shared_agents（15 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `shared_agents.capabilities` | GET | `/shared-agents/capabilities` |  |
| `shared_agents.create` | POST | `/shared-agents/create-idempotent` |  |
| `shared_agents.definition` | GET | `/shared-agents/{shared_agent_id}/definition` |  |
| `shared_agents.definition.update` | PATCH | `/shared-agents/{shared_agent_id}/definition` |  |
| `shared_agents.delete` | DELETE | `/shared-agents/{shared_agent_id}` |  |
| `shared_agents.detail` | GET | `/shared-agents/{shared_agent_id}` |  |
| `shared_agents.identity.update` | PATCH | `/shared-agents/{shared_agent_id}/identity` |  |
| `shared_agents.list` | GET | `/shared-agents` |  |
| `shared_agents.remote.open` | POST | `/api/shared-agents/remote/open` | noiseOnly · stream:subscription |
| `shared_agents.remote.send` | POST | `/api/shared-agents/remote/send` | noiseOnly |
| `shared_agents.shares.conversation` | GET | `/shared-agents/{shared_agent_id}/shares/{share_id}/conversation` |  |
| `shared_agents.shares.create` | POST | `/shared-agents/{shared_agent_id}/shares` |  |
| `shared_agents.shares.list` | GET | `/shared-agents/{shared_agent_id}/shares` |  |
| `shared_agents.shares.revoke` | POST | `/shared-agents/{shared_agent_id}/shares/{share_id}/revoke` |  |
| `shared_agents.state.update` | PATCH | `/shared-agents/{shared_agent_id}/state` |  |

### browser_task（14 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `browser_task.clipboard.copy` | POST | `/api/browser-task/{task_id}/clipboard/copy` | noiseOnly |
| `browser_task.clipboard.paste` | POST | `/api/browser-task/{task_id}/clipboard/paste` | noiseOnly |
| `browser_task.clipboard.readiness` | POST | `/api/browser-task/{task_id}/clipboard/readiness` | noiseOnly |
| `browser_task.close` | POST | `/api/browser-task/{task_id}/close` |  |
| `browser_task.end_and_release` | POST | `/api/browser-task/{task_id}/end-and-release` |  |
| `browser_task.get` | GET | `/api/browser-task/{task_id}` |  |
| `browser_task.heartbeat` | POST | `/api/browser-task/{task_id}/heartbeat` |  |
| `browser_task.lease_info` | GET | `/api/browser-task/{task_id}/lease` |  |
| `browser_task.present` | POST | `/api/browser-task/{task_id}/present` |  |
| `browser_task.refresh_environment` | POST | `/api/browser-task/{task_id}/refresh-environment` |  |
| `browser_task.release` | POST | `/api/browser-task/{task_id}/release` |  |
| `browser_task.stop` | POST | `/api/browser-task/{task_id}/stop` |  |
| `browser_task.takeover` | POST | `/api/browser-task/{task_id}/takeover` |  |
| `browser_task.viewer` | PATCH | `/api/browser-task/{task_id}/viewer` | noiseOnly · svc:daemon |

### peerSpaces（14 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `peerSpaces.accessRequest` | POST | `/peer-spaces/by-id/{host_muse}/{space_id}/_access_request` | noiseOnly · svc:daemon |
| `peerSpaces.asset` | GET | `/peer-spaces/{host_muse}/{slug}/{*subpath}` | noiseOnly · svc:daemon · binary |
| `peerSpaces.collaborators.get` | GET | `/peer-spaces/collaborators/{slug}` | noiseOnly · svc:daemon |
| `peerSpaces.collaborators.set` | PUT | `/peer-spaces/collaborators/{slug}` | noiseOnly · svc:daemon |
| `peerSpaces.document` | GET | `/peer-spaces/{host_muse}/{slug}/` | noiseOnly · svc:daemon · binary |
| `peerSpaces.export_html` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/export.html` | noiseOnly · svc:daemon · binary |
| `peerSpaces.get` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/{*subpath}` | noiseOnly · svc:daemon · binary |
| `peerSpaces.invited.get` | GET | `/peer-spaces/invited/{host_muse}/{space_id}` | noiseOnly · svc:daemon |
| `peerSpaces.members` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/_members` | noiseOnly · svc:daemon |
| `peerSpaces.post` | POST | `/peer-spaces/by-id/{host_muse}/{space_id}/{*subpath}` | noiseOnly · svc:daemon · binary |
| `peerSpaces.share` | POST | `/peer-spaces/share` | noiseOnly · svc:daemon |
| `peerSpaces.sharedWithMe.list` | GET | `/peer-spaces/shared-with-me` | noiseOnly · svc:daemon |
| `peerSpaces.shares.list` | GET | `/peer-spaces/shares/{slug}` | noiseOnly · svc:daemon |
| `peerSpaces.unshare` | POST | `/peer-spaces/unshare` | noiseOnly · svc:daemon |

### artifacts（11 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `artifacts.fetch_url` | GET | `/artifacts/fetch_url` |  |
| `artifacts.list` | GET | `/api/artifacts` |  |
| `artifacts.participation.get` | GET | `/api/artifacts/participation` | noiseOnly |
| `artifacts.participation.update` | POST | `/api/artifacts/participation` | noiseOnly |
| `artifacts.pin` | POST | `/api/artifacts/pin` | noiseOnly |
| `artifacts.placement.set` | POST | `/api/artifacts/placement` | noiseOnly |
| `artifacts.remove` | POST | `/artifacts/remove` |  |
| `artifacts.save` | POST | `/api/artifacts/save` | noiseOnly |
| `artifacts.share` | POST | `/artifacts/share` |  |
| `artifacts.slides.rebuild` | POST | `/api/artifacts/slides/rebuild` | noiseOnly |
| `artifacts.subscribe` | POST | `/api/artifacts/subscribe` | noiseOnly · stream:subscription |

### credentials（11 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `credentials.capture` | POST | `/v1/credentials/capture` | noiseOnly · svc:authd |
| `credentials.capture.external_provider.fulfill` | POST | `/v1/credentials/capture/external-provider/fulfill` | noiseOnly · svc:authd |
| `credentials.capture.external_provider.request` | POST | `/v1/credentials/capture/external-provider/request` | noiseOnly · svc:authd |
| `credentials.capture.update` | PUT | `/v1/credentials/capture` | noiseOnly · svc:authd |
| `credentials.catalog` | GET | `/v1/credentials/catalog` | noiseOnly · svc:authd |
| `credentials.catalog.delete` | POST | `/v1/credentials/catalog/delete` | noiseOnly · svc:authd |
| `credentials.catalog.details` | GET | `/v1/credentials/catalog/details` | noiseOnly · svc:authd |
| `credentials.catalog.update` | POST | `/v1/credentials/catalog/update` | noiseOnly · svc:authd |
| `credentials.delete` | POST | `/v1/credentials/delete` | svc:authd |
| `credentials.list` | GET | `/v1/credentials/list` | svc:authd |
| `credentials.register` | POST | `/v1/credentials/register` | svc:authd |

### api（9 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `api.idea-cards.debug` | GET | `/api/idea-cards/{ideaCardId}/debug` |  |
| `api.idea-cards.detail` | GET | `/api/idea-cards/{ideaCardId}` |  |
| `api.idea-cards.execute` | POST | `/api/idea-cards/{ideaCardId}/execute` |  |
| `api.idea-cards.list` | GET | `/api/idea-cards` |  |
| `api.idea-cards.share` | POST | `/api/idea-cards/{ideaCardId}/share` | noiseOnly |
| `api.idea-cards.share-preview` | GET | `/api/idea-cards/{ideaCardId}/share-preview` | noiseOnly |
| `api.ideas.engagement` | POST | `/api/ideas/{id}/engagement` |  |
| `api.ideas.feedback` | POST | `/api/ideas/{id}/feedback` |  |
| `api.ideas.reset` | POST | `/api/ideas/reset` |  |

### onboarding（9 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `onboarding.complete` | POST | `/onboarding/complete` |  |
| `onboarding.identity` | GET | `/onboarding/identity` |  |
| `onboarding.identity.set` | POST | `/onboarding/identity` |  |
| `onboarding.pages.start` | POST | `/onboarding/pages` |  |
| `onboarding.questions` | GET | `/onboarding/questions` |  |
| `onboarding.reset` | POST | `/onboarding/reset` |  |
| `onboarding.state` | GET | `/onboarding` |  |
| `onboarding.tasks` | GET | `/onboarding/tasks` |  |
| `onboarding.variants` | GET | `/api/onboarding/variants` |  |

### browser（8 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `browser.cookies.clear` | POST | `/api/browser/cookies/clear` | noiseOnly |
| `browser.debug_access.get` | GET | `/api/browser/debug-access` | noiseOnly |
| `browser.lease` | POST | `/api/browser/lease` |  |
| `browser.lease_overrides.get` | GET | `/api/browser/lease-overrides` | noiseOnly |
| `browser.lease_overrides.release` | POST | `/api/browser/lease-overrides/release` | noiseOnly |
| `browser.lease_overrides.set` | PATCH | `/api/browser/lease-overrides` | noiseOnly |
| `browser.local_testing.get` | GET | `/api/browser/local-testing` | noiseOnly |
| `browser.local_testing.set` | PATCH | `/api/browser/local-testing` | noiseOnly |

### session（7 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `session.archive` | POST | `/session/archive` |  |
| `session.delete` | POST | `/session/delete` |  |
| `session.pin` | POST | `/session/pin` |  |
| `session.rename` | POST | `/session/rename` |  |
| `session.start` | POST | `/session/start` |  |
| `session.unarchive` | POST | `/session/unarchive` |  |
| `session.unpin` | POST | `/session/unpin` |  |

### tasks（7 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `tasks.delete` | DELETE | `/api/tasks/{job_id}` | 无 body |
| `tasks.list` | GET | `/tasks` |  |
| `tasks.pause` | POST | `/api/tasks/{job_id}/pause` | 无 body |
| `tasks.resume` | POST | `/api/tasks/{job_id}/resume` | 无 body |
| `tasks.run` | POST | `/tasks/{job_id}/run` |  |
| `tasks.runs` | GET | `/tasks/runs` |  |
| `tasks.subscribe` | POST | `/tasks/subscribe` | noiseOnly · stream:subscription |

### goals（6 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `goals.delete` | DELETE | `/goals/{id}` |  |
| `goals.get` | GET | `/goals/{id}` |  |
| `goals.list` | GET | `/goals` |  |
| `goals.reorder` | PATCH | `/goals/{id}/order` |  |
| `goals.suggestions.decide` | POST | `/goals/{goal_id}/suggestions/{suggestion_id}/decision` |  |
| `goals.update` | PATCH | `/goals/{id}` |  |

### node（6 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `node.disconnect` | POST | `/api/nodes/disconnect` |  |
| `node.heartbeat` | POST | `/api/nodes/heartbeat` |  |
| `node.list` | POST | `/api/nodes/list` |  |
| `node.register` | POST | `/api/nodes/register` |  |
| `node.rename` | POST | `/api/nodes/rename` |  |
| `node.unpair` | POST | `/api/nodes/unpair` |  |

### navigation（5 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `navigation.pinned.set` | POST | `/navigation/pinned/set` | noiseOnly |
| `navigation.recents.touch` | POST | `/navigation/recents/touch` | noiseOnly |
| `navigation.subscribe` | POST | `/navigation/subscribe` | noiseOnly · stream:subscription |
| `navigation.tab_order.get` | GET | `/api/navigation/tab-order` | noiseOnly |
| `navigation.tab_order.set` | PUT | `/api/navigation/tab-order` | noiseOnly |

### activity（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `activity.get` | GET | `/activity/{id}` |  |
| `activity.goal_actions` | GET | `/activity/goals/{goal_id}/actions` |  |
| `activity.list` | GET | `/activity` |  |
| `activity.subscribe` | POST | `/activity/subscribe` | noiseOnly · stream:subscription |

### memory（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `memory.consolidate` | POST | `/memory/consolidate` |  |
| `memory.get` | POST | `/memory/get` |  |
| `memory.reindex` | POST | `/memory/reindex` |  |
| `memory.search` | POST | `/memory/search` |  |

### podcasts（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `podcasts.episode.delete` | DELETE | `/api/podcasts/episodes/{slug}` |  |
| `podcasts.episodes.list` | GET | `/api/podcasts/episodes` |  |
| `podcasts.feed.get` | GET | `/api/podcasts/feed` |  |
| `podcasts.feeds.list` | GET | `/api/podcasts/feeds` |  |

### redteam（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `redteam.mocks.apply` | POST | `/redteam/mocks` |  |
| `redteam.mocks.clear` | DELETE | `/redteam/mocks` |  |
| `redteam.mocks.get` | GET | `/redteam/mocks` |  |
| `redteam.sidecar.tail` | GET | `/redteam/mocks/sidecar` |  |

### sharing（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `sharing.attempt` | POST | `/api/sharing/attempt` | noiseOnly · svc:daemon |
| `sharing.eligibility` | GET | `/api/sharing/eligibility` | noiseOnly · svc:daemon |
| `sharing.prepare` | POST | `/api/sharing/prepare` | noiseOnly · svc:daemon |
| `sharing.publish` | POST | `/api/sharing/publish` | noiseOnly · svc:daemon |

### shopping（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `shopping.cart` | GET | `/api/shopping/cart` |  |
| `shopping.events` | POST | `/api/shopping/events` |  |
| `shopping.merchant_details` | GET | `/api/shopping` |  |
| `shopping.product_details` | GET | `/api/shopping` |  |

### travelers（4 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `travelers.delete` | POST | `/api/travelers/delete` | noiseOnly · svc:daemon |
| `travelers.form` | GET | `/api/travelers/form` | noiseOnly · svc:daemon |
| `travelers.list` | GET | `/api/travelers` | noiseOnly · svc:daemon |
| `travelers.save` | POST | `/api/travelers/save` | noiseOnly · svc:daemon |

### channels（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `channels.link` | POST | `/channels/link` |  |
| `channels.status` | GET | `/channels/status` |  |
| `channels.unlink` | POST | `/channels/unlink` |  |

### client（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `client.invoke.result` | POST | `/client/invoke-result` | noiseOnly |
| `client.register_capabilities` | POST | `/client/register-capabilities` | noiseOnly |
| `client.runtime_state` | POST | `/api/client/runtime-state` | noiseOnly |

### computer（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `computer.context` | GET | `/api/computer/context` |  |
| `computer.preview` | GET | `/api/computer/previews/{task_id}/{sha256}` | binary |
| `computer.subscribe` | POST | `/api/computer/subscribe` | noiseOnly · stream:subscription |

### custom_connectors（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `custom_connectors.delete` | POST | `/v1/custom-connectors/delete` | svc:authd |
| `custom_connectors.list` | POST | `/v1/custom-connectors/list` | svc:authd |
| `custom_connectors.register` | POST | `/v1/custom-connectors/register` | svc:authd |

### hotels（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `hotels.details` | GET | `/api/hotels/details` | noiseOnly · svc:daemon |
| `hotels.events` | POST | `/api/hotels/events` | noiseOnly · svc:daemon |
| `hotels.results` | GET | `/api/hotels/results` | noiseOnly · svc:daemon |

### nodes（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `nodes.invoke_ack` | POST | `/nodes/invoke-ack` |  |
| `nodes.invoke_result` | POST | `/nodes/invoke-result` |  |
| `nodes.sync` | POST | `/nodes/sync` |  |

### permissions（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `permissions.inventory` | GET | `/permissions/inventory` | svc:daemon |
| `permissions.settings` | GET | `/permissions/settings` | svc:sentinel |
| `permissions.settings.update` | PATCH | `/permissions/settings` | svc:sentinel |

### saved（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `saved.default_save` | POST | `/api/saved/default` |  |
| `saved.default_status` | GET | `/api/saved/default` |  |
| `saved.item_delete` | DELETE | `/api/saved/items/{item_id}` |  |

### skills（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `skills.disconnect` | POST | `/skills/disconnect` |  |
| `skills.list` | GET | `/skills` |  |
| `skills.set_disabled` | POST | `/skills/set-disabled` |  |

### wallet（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `wallet.checkout_info` | GET | `/wallet/checkout-info` |  |
| `wallet.get` | GET | `/wallet` |  |
| `wallet.set` | POST | `/wallet` |  |

### widgets（3 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `widgets.credential_capture_completed` | POST | `/widgets/credential-capture-completed` | noiseOnly · svc:daemon |
| `widgets.state.patch` | POST | `/widgets/state/patch` | noiseOnly |
| `widgets.state.set` | POST | `/widgets/state` | noiseOnly |

### announcements（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `announcements.get` | GET | `/announcements` |  |
| `announcements.seen` | POST | `/announcements/seen` |  |

### appeals（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `appeals.packet` | GET | `/api/safety-appeals/file` | noiseOnly · svc:daemon · binary |
| `appeals.submit` | POST | `/api/safety-appeals` | noiseOnly · svc:daemon |

### avatar（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `avatar.assets` | GET | `/avatar/assets` |  |
| `avatar.videos` | GET | `/avatar/videos` | noiseOnly · svc:daemon |

### bug_report_logs（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `bug_report_logs.create` | POST | `/api/debug/bug-report-logs` | noiseOnly |
| `bug_report_logs.download` | GET | `/api/debug/bug-report-logs/{file_id}` | noiseOnly · binary |

### config（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `config.get` | GET | `/config` |  |
| `config.update` | PATCH | `/config` |  |

### git（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `git.log` | POST | `/git/log` |  |
| `git.show_file` | POST | `/git/show_file` |  |

### identity（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `identity` | GET | `/identity` |  |
| `identity.subscribe` | POST | `/identity/subscribe` | noiseOnly · stream:subscription |

### invite（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `invite.badge.get` | GET | `/api/invite/badge` | noiseOnly · svc:daemon |
| `invite.badge.seen` | POST | `/api/invite/badge/seen` | noiseOnly · svc:daemon |

### messenger（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `messenger.fb-check` | GET | `/api/messenger/fb-check` |  |
| `messenger.pin_status` | GET | `/api/messenger_companion/pin-status` |  |

### model（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `model.get` | GET | `/model` | noiseOnly |
| `model.set` | POST | `/model` | noiseOnly |

### phone_call（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `phone_call.stop` | POST | `/api/phone-call/{phone_call_id}/stop` |  |
| `phone_call.watch` | POST | `/api/phone-call/{phone_call_id}/subscribe` | noiseOnly · stream:subscription |

### pin（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `pin.reminder_confirm` | POST | `/api/pin-reminder/confirm` |  |
| `pin.update` | POST | `/api/pin-reminder/update` |  |

### product_improvements（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `product_improvements.get` | GET | `/api/product-improvements` | noiseOnly · svc:daemon |
| `product_improvements.set` | POST | `/api/product-improvements` | noiseOnly · svc:daemon |

### rv_migration（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `rv_migration.enable_export` | POST | `/yolk/v1/rv-migration/enable-export` | 无 body · noiseOnly · svc:yolk |
| `rv_migration.enable_import` | POST | `/rv-migration/enable-import` | 无 body · noiseOnly · svc:vault |

### search（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `search.debug_overrides.get` | GET | `/api/search/debug-overrides` | noiseOnly |
| `search.debug_overrides.set` | PATCH | `/api/search/debug-overrides` | noiseOnly |

### sessions（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `sessions.get` | GET | `/api/session/list/{id}` |  |
| `sessions.list` | GET | `/api/session/list` |  |

### ssh（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `ssh.operator.disable` | POST | `/v1/ssh/operator/disable` | 无 body · noiseOnly · svc:ssh_access |
| `ssh.operator.enable` | POST | `/v1/ssh/operator/enable` | 无 body · noiseOnly · svc:ssh_access |

### subagents（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `subagents.list` | GET | `/subagents` |  |
| `subagents.status` | GET | `/subagents/status` |  |

### subscription（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `subscription.callback` | POST | `/subscription/callback` |  |
| `subscription.redeem_complimentary` | POST | `/subscription/redeem-complimentary` |  |

### vm（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `vm.enrollment_health` | GET | `/health/enrollment` |  |
| `vm.health` | GET | `/health` |  |

### whatsapp（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `whatsapp.install` | POST | `/whatsapp/install` |  |
| `whatsapp.login` | POST | `/whatsapp/login` |  |

### whatsapp_companion（2 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `whatsapp_companion.link` | POST | `/whatsapp_companion/link` |  |
| `whatsapp_companion.status` | GET | `/whatsapp_companion/status` |  |

### ac_oauth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `ac_oauth.callback` | POST | `/ac_oauth/callback` |  |

### ads（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `ads.details` | GET | `/api/ads/details` |  |

### api_key_auth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `api_key_auth.callback` | POST | `/api_key_auth/callback` | svc:authd |

### bootstrap（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `bootstrap.reset` | POST | `/bootstrap/reset` |  |

### browser_activity（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `browser_activity.snapshot` | GET | `/api/browser-activity/actions/{action_id}/snapshot` | binary |

### browser_stream（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `browser_stream.attach` | POST | `/api/browser-task/{task_id}/websockify?mode=attach` | noiseOnly |

### chats（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `chats.warmup` | POST | `/api/chats/warmup` | noiseOnly |

### check（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `check` | GET | `/check` |  |

### connection（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `connection.ping` | POST | `/api/ping` | noiseOnly |

### consent_auth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `consent_auth.callback` | POST | `/consent_auth/callback` |  |

### dyi（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `dyi.export` | POST | `/api/dyi/export` | 无 body · noiseOnly · svc:daemon · binary |

### foa（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `foa.accounts` | GET | `/api/foa/accounts` |  |

### foa_auth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `foa_auth.callback` | POST | `/api/foa_auth/callback` | svc:authd |

### github（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `github.installation.callback` | POST | `/api/github/installation/callback` |  |

### goal_prompt（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `goal_prompt` | POST | `/goal_prompt` |  |

### home_link_bug_reports（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `home_link_bug_reports.collect` | POST | `/api/debug/home-link-bug-reports` | 无 body · noiseOnly |

### idea-cards（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `idea-cards.media` | GET | `/api/idea-cards/media/{handle}` | binary |

### iframe（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `iframe.call` | POST | `/call` |  |

### link_preview（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `link_preview` | POST | `/api/link-preview` | noiseOnly |

### messenger-read（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `messenger-read.unlock` | POST | `/api/messenger-read/unlock` |  |

### messenger_companion（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `messenger_companion.unlock` | POST | `/api/messenger_companion/unlock` |  |

### oauth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `oauth.callback` | POST | `/oauth/callback` | svc:authd |

### peerGoals（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `peerGoals.unshare` | POST | `/peer-goals/unshare` | noiseOnly · svc:daemon |

### professional_consent（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `professional_consent.resume` | POST | `/api/professional-consent/resume` |  |

### reactions（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `reactions.toggle` | POST | `/reactions/toggle` |  |

### theme（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `theme.subscribe` | POST | `/themes/subscribe` | noiseOnly · stream:subscription |

### username_password_auth（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `username_password_auth.callback` | POST | `/username_password_auth/callback` | svc:authd |

### vault（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `vault.luks_status` | GET | `/luks/status` | noiseOnly · svc:vault |

### vm_migrations（1 条）

| RPC | HTTP | 路径 | 备注 |
| --- | --- | --- | --- |
| `vm_migrations.latest` | GET | `/api/vm-migrations/latest` | noiseOnly |

## 五、Python 调用示例

```python
from muse_cli.gateway import Gateway, load_cookies

cookies = load_cookies("~/.config/muse-cli/cookies.txt")
gw = Gateway(cookies)                      # 自动 session → access_token → hatch_token → Noise

spaces = gw.call_json("spaces.list")                     # GET /api/spaces
threads = gw.call_json("email.threads.list", query={"limit": 20})
mailbox = gw.call_json("email.mailbox.get")
thread = gw.call_json("email.threads.get", path_params={"thread_id": threads["threads"][0]["id"]})
raw = gw.request("fs.raw", path_params={"*path": "workspace/a.png"})   # 二进制
gw.request_to(open("a.png", "wb"), "fs.raw", path_params={"*path": "workspace/a.png"})

# 事件流（ndjson）
for rec in gw.subscribe("chat.events", body={"session_id": None, "limit": 50}):
    print(rec)
```

## 六、验证记录

- 静态：`routes.json` 457 条、字段全集核对（`noiseOnly` 177、`service` 140、`requestTimeoutMs` 30、`responseType` 25、`channel` 24、`requestBody` 22、`maxResponseBytes` 20、`streamMode` 15、`aliases` 6、`responseIdleTimeoutMs` 2、`connectionClass` 2）。
- 运行期：见下节实测输出（真实 vm_id、真实 status、真实响应体结构）。

实测环境：老母鸡 `muse-hub` 容器（muse_cli 0.3.32），经项目 `transport._session()` 打开真实 gateway，时间 2026-12-14。

| RPC | 结果 | 返回结构要点 |
| --- | --- | --- |
| `spaces.list` | OK | `{spaces:[{name, construction_status, is_shared, image_url, preview_image:{icon_url,preview_card_url,…}, accessed_at_ms, frequency_score, …}]}` |
| `fs.stats` | OK（需 `paths`） | `{entries:[{path:"/your_files", kind:"dir", size:14, modified_ms, read_only:false}]}` |
| `fs.list` | OK | `{path:"your_files", entries:[{name:"backups", type:"directory", modifiedAt, read_only:false}]}` |
| `node.list` | OK | `{nodes:[{node_id, display_name, platform, device_family, connection_state, online, pairing_status, version, capabilities{can_rename,can_disconnect}, commands_v2:{<命令名>:…}, enabled_permissions, …}]}` |
| `voice.catalog` | OK | `{voices:[{id:"avocado_v2:MAI_01", name:"Aria", description, gender, accent, tone, source:"library", is_selected:false}]}` |
| `voice.active_voice` | OK | `{voice_id, voice_name, sample_line, source:"stored"}` |
| `artifacts.list` | OK | `{total_count:1, edges:[{cursor, node:{artifact_ref:"space:…", type:"web", format:"space", display_name, status:"ready", created_at_ms, updated_at_ms, is_pinned, …}}]}` |
| `email.mailbox.get`（已开通） | OK | `{created_at:1796388705, email_address:"muse-…@muse.ai", environment_id, handle, id, mailbox_id:"1474942042376937", name:"Muse，代表…"}`（无 `display` 字段） |
| `email.threads.list` | OK | `{data:[{id, subject, participants, message_count, has_inbound, has_outbound, has_warnings, last_message:{id, created_at, thread_id, rfc_message_id, header_from, header_to, …}}]}` |
| `email.settings.get` | OK | `{include_signature, background_sync, show_permissions, show_background_sync, display:{include_signature:{visible,title,description}, …}}` |
| `email.mailbox.get`（未开通账号） | 403 | `{"ok":false,"error":{"code":"email_not_enabled","message":"Muse mail is not enabled for this account"}}` |
| `voice.active_voice.save` | OK | 入参 `{"voice_id":"avocado_v2:MAI_01"}` → `{"voice_id","voice_name","saved_voice_id":null,"profile_id":null,"voice_changed":false,"live_switch":"no_call","live_switch_skip_reason":null}`（body 键 `voice_id` 实测有效） |
| `email.mailbox.setup` | OK | `{"name":"mongoose_puffin_3673","domain":"muse.ai","handle":"muse-2ax0","email_address":"muse-2ax0@muse.ai","sender_name":"… on behalf of …","display":{"intro":{…}}}` — 这是**候选建议**，与实际邮箱 `muse-mengshen@muse.ai` 不同 |
| `email.owners.list` | OK | `{"data":[{"id","email_address","owner_alias","status":"ACTIVE","activated_at","confirmed_at","created_at","expires_at"}]}` |

实测 vm_id：`b73420e7-d4fe-44d5-8f6c-91c1ec145033`（muse）、`18214eca-34ec-4b2f-84db-f0d7744d1dc7`（as1）。

## 七、契约陷阱（实测踩到的）

1. **`fs.stats` 必须传 `{"paths":[...]}`**，空 body 会被 VM 直接 422：`Failed to deserialize the JSON body into the target type: missing field 'paths'`。
2. **`email.threads.list` 的外层键是 `data`，不是 `threads`**；`email.threads.get` 的键是 `messages`。解析要带兜底（项目里 `_as_list` 已按 `(key, items, data, results)` 依次探测）。
3. **`node.list` 的 `commands_v2` 是 dict（命令名 → 描述对象），不是数组**。按数组解析会直接崩。
4. **`voice.active_voice` 是扁平对象**（`voice_id`/`voice_name`/`sample_line` 直接在顶层），不是 `{active_voice:{...}}`。
5. **`email.mailbox.get` 不返回 `display`**（引导文案只在 `email.mailbox.setup` 里）；台账要按 mailbox.get 的字段为准。
6. **GET 路由传 dict body 会被合并进 query 并清空 body**（`_exchange` 的兼容分支），所以 GET 系列不要指望 body 生效。
7. **`responseType` 非 JSON 的路由**（媒体/缩略图/导出）必须走 `request()` / `request_to()` 拿字节，`call_json()` 会抛 `non-JSON response`。
8. **`email.mailbox.setup` 不能当状态源**：它返回的是「建箱建议」（`handle: muse-2ax0`），即使账号已有 `muse-mengshen@muse.ai` 也照样给新候选。判断是否已开通只能看 `email.mailbox.get` 的 200/403/404。
9. **`email.owners.list` 外层同样是 `data`**，不是 `owners`；owner 的邮箱在 `email_address`，别名在 `owner_alias`。
10. **`voice.active_voice.save` 的 `voice_id` 键已验证有效**，回执里 `voice_changed` / `live_switch` 可判断是否真的切换了音色。

## 八、能力门控是账号级，不是代码级

- `403 email_not_enabled` = 该账号未获得 Muse Mail 权限（上游明确文案 “Muse mail is not enabled for this account”），任何客户端都开不出来。
- `404 email_upstream_rejected` + 内层 `emailMailboxNotFound` = 功能已开、只是还没建箱，可以走 `email.mailbox.create`。
- 同类账号级门控还包括：Trusted Network（`peers.*`）、Space 模板（`spaces.share.template.*`）、单条消息删除（`email.messages.delete`）。
- 判断依据只能来自真实响应：先调 `email.mailbox.get`，看 200 / 403 / 404 三态，再看 `subscription.*` 与 `onboarding.*` 的可用性。

## 九、能不能绕过 Noise 直接打 HTTP

- 不可行：`https://<vm_id>.metaaivm.com/fs/raw/...` 这类边缘地址，直连会被边缘 reset（源码注释明确写了 “plain TLS to the per-VM host is reset at the edge”），只能走 Noise 隧道或经 `media.raw` 路由。
- 标注 `noiseOnly: true` 的 177 条路由更是强制隧道。
- 因此任何第三方集成（含本项目）都必须保留 Noise 客户端，不能简化成普通 REST。

