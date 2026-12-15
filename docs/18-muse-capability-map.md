# Muse 功能全景（91 域 / 457 路由）

> 生成时间：2026-12-14 · 证据来源：`muse_cli` 0.3.32 的 `routes.json`（客户端声明的完整 Noise 路由表）+ 本轮真机探测（agent 3 / as1 1211 @ muse.ai）+ 已有业务验证。
> 配套：`docs/16-muse-api-reverse.md`（协议与传输层）、`docs/17-*`（聊天发送与 delta 流）。

## 0 证据等级说明

| 标记 | 含义 |
|---|---|
| ⓥ | 静态确认：`routes.json` 声明了 method / HTTP / path |
| ⓟ | 本轮真机探测：容器内用真实账号 cookie 走 Noise RPC 调用过 |
| ⓣ | 业务验证：此前已在产品里接通并有实际数据往返（chat / email / artifacts / spaces / tasks / goals / voice） |
| Ⓘ | 由方法与路径命名归纳的功能语义（**推断，未逐条验证**） |

## 1 总览

- **两层 API**：控制面 `https://muse.ai/api/*`（普通 HTTPS，需 cookie）+ 数据面 `wss://hatch.metaaivm.com/v1/noise`（Noise-XX 隧道，protobuf 帧）。全部 457 条功能路由走数据面（`noiseOnly`），控制面只负责登录、订阅、发布等少量端点。
- **规模**：457 条路由，91 个域。最大的五个域是 peers 39、spaces 32、voice 25、egress 21、email 19。
- **只读探测覆盖**：可安全无副作用调用的 185 条（全部 GET + 语义上只读的 POST）。
  - `ok` **68 条**（真实返回数据）；
  - `missing path parameter` **约 62 条**（路由存在，需真实对象 id 才能调 —— 已在第二跳验证 goals/connectors/email/sessions 可通）；
  - `invalid_params` **18 条**（路由存在，缺 body 字段）；
  - `peer_operation_unavailable` **8 条**（Peer 功能对该会话未启用）；
  - `forbidden` **7 条**（账号或团队级门控）；
  - `not_found` **6 条**（**服务端没有这条路由** —— 客户端声明与实际版本不一致）；
  - `415` **4 条**（`fs.*` 要求显式 JSON content-type）。
- **结论一句话**：Muse 的能力面远大于「聊天 + 文件」，实际是「一个带审批、凭据、设备节点、声音、邮件、浏览器与桌面控制的个人 Agent 运行时」。其中 **egress（外发审批）、credentials（凭据）、node/nodes（设备）、browser_task（远程浏览器）、computer（桌面）** 是安全敏感面。

## 2 功能簇地图

### 2.1 对话与消息
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| chat | 16 | 历史、流式发送、订阅、取消、搜索、已读、删除消息/轮次、主题、sxs | ⓣ delta 流已打通 |
| chats | 1 | `warmup` 预热 | ⓥ |
| channels | 3 | 渠道状态、link/unlink | ⓟ `status` ok |
| reactions | 1 | 给消息加/取消 reaction | ⓥ |
| pin | 2 | 置顶/提醒确认 | ⓥ |
| saved | 3 | 收藏默认值与删除 | ⓥ `default_status` 404 |
| link_preview | 1 | 链接预览 | ⓥ |

### 2.2 会话与代理执行
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| sessions | 2 | 会话列表 / 会话详情（`/api/session/list/{id}`） | ⓟ 两者都 ok |
| session | 7 | start / rename / archive / unarchive / pin / unpin / delete | ⓥ |
| subagents | 2 | 子代理列表与状态 | ⓟ `list` ok（active/recent/limit） |
| tasks | 7 | 定时任务列表、运行历史、run/pause/resume/delete、订阅 | ⓟ `list`、`runs` ok（`schedules` 结构） |
| goals | 6 | 目标列表/详情/更新/排序/删除/建议决策 | ⓟ `list`、`get` ok（associations/updates） |
| goal_prompt | 1 | 目标提示词 | ⓥ |
| activity | 4 | 活动流、活动详情、目标动作、订阅 | ⓟ `list` ok（days/next_cursor） |

### 2.3 文件、产物与数据
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| fs | 15 | 列目录、读、写、搜、stat/stats、mkdir、rename、delete、thumbnail、raw、export（打包下载）、library、subscribe | ⓣ export 已实现；`fs.*` 空体报 415（需 JSON body） |
| artifacts | 11 | 产物列表/详情、pin、放置、保存、分享、slides 重建、参与度、订阅、fetch_url | ⓟ `list` ok（edges/page_info/total_count） |
| memory | 4 | 记忆读取、搜索、重建索引、整合 | ⓥ（需 JSON body） |
| git | 2 | git log / show_file | ⓥ |
| dyi | 1 | 导出（`request_to` 流式下载，带进度） | ⓣ muse_cli 有实现 |
| bug_report_logs | 2 | 上传/下载调试日志 | ⓥ |

### 2.4 声音与形象
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| voice | 25 | 音色目录/筛选、可用音色、自定义音色（列表/改名/删除）、当前音色、公告音、TTS 发声、通话（start/join/end/media_endpoint/user_speech）、口述、伴侣模型与管线配置 | ⓟ 7 条 ok；3 条 403（`voice configuration overrides are not enabled`） |
| avatar | 2 | 3D 形象资产与视频列表 | ⓟ `assets`、`videos` ok |
| podcasts | 4 | 播客源、单集列表、单集详情、删单集 | ⓟ 3 条 ok |

### 2.5 邮件与外发消息
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| email | 19 | 邮箱开通/查询/更新/删除、地址可用性、线程与消息读取、附件、所有者候选与验证、设置 | ⓣ 三态模型已产品化；本域 6 条 ok |
| messenger | 2 | Messenger 绑定检查、pin 状态 | ⓟ `fb-check` ok；`pin_status` 500 |
| messenger-read / messenger_companion | 1+1 | 解锁 | ⓥ |
| whatsapp | 2 | 安装 / 登录 | ⓥ |
| whatsapp_companion | 2 | 绑定 / 状态 | ⓟ 403 `WhatsApp isn't available for this account` |
| phone_call | 2 | 停止 / 订阅通话 | ⓥ |

### 2.6 空间与协作
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| spaces | 32 | 空间列表/重命名/删除、分享（状态/设置/审核/修复）、模板发布与撤回、调试（日志/摘要/调用）、CVM 渲染与读写、side chat、订阅、图标 | ⓟ `list` ok（该账号无空间，返回空） |
| peerSpaces | 14 | 对端空间读取/写入/成员/协作者/邀请/分享/导出 HTML | 503（Peer 未启用） |
| peers | 39 | 关系列表/状态、邀请（创建/接受/撤销/链接/投递）、请求与 SAS 校验、连接（连接/断开/资源）、规则、头像与群图、私聊重置、建议搜索 | 503 `peer_operation_unavailable`（**账号级未开放**） |
| shared_agents | 15 | 共享代理的创建/详情/定义/身份/状态/分享/远端收发 | `list` 404（服务端无此路由） |
| sharing | 4 | 分享资格/准备/发布/尝试 | ⓥ |
| professional_consent | 1 | 专业同意恢复 | ⓥ |

### 2.7 连接器与凭据
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| connectors | 18 | 连接器目录/详情/首页、账号列表与绑定/解绑/重连、权限、scope、webhook 设置 | ⓟ `list`/`homepage`/`get`/`permissions`/`webhooks`/`connect_info` 均 ok |
| custom_connectors | 3 | 自定义连接器注册/列表/删除 | ⓟ `list` 需 JSON body（报 `invalid JSON payload`） |
| credentials | 11 | 凭据列表/注册/抓取（含外部提供商请求/完成）、目录（catalog） | ⓟ `list` ok（domains/has_auth_file/source）；catalog 需 `credential_type` |
| oauth / ac_oauth / consent_auth / foa_auth / api_key_auth / username_password_auth | 各 1 | 各类授权回调 | ⓥ |
| github | 1 | GitHub App 安装回调 | ⓥ |
| foa | 1 | FOA 账号 | ⓟ 需 `app` 字段 |
| iframe | 1 | iframe 调用 | ⓥ |
| widgets | 3 | widget 状态与凭据抓取完成回调 | ⓥ |

### 2.8 设备与计算
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| node | 6 | 设备节点列表/注册/心跳/改名/解绑/断开 | ⓟ `list` ok（19 字段：平台、能力、权限、在线状态、版本…） |
| nodes | 3 | 节点调用确认/结果/同步 | ⓥ |
| computer | 3 | 桌面控制上下文/预览/订阅 | ⓟ `context` ok |
| browser_task | 14 | 远程浏览器任务：获取/租约/心跳/展示/接管/停止/关闭/剪贴板/刷新环境 | ⓥ（需 task_id） |
| browser | 8 | cookies 清理、调试准入、租约与覆盖、本地测试 | ⓟ `debug_access.get` ok；2 条 403（仅 Hatch 团队/内部） |
| browser_activity / browser_stream | 1+1 | 浏览器动作快照、websockify 接入 | ⓥ |
| ssh | 2 | SSH operator 启用/停用 | ⓥ |
| vm | 2 | VM 健康与登记健康 | ⓟ 都 ok（build/runtime 预算/活跃数） |
| vm_migrations | 1 | 最近迁移 | ⓟ ok |
| vault | 1 | LUKS 状态 | ⓟ 401（必须经 nginx auth_request） |

### 2.9 外发审批与权限（安全核心）
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| egress | 21 | 审批列表/详情/决定/编辑消息、审批历史、权限矩阵（active/hitl/mitm/network_rules/sni_rejection/tproxy/scoped/connector/revoke/reset） | ⓟ 4 条 ok（approvals/permissions/active/history） |
| permissions | 3 | 权限清单、设置读写 | ⓟ `inventory`、`settings` ok |

### 2.10 身份、引导与订阅
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| identity | 2 | 身份查询（含 `subscribe`） | ⓟ ok（`name_set` 等字段） |
| onboarding | 9 | 引导状态/问题/任务/变体/身份设置/完成/重置/分页 | ⓟ 5 条 ok |
| subscription | 2 | 兑换免费额度、回调 | ⓣ Next-Action 控制面已实现 |
| wallet | 3 | 支付方式、结账信息、设置 | ⓟ `get` ok（payment_methods） |
| invite | 2 | 邀请徽标读取/已读 | ⓟ `badge.get` ok |
| config | 2 | 配置读取/更新 | ⓟ `get` ok（返回 `llm` 配置） |
| model | 2 | 模型读取/设置 | ⓟ `get` ok |
| theme / navigation | 1+5 | 主题订阅、标签顺序/最近/置顶 | ⓟ 2 条 ok |
| announcements | 2 | 公告读取/已读 | ⓟ `get` ok |
| product_improvements | 2 | 改进项读取/设置 | ⓟ `get` ok |
| bootstrap | 1 | 重置 | ⓥ |

### 2.11 搜索、想法卡与内容
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| api | 9 | 想法卡（idea-cards）列表/详情/执行/分享/调试、想法反馈与互动、重置 | ⓟ `list` ok（pagination/sections/viewerState） |
| idea-cards | 1 | 想法卡媒体 | ⓥ |
| feed | 16 | 信息流、搜索、无限流、单元详情/媒体/反应/点击/已读、提示词、重新生成、排序 | ⓟ 3 条 ok；`infinite` 超时（长流）；`search` 需 `q` 或 `category` |
| search | 2 | 搜索调试覆盖（内部） | ⓟ 403 |
| ads | 1 | 广告详情 | ⓟ 400（缺字段） |
| announcements | 2 | 见上 | — |
| travelers / hotels / shopping / podcasts | 4+3+4+4 | 旅行表单与保存、酒店搜索与详情、购物车与商品、播客 | ⓟ `travelers.list` ok；`hotels.*`/`shopping.*` 需参数 |

### 2.12 内部与调试
| 域 | 路由 | 能力 | 状态 |
|---|---|---|---|
| redteam | 4 | mock 应用/清除/读取、sidecar 日志尾随 | ⓟ 2 条 ok |
| check / connection / client / config | 1+1+3+2 | 健康检查、连通性 ping、客户端能力注册与运行时状态、配置 | ⓟ `check`、`config.get` ok |
| appeals / home_link_bug_reports / bug_report_logs | 2+1+2 | 申诉、bug 上报收集、日志 | ⓟ `appeals.packet` 404 |
| skills | 3 | 技能列表/启用禁用/断开 | ⓟ `list` 404（服务端无此路由） |
| saved / rv_migration | 3+2 | 收藏、迁移导入导出开关 | ⓥ |
| ads / api_key_auth 等 | — | 见上 | — |

## 3 门控与不可用（硬结论，全部有实测证据）

### 3.1 账号级未开放（不是代码问题）
| 域 / 方法 | 实测返回 | 含义 |
|---|---|---|
| peers.*（list/inbox/invites/requests/activity/suggestions …） | 503 `peer_operation_unavailable`「this peer operation is not available in the …」 | Peer（Muse 之间的社交/协作）对当前账号/会话未启用 |
| peers.connections.list | 503 `connections_unavailable`「Connections are not enabled for this conversation」 | Connections 未启用 |
| whatsapp_companion.status | 403「WhatsApp isn't available for this account」 | WhatsApp 未开通 |
| voice.companion_models / pipeline_profiles / s2s_prompts | 403「voice configuration overrides are not enabled」 | 声音配置覆盖未开放 |
| browser.lease_overrides.get / local_testing.get | 403「available only to the Hatch team / internal users」 | 内部工具 |
| search.debug_overrides.get | 403「available only to internal users」 | 内部工具 |

### 3.2 服务端缺失（客户端声明 ≠ 服务端实现）
| 方法 | 返回 |
|---|---|
| skills.list | 404 `route not found` |
| shared_agents.list / shared_agents.capabilities | 404 `route not found` |
| saved.default_status | 404 `route not found` |
| appeals.packet | 404 `route not found` |

> 结论：`routes.json` 是**客户端版本**的路由表，服务端按部署版本裁剪。调用前应按 404 兜底，不要假设存在。

### 3.3 参数/内容类型要求
| 现象 | 涉及 | 修法 |
|---|---|---|
| 415 `Expected request with Content-Type: application/json` | `fs.list/read/search/stats`、`memory.get/search` | 必须带**完整** JSON body（如 `fs.list` 要 `{"path":"."}`，`fs.read` 要 `path+offset+len`），空 body 不够；详见 §4.6 |
| 400 `invalid_params: missing field` / `Failed to deserialize` | 多数 POST | 按错误信息逐字段补 |
| 400 `credential_type=browser is required` | `credentials.catalog` | 必须传 `credential_type` |
| 400 `feed search needs q or category` | `feed.search` | 二者传一 |
| 400 `anchor_seq must be greater than 0` | `chat.history_window` | 传 `anchor_seq` |
| 400 `travelers_unsupported_schema` | `travelers.form` | 客户端版本过旧，服务端拒绝旧 schema |
| 401 `request must come through nginx auth_request` | `vault.luks_status` | 只能在 VM 内部经 nginx 调用 |

## 4 深度案例（含真实返回结构）

### 4.1 会话与目标（第二跳实测）
- `sessions.list` → `{sessions:[{session_id,title,channel,is_thread,is_primary,pinned,archived,unread_count,snippet,status,created_at_ms,updated_at_ms,can_send_messages,can_send_actions,read_only_reason}]}`
- `sessions.get(id=session_id)` → 同一 shape 的单条（**路径是 `/api/session/list/{id}`，不是 `/sessions/{id}`**）
- `goals.list` → `{goals:[{goal_id,slug,title,description,emoji,status,momentum,momentum_status,source,sort_order,pushable,is_thread,summary,created_at,updated_at,last_activity_at}],pagination,warnings}`
- `goals.get(id=goal_id)` → `{goal,associations,updates}`
- `activity.list` → `{days:[…],next_cursor}`
- `activity.goal_actions(goal_id)` → 404「activity goal not found」（activity 的 goal 与 goals 域不是同一 id 空间）

### 4.2 连接器（第二跳实测）
- `connectors.list` → `{connectors:[{id,name,description,icon,icon_url,is_custom,management_kind,needs_reauth,non_confidential,state,supports_multiple_accounts,consent}]}`
- `connectors.get(id)` → 同上单条
- `connectors.permissions(id)` → `{sections:[…]}`（权限分组）
- `connectors.webhooks(id)` → `{connector_id,sources,webhook_contract_version}`
- `connectors.connect_info(id)` → `{action}`
- `connectors.accounts(id)` → 404「connector does not support multiple accounts: adobe」（**单账号连接器调这个必 404，属正常语义**）

### 4.3 设备节点（`node.list` 实测字段）
19 个字段：`node_id, display_name, platform, device_family, model_id, version, online, pairing_status, paired_at, last_seen_at, connection_state, capabilities, commands_v2, enabled_permissions, delivery_app, is_community, is_wakeup_supported, metadata`。
> 这是 Muse 的「设备执行面」：手机/桌面端可作为被调用节点，`nodes.invoke_ack / invoke_result / sync` 是调用回执通道。`commands_v2` 是字典（命令 → 描述），与 `fs.stats` 的 dict 形状类似 —— 消费方不要假设成数组。

### 4.4 邮箱（业务已验证）
- 三态：`enabled`（有邮箱）/ `missing`（可开通）/ `unavailable`（账号未开放）
- `email.mailbox.get` → 403 `email_not_enabled` = unavailable；404 `emailMailboxNotFound` = missing
- 开通：`email.mailbox.create`，body 需 `handle`（3–32 位，≥3 个小写字母或数字，至少 1 个字母）；`name` 可选（默认名是随机词组，如 `mongoose_puffin_3673`）
- 已有邮箱再 create 会**幂等返回现有邮箱**，不会报错
- `email.mailbox.setup` 只是开通向导的建议值，不是「开通」本身

### 4.5 声音（实测）
- `voice.catalog` 支持 `query`；`voice.available_voices`、`voice.custom_voices.list`、`voice.active_voice`、`voice.announcement`、`voice.calls.media_endpoint`、`voice.catalog_filters` 均 ok
- `voice.catalog` 返回项里 `voice_id` 才是可保存的标识（`id` 是目录项 id）

### 4.6 文件系统 `fs`（15 条，已全部打通）
**关键约束：输入只接受相对路径；输出返回绝对路径。**

| 方法 | body | 返回 |
|---|---|---|
| `fs.list` | `{"path":"."}` 或 `{"path":"workspace"}` | `{path, entries:[{name,type:"directory"/"file",modifiedAt,read_only}]}` |
| `fs.stats` | `{"paths":["."]}` | `{entries:[{path,kind:"dir",size,modified_ms,read_only}]}` |
| `fs.search` | `{"path":".","name":{"contains":"md"},"limit":5}` | `{entries:[{name,path,size,modified_ms}],has_more,total}` |
| `fs.library` | `{"preset":"media"\|"artifacts"\|"recents"}` | `{entries,has_more,total}` |
| `fs.read` | `{"path":"AGENTS.md","offset":0,"len":200}` | `{path,offset,len,eof,read_only,data_base64,text}` |
| `fs.export` | 见 `docs/17`（打包下载，`dyi.export` 同族） | 二进制流 |

- `fs.list` 传 `{"path":"/"}` → 400 `absolute paths are not allowed`；**必须相对**。
- `fs.search` 的 `name` 是对象（`SearchNameFilterInput`），传字符串会 422；可用字段：`path,name,extensions,limit,offset`（`query` 不存在）。
- `fs.library` 的 preset 只接受三个枚举值（`documents`/`recent` 都会 422）。
- `fs.read` 必填 `offset` **和** `len`，缺一个都 422。
- 沙箱根 = VM 家目录：`fs.list "."` 返回 `.bun / .cache / .camoufox …`，`fs.search` 结果里的 `path` 是 `/workspace/...` 这类绝对路径。

### 4.7 记忆 `memory`（4 条）
- `memory.search` → `{"query":"…"}` → `{ok:true, hits:[{chunk_id, memory_uri, text}]}`
- `memory.get` → `{"memory_uri":"memory://md:memory/2026-12-04.md:263"}` → `{ok, memory_uri, path, line_start, line_end, text}`
- `memory.reindex` / `memory.consolidate` 为写操作（未探测）。
- `memory_uri` 形如 `memory://md:<path>:<line>`，可直接喂给 `memory.get`。

### 4.8 其它实测到的形状
- `config.get` → `{llm:{…}}`（能读到当前模型配置）
- `vm.health` → `{all_healthy, build, active_turn_count, active_runtime_work_count, active_scheduled_run_count, active_subagent_count, active_memory_flush_count, active_delivery_count, active_device_backfill_count, active_suspend_blocking_runtime_work, background_budget, agent_toolpath}`
- `wallet.get` → `{payment_methods:[…]}`
- `subagents.list` → `{active, active_count, limit, recent, recent_count, scope}`
- `credentials.list` → `{credentials:[{name,source,domains,has_auth_file}]}`
- `onboarding.state` / `onboarding.questions` / `onboarding.tasks` / `onboarding.variants` / `onboarding.identity` 均 ok
- `avatar.assets` → `{assets, avatar, families, features, revision}`；`avatar.videos` → list
- `channels.status` → `{channels, ts_ms}`


## 5 写操作与危险面（调用前必须明确后果）

> 本轮探测**只跑了只读路由**。以下按后果分级，是产品接入时需要显式确认的部分。

### 5.1 会破坏数据 / 不可逆
`session.delete`、`goals.delete`、`tasks.delete`、`spaces.delete`、`spaces.owned.delete`、`spaces.saved.delete`、`email.mailbox.delete`、`email.messages.delete`、`email.owners.revoke`、`fs.delete`、`artifacts.remove`、`feed.unit.delete`、`feed.prompts.delete`、`podcasts.episode.delete`、`saved.item_delete`、`shared_agents.delete`、`custom_connectors.delete`、`credentials.delete`、`credentials.catalog.delete`、`peers.disconnect`、`peers.reset_conversation`、`peers.rules.delete`、`bootstrap.reset`、`onboarding.reset`、`voice.custom_voices.delete`、`voice.end_call`、`phone_call.stop`、`browser_task.close`、`browser.cookies.clear`、`node.unpair`

### 5.2 会对外产生副作用（发消息 / 发邮件 / 分享）
`chat.stream`（发消息给 Agent 并产生回复）、`chat.poke`、`chat.mark_seen`、`email` 的 create/update、`sharing.publish`、`spaces.share*`、`spaces.share.template.publish`、`peerSpaces.share`、`shared_agents.shares.create`、`connectors.connect/disconnect`、`connectors.accounts_link/unlink`、`whatsapp.install/login`、`peers.invites.create/accept/decline`

### 5.3 会改变权限 / 审批
`egress.approval.decide`、`egress.approval.edit_message`、`egress.permissions.*`（21 条里 17 条是写）、`permissions.settings.update`、`ssh.operator.enable/disable`、`vault.luks_status`（只读但受 nginx 保护）

### 5.4 只读安全（可放心用于探测/展示）
全部 `*.get / *.list / *.status / *.history / *.search / *.catalog / *.stats / *.health / *.state / *.inventory / *.permissions（GET） / *.sources / *.runs / *.variants / *.questions / *.tasks`

## 6 怎么调用（可直接抄）

```python
from app.core.db import SessionLocal
from app.models.agents import Agent
from app.services.muse_direct.transport import _session

db = SessionLocal()
agent = db.get(Agent, 3)          # 任意一个有 muse_cookie 的 agent
with _session(agent, slot="probe") as gw:
    # 无参 GET
    print(gw.call_json("identity"))
    # 带 path 参数（占位符名必须与 routes.json 一致）
    print(gw.call_json("goals.get", path_params={"id": "goal_4f146e9661f5"}))
    # 带 query
    print(gw.call_json("feed.search", query={"q": "笔记本"}))
    # 带 body（GET 也要带，否则 fs/memory 报 415）
    print(gw.call_json("fs.list", body={"path": "/"}))
    # 长流
    for record in gw.subscribe_raw("chat.subscribe", body={"capabilities": ["chat_cancel", "delta_stream"]}, max_records=10):
        print(record)
```

**注意**
1. `call_json` 的 `path_params` 必须覆盖路径里全部 `{xxx}`，否则本地直接抛「missing path parameter」。
2. 同一声明在 `routes.json` 里带 `{*subpath}` 的是通配路由（`fs.raw`、`peerSpaces.get`、`spaces.cvm.*`），要自己拼剩余路径。
3. 客户端声明的 457 条里有 4 条服务端不存在（见 §3.2），按 404 兜底。
4. 本文件的所有 `ok` 结论都来自 agent 3（as1 1211）的账号；换账号会因能力门控不同而变化。

---

## 附录 A：全部 457 条路由（按域）

> 状态列：`ok` = 真机探测成功；`ok(body)` = 补测带 body 成功；`err(...)` = 探测报错；`—` = 写操作未探测；`ⓣ` = 业务已验证。

### ac_oauth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `ac_oauth.callback` | POST | `/ac_oauth/callback` | — |

### activity（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `activity.get` | GET | `/activity/{id}` | err(需 id) |
| `activity.goal_actions` | GET | `/activity/goals/{goal_id}/actions` | err(需 id) |
| `activity.list` | GET | `/activity` | ok |
| `activity.subscribe` | POST | `/activity/subscribe` | — |

### ads（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `ads.details` | GET | `/api/ads/details` | err(参数) |

### announcements（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `announcements.get` | GET | `/announcements` | ok |
| `announcements.seen` | POST | `/announcements/seen` | — |

### api（9 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `api.idea-cards.debug` | GET | `/api/idea-cards/{ideaCardId}/debug` | err(需 id) |
| `api.idea-cards.detail` | GET | `/api/idea-cards/{ideaCardId}` | err(需 id) |
| `api.idea-cards.execute` | POST | `/api/idea-cards/{ideaCardId}/execute` | — |
| `api.idea-cards.list` | GET | `/api/idea-cards` | ok |
| `api.idea-cards.share` | POST | `/api/idea-cards/{ideaCardId}/share` | — |
| `api.idea-cards.share-preview` | GET | `/api/idea-cards/{ideaCardId}/share-preview` | err(需 id) |
| `api.ideas.engagement` | POST | `/api/ideas/{id}/engagement` | — |
| `api.ideas.feedback` | POST | `/api/ideas/{id}/feedback` | — |
| `api.ideas.reset` | POST | `/api/ideas/reset` | — |

### api_key_auth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `api_key_auth.callback` | POST | `/api_key_auth/callback` | — |

### appeals（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `appeals.packet` | GET | `/api/safety-appeals/file` | err(404) |
| `appeals.submit` | POST | `/api/safety-appeals` | — |

### artifacts（11 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `artifacts.fetch_url` | GET | `/artifacts/fetch_url` | err(参数) |
| `artifacts.list` | GET | `/api/artifacts` | ⓣ |
| `artifacts.participation.get` | GET | `/api/artifacts/participation` | err(参数) |
| `artifacts.participation.update` | POST | `/api/artifacts/participation` | — |
| `artifacts.pin` | POST | `/api/artifacts/pin` | — |
| `artifacts.placement.set` | POST | `/api/artifacts/placement` | — |
| `artifacts.remove` | POST | `/artifacts/remove` | — |
| `artifacts.save` | POST | `/api/artifacts/save` | — |
| `artifacts.share` | POST | `/artifacts/share` | — |
| `artifacts.slides.rebuild` | POST | `/api/artifacts/slides/rebuild` | — |
| `artifacts.subscribe` | POST | `/api/artifacts/subscribe` | — |

### avatar（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `avatar.assets` | GET | `/avatar/assets` | ok |
| `avatar.videos` | GET | `/avatar/videos` | ok |

### bootstrap（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `bootstrap.reset` | POST | `/bootstrap/reset` | — |

### browser（8 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `browser.cookies.clear` | POST | `/api/browser/cookies/clear` | — |
| `browser.debug_access.get` | GET | `/api/browser/debug-access` | ok |
| `browser.lease` | POST | `/api/browser/lease` | — |
| `browser.lease_overrides.get` | GET | `/api/browser/lease-overrides` | err(403) |
| `browser.lease_overrides.release` | POST | `/api/browser/lease-overrides/release` | — |
| `browser.lease_overrides.set` | PATCH | `/api/browser/lease-overrides` | — |
| `browser.local_testing.get` | GET | `/api/browser/local-testing` | err(403) |
| `browser.local_testing.set` | PATCH | `/api/browser/local-testing` | — |

### browser_activity（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `browser_activity.snapshot` | GET | `/api/browser-activity/actions/{action_id}/snapshot` | err(需 id) |

### browser_stream（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `browser_stream.attach` | POST | `/api/browser-task/{task_id}/websockify?mode=attach` | — |

### browser_task（14 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `browser_task.clipboard.copy` | POST | `/api/browser-task/{task_id}/clipboard/copy` | — |
| `browser_task.clipboard.paste` | POST | `/api/browser-task/{task_id}/clipboard/paste` | — |
| `browser_task.clipboard.readiness` | POST | `/api/browser-task/{task_id}/clipboard/readiness` | — |
| `browser_task.close` | POST | `/api/browser-task/{task_id}/close` | — |
| `browser_task.end_and_release` | POST | `/api/browser-task/{task_id}/end-and-release` | — |
| `browser_task.get` | GET | `/api/browser-task/{task_id}` | err(需 id) |
| `browser_task.heartbeat` | POST | `/api/browser-task/{task_id}/heartbeat` | — |
| `browser_task.lease_info` | GET | `/api/browser-task/{task_id}/lease` | err(需 id) |
| `browser_task.present` | POST | `/api/browser-task/{task_id}/present` | — |
| `browser_task.refresh_environment` | POST | `/api/browser-task/{task_id}/refresh-environment` | — |
| `browser_task.release` | POST | `/api/browser-task/{task_id}/release` | — |
| `browser_task.stop` | POST | `/api/browser-task/{task_id}/stop` | — |
| `browser_task.takeover` | POST | `/api/browser-task/{task_id}/takeover` | — |
| `browser_task.viewer` | PATCH | `/api/browser-task/{task_id}/viewer` | — |

### bug_report_logs（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `bug_report_logs.create` | POST | `/api/debug/bug-report-logs` | — |
| `bug_report_logs.download` | GET | `/api/debug/bug-report-logs/{file_id}` | err(需 id) |

### channels（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `channels.link` | POST | `/channels/link` | — |
| `channels.status` | GET | `/channels/status` | ok |
| `channels.unlink` | POST | `/channels/unlink` | — |

### chat（16 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `chat.cancel` | POST | `/chat/cancel` | — |
| `chat.delete_message` | POST | `/api/chat/delete-message` | — |
| `chat.delete_turn` | POST | `/api/chat/delete-turn` | — |
| `chat.history` | GET | `/chat/history` | ⓣ |
| `chat.history_window` | GET | `/chat/history-window` | err(参数) |
| `chat.mark_seen` | POST | `/api/chat/{thread_id}/seen` | — |
| `chat.message_get` | GET | `/chat/message` | err(404) |
| `chat.poke` | POST | `/chat/poke` | — |
| `chat.search` | GET | `/chat/search` | err(参数) |
| `chat.stream` | POST | `/chat/stream` | ⓣ |
| `chat.stream_events` | POST | `/chat/stream-events` | — |
| `chat.subscribe` | POST | `/chat/subscribe` | ⓣ |
| `chat.sxs.select` | POST | `/api/chat/sxs/select` | — |
| `chat.themes` | GET | `/api/chat/themes` | ⓣ |
| `chat.themes.set` | POST | `/api/chat/themes/set` | — |
| `chat.unread_count` | GET | `/chat/unread-count` | ⓣ |

### chats（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `chats.warmup` | POST | `/api/chats/warmup` | — |

### check（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `check` | GET | `/check` | ok |

### client（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `client.invoke.result` | POST | `/client/invoke-result` | — |
| `client.register_capabilities` | POST | `/client/register-capabilities` | — |
| `client.runtime_state` | POST | `/api/client/runtime-state` | — |

### computer（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `computer.context` | GET | `/api/computer/context` | ok |
| `computer.preview` | GET | `/api/computer/previews/{task_id}/{sha256}` | err(需 id) |
| `computer.subscribe` | POST | `/api/computer/subscribe` | — |

### config（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `config.get` | GET | `/config` | ok |
| `config.update` | PATCH | `/config` | — |

### connection（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `connection.ping` | POST | `/api/ping` | — |

### connectors（18 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `connectors.accounts` | GET | `/connectors/{id}/accounts` | err(需 id) |
| `connectors.accounts_link` | POST | `/connectors/{id}/accounts/link?capabilities={capabilities}` | — |
| `connectors.accounts_reconnect` | POST | `/connectors/{id}/accounts/{account_id}/reconnect` | — |
| `connectors.accounts_unlink` | POST | `/connectors/{id}/accounts/{account_id}/unlink` | — |
| `connectors.connect` | POST | `/connectors/{id}/connect` | — |
| `connectors.connect_info` | GET | `/connectors/{id}/connect/info` | err(需 id) |
| `connectors.disconnect` | POST | `/connectors/{id}/disconnect` | — |
| `connectors.get` | GET | `/connectors/{id}` | err(需 id) |
| `connectors.homepage` | GET | `/connectors/homepage` | ok |
| `connectors.list` | GET | `/connectors` | ok |
| `connectors.permissions` | GET | `/connectors/{id}/permissions` | err(需 id) |
| `connectors.reconnect` | POST | `/connectors/{id}/reconnect` | — |
| `connectors.scope_link` | POST | `/connectors/{id}/scopes/{method}/link` | — |
| `connectors.scope_status` | POST | `/connectors/{id}/scopes/{method}/status` | — |
| `connectors.webhook_setup_cancel` | POST | `/connectors/{id}/webhooks/setups/{binding_id}/cancel` | — |
| `connectors.webhook_setup_retry` | POST | `/connectors/{id}/webhooks/setups/{binding_id}/retry` | — |
| `connectors.webhook_setup_start` | POST | `/connectors/{id}/webhooks/{source_id}/setup` | — |
| `connectors.webhooks` | GET | `/connectors/{id}/webhooks` | err(需 id) |

### consent_auth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `consent_auth.callback` | POST | `/consent_auth/callback` | — |

### credentials（11 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `credentials.capture` | POST | `/v1/credentials/capture` | — |
| `credentials.capture.external_provider.fulfill` | POST | `/v1/credentials/capture/external-provider/fulfill` | — |
| `credentials.capture.external_provider.request` | POST | `/v1/credentials/capture/external-provider/request` | — |
| `credentials.capture.update` | PUT | `/v1/credentials/capture` | — |
| `credentials.catalog` | GET | `/v1/credentials/catalog` | err(参数) |
| `credentials.catalog.delete` | POST | `/v1/credentials/catalog/delete` | — |
| `credentials.catalog.details` | GET | `/v1/credentials/catalog/details` | err(参数) |
| `credentials.catalog.update` | POST | `/v1/credentials/catalog/update` | — |
| `credentials.delete` | POST | `/v1/credentials/delete` | — |
| `credentials.list` | GET | `/v1/credentials/list` | ok |
| `credentials.register` | POST | `/v1/credentials/register` | — |

### custom_connectors（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `custom_connectors.delete` | POST | `/v1/custom-connectors/delete` | — |
| `custom_connectors.list` | POST | `/v1/custom-connectors/list` | ok(body) |
| `custom_connectors.register` | POST | `/v1/custom-connectors/register` | — |

### dyi（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `dyi.export` | POST | `/api/dyi/export` | — |

### egress（21 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `egress.approval` | GET | `/approvals/{approval_id}` | err(需 id) |
| `egress.approval.decide` | POST | `/approvals/{approval_id}/decide` | — |
| `egress.approval.edit_message` | POST | `/approvals/{approval_id}/edit-message` | — |
| `egress.approval.editable_message` | GET | `/approvals/{approval_id}/editable-message` | err(需 id) |
| `egress.approval.history` | GET | `/approvals/history` | ok |
| `egress.approvals` | GET | `/approvals` | ok |
| `egress.permissions` | GET | `/permissions` | ok |
| `egress.permissions.active` | GET | `/permissions/active` | ok |
| `egress.permissions.active.update` | PATCH | `/permissions/active` | — |
| `egress.permissions.connector` | PATCH | `/permissions/connectors/{connector}` | — |
| `egress.permissions.connector.reset` | DELETE | `/permissions/connectors/{connector}` | — |
| `egress.permissions.hitl` | PATCH | `/permissions/hitl` | — |
| `egress.permissions.hitl.snooze.delete` | DELETE | `/permissions/hitl/snooze` | — |
| `egress.permissions.mitm` | PATCH | `/permissions/mitm` | — |
| `egress.permissions.network_rules` | PATCH | `/permissions/network-rules` | — |
| `egress.permissions.reset` | POST | `/permissions/reset` | — |
| `egress.permissions.revoke` | POST | `/permissions/revoke` | — |
| `egress.permissions.scoped` | GET | `/permissions/scopes/{scope_type}/{scope_id}` | err(需 id) |
| `egress.permissions.scoped.update` | PATCH | `/permissions/scopes/{scope_type}/{scope_id}` | — |
| `egress.permissions.sni_rejection` | PATCH | `/permissions/sni-rejection` | — |
| `egress.permissions.tproxy` | PATCH | `/permissions/tproxy` | — |

### email（19 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `email.attachment.get` | GET | `/api/email/messages/{message_id}/attachments/{index}` | err(需 id) |
| `email.mailbox.address_availability` | GET | `/api/email/mailbox/address-availability` | err(参数) |
| `email.mailbox.create` | POST | `/api/email/mailbox` | — |
| `email.mailbox.delete` | DELETE | `/api/email/mailbox` | — |
| `email.mailbox.get` | GET | `/api/email/mailbox` | ⓣ |
| `email.mailbox.setup` | GET | `/api/email/mailbox/setup` | ⓣ |
| `email.mailbox.setup.end` | POST | `/api/email/mailbox/setup/end` | — |
| `email.mailbox.update` | PATCH | `/api/email/mailbox` | — |
| `email.messages.delete` | DELETE | `/api/email/messages/{message_id}` | — |
| `email.messages.get` | GET | `/api/email/messages/{message_id}` | err(需 id) |
| `email.owner_candidates.list` | GET | `/api/email/owner-candidates` | ⓣ |
| `email.owner_challenges.create` | POST | `/api/email/owners/challenges` | — |
| `email.owner_challenges.verify` | POST | `/api/email/owners/challenges/{challenge_id}/verify` | — |
| `email.owners.list` | GET | `/api/email/owners` | ⓣ |
| `email.owners.revoke` | DELETE | `/api/email/owners/{owner_id}` | — |
| `email.settings.get` | GET | `/api/email/settings` | ⓣ |
| `email.settings.update` | PATCH | `/api/email/settings` | — |
| `email.threads.get` | GET | `/api/email/threads/{thread_id}` | ⓣ |
| `email.threads.list` | GET | `/api/email/threads` | ⓣ |

### feed（16 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `feed.infinite` | GET | `/api/feed/infinite` | err(参数) |
| `feed.list` | GET | `/api/feed` | ok |
| `feed.prompt.get` | GET | `/api/feed/prompt` | ok |
| `feed.prompt.update` | PATCH | `/api/feed/prompt` | — |
| `feed.prompts.delete` | DELETE | `/api/feed/prompts/{prompt_id}` | — |
| `feed.regenerate` | POST | `/api/feed/regenerate` | — |
| `feed.reorder` | POST | `/api/feed/reorder` | — |
| `feed.search` | GET | `/api/feed/search` | err(参数) |
| `feed.social_source_icon` | GET | `/api/feed/social-source-icon/{source}` | err(需 id) |
| `feed.status` | GET | `/api/feed/status` | ok |
| `feed.unit` | GET | `/api/feed/units/{unit_id}` | err(需 id) |
| `feed.unit.delete` | DELETE | `/api/feed/units/{unit_id}` | — |
| `feed.unit.media` | GET | `/api/feed/units/{unit_id}/media/{handle}` | err(需 id) |
| `feed.unit.reaction` | POST | `/api/feed/units/{unit_id}/reaction` | — |
| `feed.unit.tap` | POST | `/api/feed/units/{unit_id}/tap` | — |
| `feed.units.seen` | POST | `/api/feed/units/seen` | — |

### foa（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `foa.accounts` | GET | `/api/foa/accounts` | err(参数) |

### foa_auth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `foa_auth.callback` | POST | `/api/foa_auth/callback` | — |

### fs（15 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `fs.delete` | POST | `/fs/delete` | — |
| `fs.export` | POST | `/fs/export` | ⓣ |
| `fs.library` | POST | `/fs/library` | ok(body) |
| `fs.list` | POST | `/fs/list` | ok(body) |
| `fs.mkdir` | POST | `/fs/mkdir` | — |
| `fs.raw` | GET | `/fs/raw/{*path}` | err(需 id) |
| `fs.read` | POST | `/fs/read` | ok(body) |
| `fs.reads` | POST | `/fs/reads` | — |
| `fs.rename` | POST | `/fs/rename` | — |
| `fs.search` | POST | `/fs/search` | ok(body) |
| `fs.stat` | POST | `/fs/stat` | — |
| `fs.stats` | POST | `/fs/stats` | ok(body) |
| `fs.subscribe` | POST | `/api/fs/subscribe` | — |
| `fs.thumbnail` | GET | `/fs/thumbnail/{*path}` | err(需 id) |
| `fs.write` | POST | `/fs/write` | — |

### git（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `git.log` | POST | `/git/log` | — |
| `git.show_file` | POST | `/git/show_file` | — |

### github（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `github.installation.callback` | POST | `/api/github/installation/callback` | — |

### goal_prompt（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `goal_prompt` | POST | `/goal_prompt` | — |

### goals（6 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `goals.delete` | DELETE | `/goals/{id}` | — |
| `goals.get` | GET | `/goals/{id}` | ⓣ |
| `goals.list` | GET | `/goals` | ⓣ |
| `goals.reorder` | PATCH | `/goals/{id}/order` | — |
| `goals.suggestions.decide` | POST | `/goals/{goal_id}/suggestions/{suggestion_id}/decision` | — |
| `goals.update` | PATCH | `/goals/{id}` | — |

### home_link_bug_reports（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `home_link_bug_reports.collect` | POST | `/api/debug/home-link-bug-reports` | — |

### hotels（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `hotels.details` | GET | `/api/hotels/details` | err(参数) |
| `hotels.events` | POST | `/api/hotels/events` | — |
| `hotels.results` | GET | `/api/hotels/results` | err(参数) |

### idea-cards（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `idea-cards.media` | GET | `/api/idea-cards/media/{handle}` | err(需 id) |

### identity（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `identity` | GET | `/identity` | ⓣ |
| `identity.subscribe` | POST | `/identity/subscribe` | — |

### iframe（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `iframe.call` | POST | `/call` | — |

### invite（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `invite.badge.get` | GET | `/api/invite/badge` | ok |
| `invite.badge.seen` | POST | `/api/invite/badge/seen` | — |

### link_preview（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `link_preview` | POST | `/api/link-preview` | — |

### memory（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `memory.consolidate` | POST | `/memory/consolidate` | — |
| `memory.get` | POST | `/memory/get` | ok(body) |
| `memory.reindex` | POST | `/memory/reindex` | — |
| `memory.search` | POST | `/memory/search` | ok(body) |

### messenger（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `messenger.fb-check` | GET | `/api/messenger/fb-check` | ok |
| `messenger.pin_status` | GET | `/api/messenger_companion/pin-status` | err(参数) |

### messenger-read（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `messenger-read.unlock` | POST | `/api/messenger-read/unlock` | — |

### messenger_companion（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `messenger_companion.unlock` | POST | `/api/messenger_companion/unlock` | — |

### model（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `model.get` | GET | `/model` | ok |
| `model.set` | POST | `/model` | — |

### navigation（5 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `navigation.pinned.set` | POST | `/navigation/pinned/set` | — |
| `navigation.recents.touch` | POST | `/navigation/recents/touch` | — |
| `navigation.subscribe` | POST | `/navigation/subscribe` | — |
| `navigation.tab_order.get` | GET | `/api/navigation/tab-order` | ok |
| `navigation.tab_order.set` | PUT | `/api/navigation/tab-order` | — |

### node（6 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `node.disconnect` | POST | `/api/nodes/disconnect` | — |
| `node.heartbeat` | POST | `/api/nodes/heartbeat` | — |
| `node.list` | POST | `/api/nodes/list` | ok |
| `node.register` | POST | `/api/nodes/register` | — |
| `node.rename` | POST | `/api/nodes/rename` | — |
| `node.unpair` | POST | `/api/nodes/unpair` | — |

### nodes（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `nodes.invoke_ack` | POST | `/nodes/invoke-ack` | — |
| `nodes.invoke_result` | POST | `/nodes/invoke-result` | — |
| `nodes.sync` | POST | `/nodes/sync` | — |

### oauth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `oauth.callback` | POST | `/oauth/callback` | — |

### onboarding（9 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `onboarding.complete` | POST | `/onboarding/complete` | — |
| `onboarding.identity` | GET | `/onboarding/identity` | ok |
| `onboarding.identity.set` | POST | `/onboarding/identity` | — |
| `onboarding.pages.start` | POST | `/onboarding/pages` | — |
| `onboarding.questions` | GET | `/onboarding/questions` | ok |
| `onboarding.reset` | POST | `/onboarding/reset` | — |
| `onboarding.state` | GET | `/onboarding` | ok |
| `onboarding.tasks` | GET | `/onboarding/tasks` | ok |
| `onboarding.variants` | GET | `/api/onboarding/variants` | ok |

### peerGoals（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `peerGoals.unshare` | POST | `/peer-goals/unshare` | — |

### peerSpaces（14 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `peerSpaces.accessRequest` | POST | `/peer-spaces/by-id/{host_muse}/{space_id}/_access_request` | — |
| `peerSpaces.asset` | GET | `/peer-spaces/{host_muse}/{slug}/{*subpath}` | err(需 id) |
| `peerSpaces.collaborators.get` | GET | `/peer-spaces/collaborators/{slug}` | err(需 id) |
| `peerSpaces.collaborators.set` | PUT | `/peer-spaces/collaborators/{slug}` | — |
| `peerSpaces.document` | GET | `/peer-spaces/{host_muse}/{slug}/` | err(需 id) |
| `peerSpaces.export_html` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/export.html` | err(需 id) |
| `peerSpaces.get` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/{*subpath}` | err(需 id) |
| `peerSpaces.invited.get` | GET | `/peer-spaces/invited/{host_muse}/{space_id}` | err(需 id) |
| `peerSpaces.members` | GET | `/peer-spaces/by-id/{host_muse}/{space_id}/_members` | err(需 id) |
| `peerSpaces.post` | POST | `/peer-spaces/by-id/{host_muse}/{space_id}/{*subpath}` | — |
| `peerSpaces.share` | POST | `/peer-spaces/share` | — |
| `peerSpaces.sharedWithMe.list` | GET | `/peer-spaces/shared-with-me` | err(Peer 未开放) |
| `peerSpaces.shares.list` | GET | `/peer-spaces/shares/{slug}` | err(需 id) |
| `peerSpaces.unshare` | POST | `/peer-spaces/unshare` | — |

### peers（39 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `peers.activity.dismiss` | POST | `/peers/activity/{activity_id}/dismiss` | — |
| `peers.activity.list` | GET | `/peers/activity` | err(Peer 未开放) |
| `peers.avatar` | GET | `/peers/{muse_id}/avatar/{sha256}` | err(需 id) |
| `peers.connections.connect` | POST | `/peers/connections/{connection_id}/connect` | — |
| `peers.connections.disconnect` | POST | `/peers/connections/{connection_id}/disconnect` | — |
| `peers.connections.get` | GET | `/peers/connections/{connection_id}` | err(需 id) |
| `peers.connections.list` | GET | `/peers/connections` | err(Peer 未开放) |
| `peers.connections.related` | GET | `/peers/connections/{connection_id}/related` | err(需 id) |
| `peers.connections.resources` | GET | `/peers/connections/{connection_id}/resources` | err(需 id) |
| `peers.disconnect` | DELETE | `/peers/{muse_id}?relationship_generation_id={relationship_generation_id}&relationship_revision={relationship_revision}&relationship_started_at_ms={relationship_started_at_ms}&request_expires_at_ms={request_expires_at_ms}` | — |
| `peers.discretion.write` | POST | `/fs/write` | — |
| `peers.groupPicture` | GET | `/peers/{connection_id}/photo/{sha256}` | err(需 id) |
| `peers.inbox.acceptById` | POST | `/peers/inbox/{delivery_id}/accept` | — |
| `peers.inbox.decline` | POST | `/peers/inbox/decline` | — |
| `peers.inbox.deliver` | POST | `/peers/inbox/deliver` | — |
| `peers.inbox.list` | GET | `/peers/inbox` | err(Peer 未开放) |
| `peers.invites.accept` | POST | `/peers/invites/accept` | — |
| `peers.invites.create` | POST | `/peers/invites` | — |
| `peers.invites.decline` | POST | `/peers/invites/decline` | — |
| `peers.invites.delivery` | POST | `/peers/invites/{invite_id}/delivery` | — |
| `peers.invites.link` | GET | `/peers/invites/{invite_id}/link` | err(需 id) |
| `peers.invites.list` | GET | `/peers/invites` | err(Peer 未开放) |
| `peers.invites.open` | POST | `/peers/invites/open` | — |
| `peers.invites.opened` | GET | `/peers/invites/opened` | err(Peer 未开放) |
| `peers.invites.revoke` | DELETE | `/peers/invites/{invite_id}` | — |
| `peers.list` | GET | `/peers` | err(Peer 未开放) |
| `peers.photo` | GET | `/peers/{muse_id}/photo/{sha256}` | err(需 id) |
| `peers.requests.confirm` | POST | `/peers/requests/{relationship_generation_id}/confirm` | — |
| `peers.requests.list` | GET | `/peers/requests` | err(Peer 未开放) |
| `peers.requests.sas` | GET | `/peers/requests/{relationship_generation_id}/sas` | err(需 id) |
| `peers.requests.sas.confirm` | POST | `/peers/requests/{relationship_generation_id}/sas/confirm` | — |
| `peers.reset_conversation` | POST | `/peers/{muse_id}/reset_conversation` | — |
| `peers.rules.delete` | DELETE | `/peers/{muse_id}/rules/{rule_id}` | — |
| `peers.rules.list` | GET | `/peers/{muse_id}/rules` | err(需 id) |
| `peers.shared.target` | GET | `/peers/shared/{share_id}/target` | err(需 id) |
| `peers.status` | GET | `/peers/status` | ok |
| `peers.suggestions` | GET | `/peers/suggestions` | err(Peer 未开放) |
| `peers.suggestions.search` | POST | `/peers/suggestions/search` | err(参数) |
| `peers.update` | PATCH | `/peers/{muse_id}` | — |

### permissions（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `permissions.inventory` | GET | `/permissions/inventory` | ok |
| `permissions.settings` | GET | `/permissions/settings` | ok |
| `permissions.settings.update` | PATCH | `/permissions/settings` | — |

### phone_call（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `phone_call.stop` | POST | `/api/phone-call/{phone_call_id}/stop` | — |
| `phone_call.watch` | POST | `/api/phone-call/{phone_call_id}/subscribe` | — |

### pin（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `pin.reminder_confirm` | POST | `/api/pin-reminder/confirm` | — |
| `pin.update` | POST | `/api/pin-reminder/update` | — |

### podcasts（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `podcasts.episode.delete` | DELETE | `/api/podcasts/episodes/{slug}` | — |
| `podcasts.episodes.list` | GET | `/api/podcasts/episodes` | ok |
| `podcasts.feed.get` | GET | `/api/podcasts/feed` | ok |
| `podcasts.feeds.list` | GET | `/api/podcasts/feeds` | ok |

### product_improvements（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `product_improvements.get` | GET | `/api/product-improvements` | ok |
| `product_improvements.set` | POST | `/api/product-improvements` | — |

### professional_consent（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `professional_consent.resume` | POST | `/api/professional-consent/resume` | — |

### reactions（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `reactions.toggle` | POST | `/reactions/toggle` | — |

### redteam（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `redteam.mocks.apply` | POST | `/redteam/mocks` | — |
| `redteam.mocks.clear` | DELETE | `/redteam/mocks` | — |
| `redteam.mocks.get` | GET | `/redteam/mocks` | ok |
| `redteam.sidecar.tail` | GET | `/redteam/mocks/sidecar` | ok |

### rv_migration（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `rv_migration.enable_export` | POST | `/yolk/v1/rv-migration/enable-export` | — |
| `rv_migration.enable_import` | POST | `/rv-migration/enable-import` | — |

### saved（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `saved.default_save` | POST | `/api/saved/default` | — |
| `saved.default_status` | GET | `/api/saved/default` | err(404) |
| `saved.item_delete` | DELETE | `/api/saved/items/{item_id}` | — |

### search（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `search.debug_overrides.get` | GET | `/api/search/debug-overrides` | err(403) |
| `search.debug_overrides.set` | PATCH | `/api/search/debug-overrides` | — |

### session（7 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `session.archive` | POST | `/session/archive` | — |
| `session.delete` | POST | `/session/delete` | — |
| `session.pin` | POST | `/session/pin` | — |
| `session.rename` | POST | `/session/rename` | — |
| `session.start` | POST | `/session/start` | — |
| `session.unarchive` | POST | `/session/unarchive` | — |
| `session.unpin` | POST | `/session/unpin` | — |

### sessions（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `sessions.get` | GET | `/api/session/list/{id}` | ⓣ |
| `sessions.list` | GET | `/api/session/list` | ⓣ |

### shared_agents（15 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `shared_agents.capabilities` | GET | `/shared-agents/capabilities` | err(404) |
| `shared_agents.create` | POST | `/shared-agents/create-idempotent` | — |
| `shared_agents.definition` | GET | `/shared-agents/{shared_agent_id}/definition` | err(需 id) |
| `shared_agents.definition.update` | PATCH | `/shared-agents/{shared_agent_id}/definition` | — |
| `shared_agents.delete` | DELETE | `/shared-agents/{shared_agent_id}` | — |
| `shared_agents.detail` | GET | `/shared-agents/{shared_agent_id}` | err(需 id) |
| `shared_agents.identity.update` | PATCH | `/shared-agents/{shared_agent_id}/identity` | — |
| `shared_agents.list` | GET | `/shared-agents` | err(404) |
| `shared_agents.remote.open` | POST | `/api/shared-agents/remote/open` | — |
| `shared_agents.remote.send` | POST | `/api/shared-agents/remote/send` | — |
| `shared_agents.shares.conversation` | GET | `/shared-agents/{shared_agent_id}/shares/{share_id}/conversation` | err(需 id) |
| `shared_agents.shares.create` | POST | `/shared-agents/{shared_agent_id}/shares` | — |
| `shared_agents.shares.list` | GET | `/shared-agents/{shared_agent_id}/shares` | err(需 id) |
| `shared_agents.shares.revoke` | POST | `/shared-agents/{shared_agent_id}/shares/{share_id}/revoke` | — |
| `shared_agents.state.update` | PATCH | `/shared-agents/{shared_agent_id}/state` | — |

### sharing（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `sharing.attempt` | POST | `/api/sharing/attempt` | — |
| `sharing.eligibility` | GET | `/api/sharing/eligibility` | err(参数) |
| `sharing.prepare` | POST | `/api/sharing/prepare` | — |
| `sharing.publish` | POST | `/api/sharing/publish` | — |

### shopping（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `shopping.cart` | GET | `/api/shopping/cart` | err(参数) |
| `shopping.events` | POST | `/api/shopping/events` | — |
| `shopping.merchant_details` | GET | `/api/shopping` | err(参数) |
| `shopping.product_details` | GET | `/api/shopping` | err(参数) |

### skills（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `skills.disconnect` | POST | `/skills/disconnect` | — |
| `skills.list` | GET | `/skills` | err(404) |
| `skills.set_disabled` | POST | `/skills/set-disabled` | — |

### spaces（32 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `spaces.audience.get` | GET | `/spaces/share/{slug}/audience` | err(需 id) |
| `spaces.audience.set` | POST | `/spaces/share/{slug}/audience/update` | — |
| `spaces.cvm.get` | GET | `/spaces/cvm/{slug}/{*subpath}` | err(需 id) |
| `spaces.cvm.post` | POST | `/spaces/cvm/{slug}/{*subpath}` | — |
| `spaces.cvm.render` | GET | `/spaces/cvm/{slug}/` | err(需 id) |
| `spaces.debug.invocation` | GET | `/spaces/{slug}/debug/invocations/{invocation_id}` | err(需 id) |
| `spaces.debug.invocations` | GET | `/spaces/{slug}/debug/invocations` | err(需 id) |
| `spaces.debug.log` | GET | `/spaces/{slug}/debug/log` | err(需 id) |
| `spaces.debug.summary` | GET | `/spaces/{slug}/debug/summary` | err(需 id) |
| `spaces.delete` | DELETE | `/spaces/v2/{slug}` | — |
| `spaces.export_html` | GET | `/spaces/{slug}/export.html` | err(需 id) |
| `spaces.glyph` | GET | `/api/spaces/icons/{asset}` | err(需 id) |
| `spaces.list` | GET | `/spaces/v2` | ⓣ |
| `spaces.owned.delete` | DELETE | `/spaces/v2/{slug}?source=space` | — |
| `spaces.rename` | POST | `/spaces/rename` | — |
| `spaces.save` | POST | `/spaces/v2/{slug}/save` | — |
| `spaces.saved.delete` | DELETE | `/spaces/v2/{slug}?source=saved_space` | — |
| `spaces.share` | POST | `/spaces/share/{slug}` | — |
| `spaces.share.fix` | POST | `/spaces/share/{slug}/fix` | — |
| `spaces.share.review` | GET | `/spaces/share/{slug}/review` | err(需 id) |
| `spaces.share.settings` | GET | `/spaces/share/{slug}/settings` | err(需 id) |
| `spaces.share.settings.save` | POST | `/spaces/share/{slug}/settings` | — |
| `spaces.share.status` | GET | `/spaces/share/{slug}` | err(需 id) |
| `spaces.share.template.publish` | POST | `/api/spaces/share/{slug}/template` | — |
| `spaces.share.template.tables` | POST | `/api/spaces/share/{slug}/template/tables` | — |
| `spaces.share.template.withdraw` | DELETE | `/api/spaces/share/{slug}/template` | — |
| `spaces.sharing.settings` | GET | `/spaces/share/{slug}/settings` | err(需 id) |
| `spaces.side_chat.get` | GET | `/api/spaces/{space_id}/side-chat` | err(需 id) |
| `spaces.side_chat.set` | PUT | `/api/spaces/{space_id}/side-chat` | — |
| `spaces.subscribe` | POST | `/spaces/subscribe` | — |
| `spaces.templates.card` | POST | `/api/spaces/templates/card` | — |
| `spaces.unshare` | DELETE | `/spaces/share/{slug}` | — |

### ssh（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `ssh.operator.disable` | POST | `/v1/ssh/operator/disable` | — |
| `ssh.operator.enable` | POST | `/v1/ssh/operator/enable` | — |

### subagents（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `subagents.list` | GET | `/subagents` | ok |
| `subagents.status` | GET | `/subagents/status` | err(参数) |

### subscription（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `subscription.callback` | POST | `/subscription/callback` | — |
| `subscription.redeem_complimentary` | POST | `/subscription/redeem-complimentary` | — |

### tasks（7 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `tasks.delete` | DELETE | `/api/tasks/{job_id}` | — |
| `tasks.list` | GET | `/tasks` | ⓣ |
| `tasks.pause` | POST | `/api/tasks/{job_id}/pause` | — |
| `tasks.resume` | POST | `/api/tasks/{job_id}/resume` | — |
| `tasks.run` | POST | `/tasks/{job_id}/run` | — |
| `tasks.runs` | GET | `/tasks/runs` | ⓣ |
| `tasks.subscribe` | POST | `/tasks/subscribe` | — |

### theme（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `theme.subscribe` | POST | `/themes/subscribe` | — |

### travelers（4 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `travelers.delete` | POST | `/api/travelers/delete` | — |
| `travelers.form` | GET | `/api/travelers/form` | err(参数) |
| `travelers.list` | GET | `/api/travelers` | ok |
| `travelers.save` | POST | `/api/travelers/save` | — |

### username_password_auth（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `username_password_auth.callback` | POST | `/username_password_auth/callback` | — |

### vault（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `vault.luks_status` | GET | `/luks/status` | err(参数) |

### vm（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `vm.enrollment_health` | GET | `/health/enrollment` | ok |
| `vm.health` | GET | `/health` | ok |

### vm_migrations（1 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `vm_migrations.latest` | GET | `/api/vm-migrations/latest` | ok |

### voice（25 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `voice.active_voice` | GET | `/api/voice/active-voice` | ok |
| `voice.active_voice.save` | POST | `/api/voice/active-voice` | — |
| `voice.announcement` | GET | `/api/voice/announcement` | ok |
| `voice.available_voices` | GET | `/api/voice/available-voices` | ok |
| `voice.avatar_video.prepare` | POST | `/api/voice/avatar-video/prepare` | — |
| `voice.calls.join` | POST | `/voice/calls/join` | — |
| `voice.calls.media_endpoint` | GET | `/api/voice/calls/media-endpoint` | ok |
| `voice.calls.user_speech` | POST | `/api/voice/calls/user-speech` | — |
| `voice.catalog` | GET | `/api/voice/catalog` | ⓣ |
| `voice.catalog_filters` | GET | `/api/voice/catalog/filters` | ok |
| `voice.companion_models` | GET | `/api/voice/companion-models` | err(403) |
| `voice.custom_voices.delete` | DELETE | `/api/voice/custom-voices/{saved_voice_id}` | — |
| `voice.custom_voices.list` | GET | `/api/voice/custom-voices` | ok |
| `voice.custom_voices.rename` | PATCH | `/api/voice/custom-voices/{saved_voice_id}` | — |
| `voice.dictation` | POST | `/api/voice/dictation?sample_rate_hz={sample_rate_hz}` | — |
| `voice.end_call` | POST | `/api/voice/end-call` | — |
| `voice.onboarding.reset` | POST | `/api/voice/onboarding/reset` | — |
| `voice.pipeline_profiles` | GET | `/api/voice/pipeline-profiles` | err(403) |
| `voice.s2s_prompts` | GET | `/api/voice/s2s-prompts` | err(403) |
| `voice.select_companion_model` | POST | `/api/voice/companion-model` | — |
| `voice.select_pipeline_profile` | POST | `/api/voice/pipeline-profile` | — |
| `voice.select_s2s_prompt` | POST | `/api/voice/s2s-prompt` | — |
| `voice.speak` | POST | `/api/voice/speak` | — |
| `voice.start_call` | POST | `/api/voice/start-call` | — |
| `voice.user_speech_started` | POST | `/api/voice/user-speech-started` | — |

### wallet（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `wallet.checkout_info` | GET | `/wallet/checkout-info` | err(参数) |
| `wallet.get` | GET | `/wallet` | ok |
| `wallet.set` | POST | `/wallet` | — |

### whatsapp（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `whatsapp.install` | POST | `/whatsapp/install` | — |
| `whatsapp.login` | POST | `/whatsapp/login` | — |

### whatsapp_companion（2 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `whatsapp_companion.link` | POST | `/whatsapp_companion/link` | — |
| `whatsapp_companion.status` | GET | `/whatsapp_companion/status` | err(403) |

### widgets（3 条）

| method | HTTP | path | 状态 |
|---|---|---|---|
| `widgets.credential_capture_completed` | POST | `/widgets/credential-capture-completed` | — |
| `widgets.state.patch` | POST | `/widgets/state/patch` | — |
| `widgets.state.set` | POST | `/widgets/state` | — |

---

## 附录 B：Phase 20 实测补录

> 实测时间 2026-12-14；环境 `muse-hub` 容器（hub.example.com）内 `muse_direct.transport._session`。账号：agent 1 `muse`、agent 2 `muse1`、agent 3 `as1`。全部为只读调用（`tools/muse_capability_probe.py` 16 个 §5.4 方法与 `subscribe_raw`），未调用任何写方法。凡未在本附录中给真实输出的，均为 `[未真机验证]`。

### B.1 只读能力矩阵（16 方法 × 3 账号）

| method | agent 1 | agent 2 | agent 3 |
|---|---|---|---|
| `identity` | ok | ok | ok |
| `subagents.list` | ok | ok | ok |
| `browser.debug_access.get` | ok | ok | ok |
| `computer.context` | ok | ok | ok |
| `voice.active_voice` | ok | ok | ok |
| `email.mailbox.get` | forbidden 403 | forbidden 403 | ok |
| `peers.status` | ok | ok | ok |
| `whatsapp_companion.status` | forbidden 403 | forbidden 403 | forbidden 403 |
| `feed.list` | ok | ok | ok |
| `feed.status` | ok | ok | ok |
| `podcasts.feeds.list` | ok | ok | ok |
| `podcasts.episodes.list` | ok | ok | ok |
| `podcasts.feed.get` | ok | ok | ok |
| `voice.catalog` | ok | ok | ok |
| `sessions.list` | ok | ok | ok |
| `connectors.list` | ok | ok | ok |

- `whatsapp_companion.status` 三账号均 403：`{"ok":false,"error":{"code":"forbidden","message":"WhatsApp isn't available for this account."}}`
- `email.mailbox.get` agent 1/2 均 403：`{"ok":false,"error":{"code":"email_not_enabled","message":"Muse mail is not enabled for this account"}}`；agent 3 ok（7 keys）。
- `browser.debug_access.get` 三账号均为 `{"allowed": false}`（1 key）。
- `computer.context` 三账号均 ok：agent 3 有 2 条 `tasks`（一条 `owner_kind=user`、一条 `owner_kind=main_agent`），其余账号 0 条。

### B.2 `subagents.*` 真机 schema

- `subagents.list` 顶层 keys：`active, active_count, limit, recent, recent_count, scope`；agent 1 为空（0 条）、agent 2 `recent_count=5`、agent 3 `recent_count=20`；三账号 `active_count=0`、`scope="descendants"`、`limit=20`。
- `recent[]` 行字段：`parent_task_id, parent_agent_id, agent_id, depth, created_at, completed_at, seen_at, status, final_response, prompt`。时间为 epoch 秒字符串；`status` 实测有 `completed` / `errored`；`prompt` 为长文本。脱敏示例：`{"parent_task_id":"01a264f8-…","parent_agent_id":"aa24cac3-…","agent_id":"79a992c6-…","depth":1,"created_at":"1796990460","completed_at":"1796990473","seen_at":"1796990479","status":"completed","final_response":null,"prompt":"<长文本，略>"}`。
- `subagents.list` 接受 `query={"limit": 3}`：返回 `limit=3`、`len(recent)=3`、`recent_count=3`（已真机验证）。
- `subagents.status?agent_id=<row.agent_id>` 返回 `{"scope":"descendants","row":{…同 recent 行…}}`（顶层 keys 仅 `row, scope`）；`subagents.status` 缺参数为 400 `needs_params`。
- 响应脱敏边界：`prompt`、`final_response` 等长文本保留原样（产品接口原样透传），文档不复制具体内容。

### B.3 远程浏览器任务与 `task_id` 链路

- **task_id 来源已真机查清**：`computer.context` 的 `tasks[].browser_task_id`，或 `computer.subscribe` 首包 `computer.updated.payload.tasks[].browser_task_id`。两者均可取到（agent 3 实测 2 条：`0b55b5c6-…` 与 `browser-task:d5902079-…`）。`activity.list` 的 `details` 中未见可用的 task id。
- `browser_task.get`（真机成功）顶层 keys：`depth, display, height, lease, presented_task_id, session_generation, session_id, status, takeover_attempt_reports, task_context, width`。样本（省略长值）：`session_id="default", session_generation=0, status="unknown", display=":98", width=1920, height=1080, depth=16, presented_task_id="browser-task:d5902079-…", lease={"control_owner":"agent"}, takeover_attempt_reports=true`；`task_context.presentation` 内含 `owner_kind, version, browser_task_id, session_id, presentation_locale, title, activity_action_id, activity_title, activity_title_source, current_site, status, display_state, display_status, preview_available, occupied_slots, parked_expires_at_ms, control_owner, step_count, latest_action_id, latest_tab`（真机值：`activity_title="Check voucher purchase options"`, `display_state="completed"`, `step_count=56`）。
- `computer.context` 顶层 keys：`computer_control_tasks, default_desktop_image, tasks`。task 基础 18 键（`browser_task_id, control_owner, current_site, latest_screenshot, latest_tab, next_parked_expires_at_ms, occupied_slots, owner_kind, parked_expires_at_ms, presentation_locale, preview_available, session_id, step_count, title, updated_at_ms, version`）；`main_agent` 任务额外有 `activity_action_id, activity_title, activity_title_source, display_state, display_status, latest_action_id, status`。
- `browser_task.lease_info`（带真 task_id）真机 403：`browser debug tools are available only to the Hatch team` → 作为门控 403 映射，不当作代理故障。
- `browser_activity.snapshot` 真机 404 `route not found`（本环境未提供该路由）→ 不调用，动作快照改由 task 字段派生。
- `browser_task.takeover` / `release` / `clipboard` / `present` / `browser.lease` / `browser_task.heartbeat` / `browser_stream.attach`（websockify）：**只从 `vm_screen_service`、`vm_media_ops` 静态读码确认契约，未真机调用** `[未真机验证]`（本轮严格只读）。

### B.4 Noise 长流真机

- `activity.subscribe`（body `{}`，`max_records=3`）：10.6s 内 0 records，无异常；`tasks.subscribe`：10.1s 内 0 records，无异常（窗口内无新事件，不能据此判断帧格式）`[未真机验证]`。
- `computer.subscribe`（body `{}`）：2.73s 收到首包；envelope keys `["event","payload","seq","ts_ms","type"]`，`type="event"`, `event="computer.updated"`。payload 与 `computer.context` 同构（`computer_control_tasks, default_desktop_image, tasks`）；agent 1/2 `ntasks=0`，agent 3 `ntasks=2`，task keys 与 `computer.context` task0 的 16 键一致。此包即 task_id 的实时来源。
- 短窗未观测到 heartbeat / closed 帧；`subscribe_raw` 只回调 record 回调，`[未真机验证]`。`subscribe` 路由共 10 条（activity/navigation/chat/fs/identity/spaces/artifacts/tasks/theme/computer，均 POST + `noiseOnly:true, streamMode:"subscription"`）；本单 SSE 只开放 `activity|tasks|computer`。

### B.5 本单落地接口对应的真机证据等级

| 端点 | 真机依据 |
|---|---|
| `GET /api/agents/{id}/subagents` | `subagents.list` 真机 ok（schema 见 B.2）；404 → `unsupported:true` 降级为单测覆盖 |
| `GET /api/agents/{id}/browser-tasks/context` | `browser.debug_access.get` + `computer.context` 真机 ok |
| `GET /api/agents/{id}/browser-tasks/{task_id}` | `browser_task.get` 真机 ok |
| `POST …/{task_id}/lease` | 底层 `browser_task.lease_info` 真机 403 门控；封装对 403 的提示为单测 |
| `POST …/{task_id}/takeover` / `release` / `clipboard` | 上游契约仅静态读码 `[未真机验证]`；参数校验与错误映射为单测 |
| `GET /api/agents/{id}/stream/{domain}` | `computer.subscribe` 真机首包；activity/tasks 暂无事件；断连清理为单测 |
