# 20f 逆向发现：会话治理 / 节点 SSH / 文件记忆 / 内容生态

> 探测日期：2026-12-14 · Agent 3（真机只读） · 工具：`tools/probe_20f_readonly.py` → `tools/20f_probe_report.json`
> 上游底稿：`docs/16-muse-api-reverse.md`、`docs/18-muse-capability-map.md`、`routes.json`（muse_cli 457 条）

## 1. 方法

- paramiko → `docker exec -i -w /app muse-hub /opt/venv/bin/python -`，`app.services.muse_direct.transport._session(agent, slot="probe-20f")` 取得 Gateway。
- **只读 36 次调用**：`sessions.list/get`、`chat.history`、`chat.history_window`、`chat.search`、`chat.message_get`、`link_preview`、`node.list`、`fs.library` ×3、`fs.search`、`memory.search`、`connectors.list/permissions/webhooks/accounts`、`credentials.catalog`、`feed.*`、`podcasts.*`、`spaces.list`、`voice.*`。
- 未调用任何写操作：`session.delete`、`node.unpair`、`ssh.operator.enable`、`memory.reindex`、`memory.consolidate`、`spaces.share.template.publish` 全部只做静态契约 + mock 单测。

## 2. 真机只读已验（ok）

| 路由 | 实测参数 | 返回要点 |
|---|---|---|
| `sessions.list` | 无 | `{sessions:[5 条]}`，行 15 键：archived/can_send_actions/can_send_messages/channel/created_at_ms/is_primary/is_thread/pinned/read_only_reason/session_id/snippet/status/title/unread_count/updated_at_ms |
| `sessions.get` | path `id=session_id` | 同上 15 键 |
| `chat.history` | body `{limit:30, session_id}` | `{channel, chat_events, has_more, transcript_revision}`；本账号 max seq=10302 |
| `chat.history_window` | query `{session_id, anchor_seq:10302}` | `{anchor_seq, chat_events, has_newer, has_older, newest_seq, oldest_seq}` |
| `chat.history_window` 非法 | `anchor_seq:0` | **400** `invalid_params: anchor_seq must be greater than 0` |
| `chat.search` | query `{query:"a", limit:2}` | `{has_more, hits}` |
| `chat.message_get` 不存在 | `message_id:"missing"` | **404** `not_found: message not found` |
| `link_preview` | body `{url:"https://example.com"}` | `{title, description, image}` |
| `node.list` | body `{}` | `{nodes:[1 条]}`，实例 **18 键**（见 §3 注） |
| `fs.library` | body `{preset:"media"/"artifacts"/"recents"}` | `{entries, has_more, total}`；13 / 9 / 20 条；media 条目 5 键（多 `media`），其余 4 键 |
| `fs.search` | body `{path:".", name:{contains:"md"}, limit:3}` | `{entries, has_more, total}` 3 条；条目 4 键 |
| `fs.search` 绝对路径 | `path:"/"` | **400** `invalid_params: absolute paths are not allowed` |
| `memory.search` | body `{query:"memory"}` | `{hits:[], ok:true}`（0 命中） |
| `connectors.list` | 无 | `{connectors:[279 条]}`；行含 id/name/description/icon_url/is_custom/management_kind/needs_reauth/non_confidential/state/supports_multiple_accounts/consent |
| `connectors.permissions` | path `id` | `{sections:[2 节]}`，每节 `{groups:[…]}` |
| `connectors.webhooks` | path `id` | `{connector_id, sources, webhook_contract_version}` |
| `connectors.accounts` 单账号 | path `id=adobe` | **404** `not_found: connector does not support multiple accounts: adobe`（正常语义） |
| `connectors.accounts` 多账号 | path `id` | `{accounts:[]}`（ok） |
| `credentials.catalog` | query `credential_type:"browser"` | `{items:[6 条], next_cursor}`；条目 11 键：auth_method/auth_provider/available/created_at/credential_type/default_label/id/label/origins/protected_field_names/updated_at |
| `feed.status` | 无 | 6 键：freshest_generated_at_ms/next_edition_kind/next_scheduled_at_ms/prompt_enabled/prompt_id/refresh_in_progress |
| `feed.list` | query `limit:3` | `{days:[3], pagination, prompt_id}`；day=`{local_date, editions}`；edition=`{kind,title,generated_at_ms,run_id,units}`；unit 24 键（unit_id/title/body_md/kicker/category/emoji/attachment/stats/why_did_i_see_this/…） |
| `feed.unit` | path `unit_id` | `{unit:{…24 键…}}` |
| `feed.search` | query `q:"a"` | `{units:[20 条]}`（20 键/条） |
| `feed.prompt.get` | 无 | `{prompt:{created_at_ms, enabled, free_text, full_prompt, prompt_id, slot_values, updated_at_ms}}` |
| `podcasts.feeds.list` | 无 | `{feeds:[]}` |
| `podcasts.episodes.list` | 无 | `{episodes:[]}` |
| `podcasts.feed.get` | 无 | `{feed:null}` |
| `voice.catalog` | query `{source:"library", limit:5}` | `{current,limit,offset,total,voices:[5]}`；voice 8 键：accent/description/gender/id/is_selected/name/source/tone |
| `voice.catalog_filters` | 无 | `{filter_options:{accent,gender,tone}}` |
| `voice.available_voices` | 无 | `{current, sample_line, suggested, voices:[1098]}`，voice 6 键 |
| `voice.custom_voices.list` | 无 | `{voices:[]}` |
| `voice.active_voice` | 无 | `{voice_id, voice_name, sample_line, source}` |
| `voice.announcement` | 无 | `{due, reason}` |
| `spaces.list` | 无 | ok，但返回里没找到带 `slug` 的 space（`space_slug=false`）→ `spaces.debug.*` 未跑 |

## 3. 字段陷阱与门控码（实测）

1. **`node.list` 是 18 个字段，不是 docs18 说的 19 个**：capabilities, commands_v2, connection_state, delivery_app, device_family, display_name, enabled_permissions, is_community, is_wakeup_supported, last_seen_at, metadata, model_id, node_id, online, paired_at, pairing_status, platform, version。富字段：`commands_v2`（dict）、`capabilities`（嵌套）、`enabled_permissions`、`connection_state`、`pairing_status`。
2. **`voice.catalog` 条目没有 `voice_id` 字段**（8 键如上）；只有 `voice.active_voice` 返回 `voice_id`（值形如 `avocado_v2:MAI_01`，实测与 catalog 的 `id` 同值）。保存音色必须以 `voice.active_voice.voice_id` 为准，不能拿目录项的 `id` 当另一个字段硬造。
3. `chat.history_window` 的 `anchor_seq` 必须 > 0（400 原文见上）；前后端都要拦。
4. `fs.search` 的 `name` 必须是对象 `{"contains": "..."}`；`fs.*` 与 `memory.*` 全部走 **POST + 非空 JSON body**（空体 415，见 docs18 §4.6）。
5. `connectors.accounts(id)` 的 404 是单账号正常语义：后端归一化为 `{"supports_multiple_accounts": false, "accounts": []}`，不能当错误抛出。
6. `feed.search` 必须带 `q` 或 `category`；否则 400 `feed search needs q or category`（docs18 §4.2 已列，本次 q 只读验证通过）。
7. Gateway 错误统一 `{"ok":false,"error":{"code","message"}}`，由 transport 抛 `GatewayError(status)`；403 门控文案为中文说明（如 `voice_calling_not_enabled` / `voice configuration overrides are not enabled`，docs18 所载，本次账号未触发）。
8. `spaces.list` 的返回结构未含可识别的 slug → `spaces.debug.summary/log/invocations` 三条保持「静态契约 + mock」，真机未验。

## 4. 只读未验 / 静态契约 + mock 已验

| 路由 | routes.json HTTP / path | 归级 |
|---|---|---|
| `session.start` / `session.archive` / `session.unarchive` / `session.pin` / `session.unpin` / `session.delete` | POST /session/* | 静态契约 + mock 单测 |
| `session.rename` | POST /session/rename | 既有（20 前已接） |
| `chat.mark_seen` | POST /api/chat/{thread_id}/seen | 静态契约 + mock |
| `chat.delete_message` | POST /api/chat/delete-message | 静态契约 + mock |
| `node.rename` / `node.heartbeat` / `node.unpair` / `node.disconnect` | POST /api/nodes/* | 静态契约 + mock（unpair 高危） |
| `nodes.invoke_ack` / `nodes.invoke_result` / `nodes.sync` | POST /nodes/* | 静态契约，未做产品入口 |
| `ssh.operator.enable` / `ssh.operator.disable` | POST /v1/ssh/operator/* | 静态契约 + mock（enable 高危） |
| `memory.reindex` / `memory.consolidate` | POST /memory/* | 静态契约 + mock（高危） |
| `artifacts.slides.rebuild` | POST /api/artifacts/slides/rebuild | 静态契约，未做入口 |
| `spaces.share.template.publish` | POST /api/spaces/share/{slug}/template | 静态契约 + mock（高危） |
| `voice.active_voice.save` | POST /api/voice/active-voice | 静态契约，未做入口 |

## 5. 本单新增路由（`backend/app/routes/muse_extensions.py`）

统一前缀 `/api/agents/{agent_id}/muse/…`，`response_model=Data[...]`；读多写少，所有写接口要 `confirm: true`（否则 400）：

- 会话：`POST sessions/start`、`POST sessions/{id}/state`（pin/unpin/archive/unarchive）、`POST sessions/{id}/delete`（confirm）、`GET sessions/{id}/history-window?anchor_seq=`、`POST chat/delete-message`（confirm）、`POST chat/{thread_id}/seen`、`POST link-preview`
- 节点：`GET nodes`、`POST nodes/rename`、`POST nodes/{node_id}/action`（heartbeat|disconnect|unpair，unpair 需 confirm）、`GET/POST ssh/operator`
- 库/记忆：`GET fs/library?preset=`、`GET fs/search?path=&name_contains=&extensions=`、`GET memory/search`、`GET memory/get`、`POST memory/reindex`、`POST memory/consolidate`
- 连接器/凭据：`GET connectors`、`GET connectors/{id}/permissions|webhooks|accounts`、`GET credentials/catalog`
- 内容：`GET voice/catalog|catalog-filters|active|custom-voices|announcement`、`GET feed|feed/status|feed/search|feed/units/{id}`、`GET podcasts/feeds|episodes|feed`、`GET spaces/{slug}/debug/summary|log|invocations`、`POST spaces/{slug}/share/template/publish`（confirm）

## 6. 真机 / Mock 判定

- **真机只读已验**：上表 §2 全部（36 次，33 ok + 3 错误响应即上述 400/404，均为预期门控）。
- **静态契约 + Mock 已验**：§4 表全部（未对真机执行写操作）。
- **未验**：`spaces.debug.*`（无 slug 对象）、`memory.get`（memory.search 0 命中，未走到）、`voice.*.save`（未做入口）。
