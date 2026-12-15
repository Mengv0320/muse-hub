# Muse Hub 全链路冒烟与深度审计报告（docs/11）

> 审计对象：Muse Hub v1.1.6 后端 + Vue 前端 + 冒烟/回归脚本
> 审计日期：2026-12-12
> 运行环境：Windows 11、Python 3.13.3（backend/.venv）、Node v24.16.0、npm 11.13.0
> 执行口径：本地隔离 TestClient + 临时 SQLite；外部 Meta/muse-cli 均以桩替代，不触碰线上真实账号
> 报告红线：不写入真实服务器 IP、密码、Cookie、Webhook URL 或个人隐私；个人邮箱样式测试常量只做脱敏描述。

## 0. 结论摘要

- **18/18 冒烟场景 sandbox 全 PASS**，readonly 模式 4 PASS / 14 SKIP / 0 FAIL。
- **P0 = 0**：未发现可直接导致未授权接管、批量数据泄露或不可逆数据损坏的阻断级缺陷。
- **P1 = 4**：登录限流可绕过、运行状态机缺少全链路 CAS、异常原文进入用户可见消息、管理 JWT 进入 URL/访问日志。
- **P2 = 9**：SSRF 校验缺口、Gateway 池竞态/泄漏、live-status N+1 与索引缺失、模型-DDL 漂移、API 契约漂移、文档过期、时区静默回退、密文投递静默失败、VM 会话无 TTL。
- **P3 = 8**：魔数/阈值分散、前端硬编码样式与防连点不足、轮询兜底静默、时间辅助重复、版本号漂移、测试邮箱常量、XSS 防御纵深、异常吞没诊断弱。
- 本轮仅新增/修复**冒烟脚本**，未改 backend/app 与 frontend 生产代码；P1/P2/P3 均按“先审后改”红线只给方案，等待总指挥拍板。

## 1. 冒烟测试执行总表

### 1.1 本地基线与静态门禁

| 项目 | 命令 | 实测结果 | 判定 |
|---|---|---|---|
| 后端全量测试 | cd backend && .venv/Scripts/python.exe -m pytest -q | 174 项全部通过；1 个 Starlette TestClient 的 anyio.abc.BlockingPortal DeprecationWarning；退出码 0 | PASS |
| 前端类型与构建 | cd frontend && npm run build | vue-tsc --noEmit && vite build 退出码 0；1653 modules；2.21s；index-B6teis6d.js 366.67 kB（gzip 108.88 kB） | PASS |
| 后端函数行数 | AST 扫描 backend/app | 85 个文件、628 个函数、**0 个 >50 行** | PASS |
| 测试/脚本函数行数 | AST 扫描 backend/tests、backend/scripts | tests 281 函数 0 超标；scripts 82 函数 0 超标 | PASS |
| Vue 文件行数 | 扫描 frontend/src/**/*.vue | 35 个文件、**0 个 >300 行**；最大 ChatStage.vue 298 行 | PASS |
| 防泄密扫描 | 对 git ls-files 的 191 个已跟踪文件 + 9 个新增/未跟踪文件（共 200 个文本文件）做正则扫描 | 0 个公网 IPv4；0 个私钥片段；27 处 hatch_sess= 均为代码/测试夹具；1 处个人邮箱样式测试常量（backend/tests/test_task07_secret_and_channel_ops.py:51，本报告不转写原文，建议改为 example.com） | PASS（附建议） |

> 基线补充：pytest --collect-only -q 按文件汇总为 11+22+20+11+21+6+6+6+7+11+16+5+5+7+6+12+2 = **174** 项，与运行输出一致。

### 1.2 18 项全链路冒烟实测（sandbox，本地隔离库）

命令：

    cd backend
    .venv/Scripts/python.exe scripts/smoke_full_e2e.py --local --mode sandbox --password "$SMOKE_PASSWORD"

结果：**18 passed / 0 failed / 0 skipped，总耗时 29.4s（最终复核 28.3s），退出码 0**。

| # | 场景 | 结果 | 耗时 | 关键断言/副作用 |
|---|---|---|---:|---|
| 01 | 鉴权与限流 | PASS | 2307.8 ms | 正确登录；错密 401；无 Token 访问 /api/agents 401；同一 XFF 第 11 次 429 |
| 02 | WebSocket 实时通道 | PASS | 19.4 ms | /api/ws?token= 建连、subscribe ack、发消息收到 message.created |
| 03 | 频道与接力上限 | PASS | 29.7 ms | 建群、改名/改 max_hops、成员 auto_reply、静音取消 queued、删群 |
| 04 | 并发运行与关单顺序 | PASS | 18.7 ms | 同 Agent 旧 running 回复后关闭旧 run；新 queued 保留 |
| 05 | 单人/全部停止生成 | PASS | 17.9 ms | 带/不带 agent_id 均取消 run；cancel_chat 被调用；Agent 回 idle |
| 06 | 实时进度条接口 | PASS | 14.8 ms | elapsed_seconds>=45、stalled=true、queued queue_position=2、recent_steps 有 progress |
| 07 | 敏感凭证卡片 | PASS | 30.0 ms | receipt 脱敏为 dem***@example.com；DB/日志/导出零明文；external poll 一次性 |
| 08 | 选择卡与审批卡 | PASS | 31.1 ms | 选项锁定；非法选项 409；审批 approve；native PIN 错码 403、正确 PIN allow_once |
| 09 | 媒体附件闭环 | PASS | 40.0 ms | PNG 上传并附消息；?token= 下载；.exe 400；>10MB 413；VM 附件保留 .png |
| 10 | 三层记忆与烧录 | PASS | 55.4 ms | Tier1 钉选/编辑/删除；摘要/历史；burn-memory 备份与单块幂等合并 |
| 11 | 人格与全军团同步 | PASS | 22.1 ms | burn-persona 三件套；prompt-preview 瘦身；USER.md/AGENTS.md 同步 + 备份 |
| 12 | 旁聊会话隔离 | PASS | 29.0 ms | main/custom/side_chat 与 dm/general/off 保存回读；meta-sessions；member session 持久化 |
| 13 | 官方 App 防串频 | PASS | 8.7 ms | 外部 device/exec 被标记；本机事件放行；#general 目标解析 |
| 14 | 定时任务与立即执行 | PASS | 22969.5 ms | 建/改/run-now/删；WS message.created 含 ⏰；last_status=ok；muse-native 列表 |
| 15 | VM 文件与防穿越 | PASS | 50.7 ms | 列目录过滤 .ssh；上传 base64 路径；?token= 下载；../ 与 SOUL.md 400；删除 |
| 16 | 网络检测与热代理 | PASS | 1259.3 ms | PUT default_proxy 回读；热读取；非法协议 400；check-network 2 targets |
| 17 | OpenAI /v1 网关 | PASS | 17.1 ms | models 含 muse-pool；非流式；SSE [DONE]；旧 Key 401、新 Key 200 |
| 18 | 聊天记录导出 | PASS | 24.0 ms | Content-Disposition attachment + filename*=UTF-8''；Markdown 完整；哨兵零出现；pdf 400 |

> 场景 14 的 22.97s 为 WS TestClient 关闭等待造成的耗时尖峰，不影响 PASS；建议后续用原生 uvicorn + httpx WS 复测以区分服务端广播耗时。

### 1.3 readonly 模式

命令同上，--mode readonly。结果：**4 passed / 0 failed / 14 skipped，2.8s，退出码 0**。

| 结果 | 场景 | 说明 |
|---|---|---|
| PASS | 01 鉴权与限流 | 只做登录/错误登录/限流，不建频道或 Agent |
| PASS | 06 实时进度 | 读取现有频道 live-status，允许 items=0 |
| PASS | 14 定时任务 | 只 GET 列表总数 |
| PASS | 18 导出 | 只 GET 现有频道 Markdown 并校验响应头 |
| SKIP | 15 VM 文件 | 无已登录直连 Agent，安全跳过 |
| SKIP | 17 OpenAI | 未配置 Key，安全跳过；不伪造 Key |
| SKIP | 02-05、07-13、16 | 写链路，readonly 模式明确 SKIP |

### 1.4 脚本与可重复性

- 新增：backend/scripts/smoke_support.py（191 行）、smoke_scenarios_a.py（138）、b.py（158）、c.py（119）、d.py（157）、e.py（172）、smoke_full_e2e.py（174）。
- sandbox 使用 tempfile 唯一 DB，finally 逆序删除测试频道/Agent；进程结束删除 -wal/-shm；测试密码只从 CLI/环境变量读取。
- 外部网络全部以桩替代：_VmGateway、workspace_service 内存网关、openai_compat._reply_text；不向真实 Meta 或 Webhook 发送请求。
- 已知局限：未启动 8910 真实服务；未在真实浏览器/375px 设备上跑视觉回归；XSS 结论来自源码静态审计；test_e2e_full_journey.py 与本冒烟脚本职责互补，不重复计入 174 项。

## 2. 分级问题清单

> 分级口径：P0 = 可直接接管/批量泄露/不可逆损坏；P1 = 高概率绕过安全边界或破坏核心状态机；P2 = 特定条件可利用、性能/契约/可维护性风险；P3 = 低风险质量与防御纵深问题。每条均给出可定位证据；标“方案”的条目本轮不修改生产代码。

### 2.1 P0（0 条）

本轮未发现 P0。已覆盖检查：未授权管理接口、Agent Token 伪造、SQL 注入、VM 路径穿越、密钥/密码/Cookie/Webhook 明文落库或入日志、消息导出泄露、破坏性迁移。对应通过证据见 2.5。

### 2.2 P1（4 条）

| 编号 | 位置（文件:行号） | 问题描述与证据 | 影响面 | 建议修复方案 |
|---|---|---|---|---|
| P1-01 | backend/app/routes/auth.py:24-26、:29-34 | _client_ip 直接取 X-Forwarded-For 首段且不校验可信代理；_check_login_rate 只按该值计数。实测：同一 XFF 连续错密第 11 次返回 429；每次换一个伪造 XFF 则始终 401，限流被完全绕过。冒烟 01 已固化该行为。 | 管理后台可被无限口令爆破；任意伪造 IP 还会让 _login_failures 字典无界增长，形成内存放大。 | 只信任配置的代理 CIDR；从右向左取第一个非可信 hop；按“IP + 用户名 + 全局”三键限流；字典加 TTL/容量上限；补“轮换 XFF 仍被限流”回归测试。 |
| P1-02 | backend/app/services/muse_direct_runner.py:862-864、:988-990、:906-939 | _prepare_run 的 queued->running UPDATE 未检查 rowcount，多进程可同时置 running；_fail_run 直接 UPDATE status=failed 无状态 guard，实测把已 cancelled 的 run 调 _fail_run 后变成 failed；_finish_success 在 :906 只 refresh 一次，:922 已发布回复，:937 才 CAS running->done，取消窗口内仍可能发出回复。 | 重复回复、取消后继续输出、cancelled 被覆盖为 failed；_agent_workers 仅是进程内 dict，无法跨进程互斥。 | 所有状态迁移改为 CAS 并校验 rowcount==1；_fail_run 加 status IN ('queued','running')；发布消息前在同一事务再次确认 running，或先 CAS 到 closing 再发布；补双进程/取消竞态测试。 |
| P1-03 | backend/app/services/muse_direct_runner.py:1028-1031、:950-963；backend/app/routes/openai_compat.py:248-251 | 普通异常走 _fail_run(..., str(error))，原文写入 AgentRun.error_detail；_failure_notice 再把 detail[:120] 拼进用户可见 system 消息；OpenAI 兼容层把 MuseDirectError 原文转 AppError 502。异常可能包含内部 URL、代理地址、上游响应片段。 | 内部拓扑/上游细节泄露给普通成员；错误详情进入导出与前端。 | 建立异常分类到中文安全文案的映射；原始异常只进脱敏结构化日志（保留 request_id）；DB 只存 error_code，不存原文；对外统一“上游服务暂时不可用”；补哨兵异常文本不得出现在消息/导出/日志的测试。 |
| P1-04 | backend/app/routes/agents.py:278-289；backend/app/routes/media.py:51-59；backend/app/routes/channels.py:283-290；frontend/src/stores/ws.ts:69 | 下载、媒体、导出均接受 query token；WS 建连把管理 JWT 放进 URL。uvicorn/反向代理 access log 默认记录完整 query string，JWT 可进入访问日志、代理日志、浏览器历史。 | 管理会话被日志读取者重放；令牌生命周期内可完全接管后台。 | 改为一次性、短 TTL、绑定资源与用途的下载票据；WS 用短期 ticket 换取连接，或改用 Sec-WebSocket-Protocol/HttpOnly Cookie；反代日志只记录 $uri 不记录 $request；票据失败即审计告警。 |

### 2.3 P2（9 条）

| 编号 | 位置（文件:行号） | 问题描述与证据 | 影响面 | 建议修复方案 |
|---|---|---|---|---|
| P2-01 | backend/app/services/notification_service.py:94-100、:110-116；backend/app/routes/settings.py:61-80 | webhook_url 仅校验 http/https，default_proxy 仅校验协议前缀，均不拦截私网、回环、链路本地与云元数据地址；check-network 还能直接传任意 proxy 且 follow_redirects=True。 | 管理员账号被钓鱼后可作为 SSRF 跳板探测内网/元数据；默认代理可能把全部 Muse 流量导向内网。 | 统一 URL 安全校验：解析 DNS 后拒绝 127/8、10/8、172.16/12、192.168/16、169.254/16、::1、fc00::/7；禁止重定向到私网；代理增加域名/IP allowlist；补 SSRF 单测。 |
| P2-02 | backend/app/services/muse_direct_client.py:129-144、:156-168 | _acquire_pooled 在 _POOL_LOCK 外 _open_gateway，两个线程可同时打开并互相覆盖池项，旧 Gateway 无引用泄漏；clear_gateway_pool 对 2 秒内拿不到锁的条目已从池移除却不 close。 | 长跑进程句柄/连接缓慢泄漏；代理切换后旧连接残留；并发下同 key 多连接。 | 按 key 增加创建锁或 future，只允许一个 opener；清理时把超时条目交给后台 reaper 重试 close；补并发 acquire 与强制清池测试。 |
| P2-03 | backend/app/models/runs.py:15-25；backend/app/services/live_status_service.py:141-151、:121-138 | AgentRun 只有 UNIQUE(trigger_message_id,agent_id)，无 (channel_id,status) 复合索引；每次 live-status 先查 active runs，再逐 run db.get(Agent) 和 _recent_steps 查询，形成 N+1。 | 频道多、活跃 run 多时轮询放大 SQLite 读锁与延迟；SSE/前端 2.2 秒轮询会持续放大。 | 新增 ix_agent_runs_channel_status(channel_id,status)（表结构变更，仅方案）；一次 join/selectinload Agent，steps 用 run_id IN 批量取；对 live-status 做 1 秒内短缓存。 |
| P2-04 | backend/app/models/scheduled_job.py:7-33；backend/app/models/role_preset.py:9-29；backend/app/core/db.py:117-150 | 两模型使用独立 MetaData + __table__，不进入 Base.metadata；ORM 无 ForeignKey/relationship；建表完全手写 CREATE TABLE，索引也手写。模型字段与 DDL 已存在漂移风险，且迁移不可追踪。 | 后续改字段容易只改模型或只改 DDL；测试库与线上库结构可能不一致；无法用 Alembic 审计。 | 大版本迁移时并入 Base.metadata 并引入 Alembic；过渡期加 schema 快照测试（PRAGMA table_info 对比模型）；禁止再新增手写 DDL。 |
| P2-05 | backend/app/routes/cloud_login.py:17-51；backend/app/routes/vm_screen.py:25-63；backend/app/routes/tasks.py:74、:102；backend/app/routes/openai_compat.py:224、:258；frontend/src/api/endpoints.ts:104-108 | 多个路由无 response_model，实际返回 dict 与 OpenAPI 契约不一致；前端 stopGenerating 声明 {cancelled_runs:number}，后端返回 {channel_id,cancelled_run_ids}，调用方未消费返回值，属于静默契约漂移。 | 前端字段读错时无编译错误；接口文档与真实响应不符；后续重构易回归。 | 为所有管理路由补 Data[...] response_model；统一 stop-generating 为 cancelled_run_ids 并同步 TS 类型；加 OpenAPI 契约快照测试。 |
| P2-06 | docs/02-schema-and-api-contract.md:5-20、:21-74；README.md:132 | docs/02 只列旧 11 张表和旧路由，未记录 scheduled_jobs、role_presets、app_settings 及 /api/scheduled-jobs、/api/role-presets、/api/settings、/v1、live-status、burn-memory、burn-persona、meta-sessions、health-check、export、ws；README 写 external_http，实际 transport 为 external_poll/external_ws。 | 新成员按文档开发会接错协议；审计/交接成本高。 | 以本报告 1.2 的场景为索引补齐 docs/02；README 改为实际 transport 枚举；CI 增加路由清单与文档关键字段比对。 |
| P2-07 | backend/app/services/scheduler_service.py:32-38；backend/app/schemas/scheduled_job.py:25、:42 | _tzinfo 对未知时区静默回退 +8；schema 未限制时区枚举，用户填错不会报错，任务在错误时间触发。 | 定时任务错时/漏跑，且难以发现。 | timezone 改为 Literal 支持列表或 zoneinfo 校验；未知时区返回 422；补非法时区测试。 |
| P2-08 | backend/app/services/secret_service.py:160-173 | _deliver_direct 对非认证异常 except Exception: return，不记录、不通知、不标记失败；卡片已显示成功但实际未送达。 | 敏感凭据派发静默丢失，用户误以为 Agent 已收到。 | 记录 delivery_id + 异常类名（不含密文）；更新 delivery 状态 failed；通知管理员并可重试；补失败可观测性测试。 |
| P2-09 | backend/app/services/vm_screen_service.py:166-189、:236-253 | start_screen 只弹旧 token，不关闭旧会话、不设置 TTL；只有 close_browser=True 才清 _by_agent/_by_token；长时间不释放会常驻内存与上游 browser task。 | 多用户/多次打开后内存增长；旧 browser task 占用额度；无自动回收。 | 增加 created_at/last_seen_at 与 TTL reaper；启动新会话时显式 release 旧 task；提供后台定时清理；补 TTL 测试。 |

### 2.4 P3（8 条）

| 编号 | 位置（文件:行号） | 问题描述与证据 | 影响面 | 建议修复方案 |
|---|---|---|---|---|
| P3-01 | backend/app/services/muse_direct_client.py:20-27；backend/app/services/live_status_service.py:13-15 | 进度/卡顿阈值分散：GW_TTL_SECONDS=240、PROGRESS_THROTTLE_SECONDS=1.5、SILENT_PROGRESS_SECONDS=12、SILENT_STALL_SECONDS=35、SILENT_NOTICE_INTERVAL_SECONDS=10；live_status 又定义 STALLED_SECONDS=35、RECENT_STEP_LIMIT=8，两处 35 秒可能漂移。 | 调整卡顿判定时易只改一处，前后端表现不一致。 | 收敛到 app/core/thresholds.py 或 settings，通过依赖注入读取；补阈值一致性测试。 |
| P3-02 | frontend/src 全局扫描；frontend/src/components/LiveProgressBar.vue:125-137；frontend/src/components/ScheduledJobsSection.vue:134-149 | 静态扫描约 1364 个硬编码 #hex 颜色、212 个 button、51 个 :disabled；LiveProgressBar 无 disabled，ScheduledJobsSection 无 disabled，重复点击可能重复提交。 | 主题不一致；弱网下重复请求。 | 抽 design tokens；抽 BaseButton 统一 loading/disabled；所有写操作加 pending 锁。 |
| P3-03 | frontend/src/components/LiveProgressBar.vue:76-95；frontend/src/stores/ws.ts:81、:100-108；CloudLoginModal.vue:57；VmScreenModal.vue:51 | live 轮询 2200ms + tick 1000ms；ws 25s ping、退避重连并重发订阅但不清理已删除频道；CloudLogin 2s/5s、VmScreen 5s；多处 catch 静默。 | 空闲时仍耗电/耗请求；切换频道后旧订阅残留；错误无感知。 | 优先 WS 推送，轮询仅作 30s 兜底；document.visibilityState=hidden 暂停；统一 poller 管理生命周期；订阅表按频道增删；catch 上报一次限频错误。 |
| P3-04 | backend/app/services/live_status_service.py:27-45；backend/app/services/scheduler_service.py:25-29；backend/app/services/muse_direct_runner.py:311-316 | 三套时间辅助并存：_as_aware、_as_utc、有意 naive UTC；SQLite DateTime(timezone=True) 读回可能 naive，靠各处兜底。 | 跨时区/夏令时边界可能错判；重复代码易漏改。 | 建 app/core/time.py 统一 aware UTC；DB 边界统一转换；scheduler 用 zoneinfo；补 naive/aware 回归测试。 |
| P3-05 | backend/app/core/config.py:24；frontend/package.json:3 | 后端 app_version=0.1.0，前端 package version=0.1.0，与 docs/11 背景 v1.1.6 不一致；发版无法从运行时确认版本。 | 运维排障时版本误判；灰度/回滚核对困难。 | 以构建参数注入单一版本号；/api/health 返回 git sha + version；CI 校验三处一致。 |
| P3-06 | backend/tests/test_task07_secret_and_channel_ops.py:51 | 测试常量使用个人邮箱样式（本报告不转写原文），虽非生产密钥，但违反“禁止隐私”红线。 | 仓库历史可能保留个人标识；外部贡献者误用。 | 改为 user@example.com 或 example.test；全仓加邮箱域名白名单扫描。 |
| P3-07 | frontend/src/components/MessageBubble.vue:78-79；frontend/src/utils/markdown.ts:8-14、:16-41 | v-html 渲染 markdown 生成的 html；当前 renderInline 先转义 & < > 双引号，仅插入受控 strong/em/a/code/span，链接仅 https?://，静态审计未发现可利用 XSS。 | 防御依赖手写转义；未来新增标签/属性可能破防。 | 引入 DOMPurify 作为第二道防线；CSP 禁止 inline script；补恶意 markdown 测试。 |
| P3-08 | backend/app/services/muse_direct_runner.py:221-232、:235-251；backend/app/routes/tasks.py:62-67；backend/app/services/hosted_runner.py:200-201；backend/app/services/cloud_login_cdp.py:97-109；backend/app/services/scheduler_service.py:334-335 | 多处 except Exception 后 pass/return []/仅 warning 类型名，缺少上下文与指标；进度步骤失败、原生任务列表失败会被静默吞掉。 | 线上问题无法定位；用户看到空列表但不知道原因。 | 收窄异常类型；至少 logger.warning 带 run_id/agent_id；进度失败可降级但计数；任务列表失败返回明确错误而非 []。 |

### 2.5 审计通过项（不作为问题计数）

- 任务租约：backend/app/services/task_service.py:383-403 使用 DB 侧 lease_expires_at 比较 + CAS，未发现先查后改 TOCTOU。
- SQL 注入：全仓 SQLAlchemy 查询参数化，未发现字符串拼接用户输入；手写 DDL 仅用于固定表名/列名。
- 路径穿越：muse_direct_client._normalize_vm_path/_normalize_vm_subdir 拒绝绝对路径与 ..；workspace 灵魂文件白名单；冒烟 15 验证 ../ 与 SOUL.md 均 400。
- 凭据存储：密码 bcrypt；Agent token SHA-256 + hmac.compare_digest；Webhook/OpenAI Key 用 Fernet 加密；公开设置掩码。
- 敏感派发：冒烟 07 在 messages、agent_runs、agent_run_steps、caplog、导出中零明文；external poll 只返回一次。
- 认证边界：未带 token 的 WS close 4401；非 admin 4403；媒体/下载/导出 query token 仍校验 admin；/v1 使用独立 sk-muse Key。
- 日志：webhook 失败日志只记录异常类名，未出现 URL；未发现密码/Cookie/API Key 明文日志。
- XSS：MessageBubble 是唯一 v-html 点；markdown.ts 先转义再插入受控标签，当前无可利用链。
- 移动端：375px 下大弹窗使用 w-full + max-w + 100dvh；SessionListPane 82vw/max300；RightDrawer 88vw/max340，未发现固定宽度溢出。

## 3. 轮询/性能与大文件拆分路线图

### 3.1 分阶段实施建议（按投入产出比排序）

| 阶段 | 范围 | 建议工期 | 交付物 | 验收标准 |
|---|---|---|---|---|
| A 安全与状态机 | P1-01 至 P1-04 | 1-2 天 | XFF 可信代理解析 + 三键限流；runner 全链路 CAS；异常安全文案；下载/WS 短期票据 | 新增竞态/限流/脱敏测试；174 项零回归；无新增 >50 行函数 |
| B 可观测与契约 | P2-01、02、03、05、06、07、08、09 | 3-5 天 | URL 安全校验；Gateway 池单 opener + reaper；live-status 批量查询与复合索引；response_model 补齐；docs/02/README 更新；时区枚举；secret 失败可观测；VM 会话 TTL | 冒烟 18 项仍全 PASS；新增 SSRF/池/索引/契约测试；API 破坏性变更需版本化 |
| C 结构化重构 | 大文件拆分、前端拆分、轮询收敛 | 1-2 周 | runner/client/task/bridge/路由按职责拆分；ChatStage/AddAgentModal/FeishuCard/CreateChannelModal 拆子组件；统一 poller | 行为不变；全量测试与 npm build 通过；单文件目标 ≤500 行、函数 ≤50、Vue ≤300 |

> 原则：A 阶段先止血，B 阶段再优化，C 阶段只做结构重构；任何阶段都不同时改表结构、API 契约和 UI 行为。

### 3.2 轮询与性能路线图

| 现状 | 目标 | 阶段 |
|---|---|---|
| LiveProgressBar 2200ms 拉 live-status + 1000ms 本地 tick | WS 推送 agent.run/agent.status/step；轮询降为 30s 兜底；页面隐藏暂停 | C（B 先加索引/批量查询） |
| 每次 live-status 对每个 run 查 Agent 与 steps（N+1） | 一次 join/selectinload + run_id IN 批量 steps；1s 短缓存 | B |
| AgentRun 无 (channel_id,status) 复合索引 | 新增复合索引；迁移前用 EXPLAIN QUERY PLAN 留证 | B |
| CloudLogin 2s/5s、VmScreen 5s 固定轮询 | 事件驱动 + 可见性暂停 + 退避；统一 poller 注册/销毁 | C |
| ws 25s ping、断线重连重发全部订阅 | 仅重发当前频道；清理已删除频道；心跳可配置 | C |
| 全前端约 1364 个硬编码颜色 | design tokens + 主题变量；BaseButton 统一 disabled/loading | C |

### 3.3 大文件拆分方案（仅方案，本轮未拆）

| 当前文件（行数） | 目标拆分 | 说明 |
|---|---|---|
| backend/app/services/muse_direct_runner.py（1103） | prompt_builder.py、queue_worker.py、run_state.py、approval_sync.py、proactive_push.py、attachments.py，保留 runner facade | 先抽无状态纯函数，再抽状态机；每步保持 _finish_success/_fail_run 行为等价 |
| backend/app/services/muse_direct_client.py（931） | gateway_pool.py、protocol.py、vm_files.py、session_probe.py、errors.py，保留 client facade | 池与协议分离；所有公开函数签名不变 |
| backend/app/services/task_service.py（424） | task_lease.py、task_crud.py、task_state.py | 租约 CAS 单独测试 |
| backend/app/services/bridge_service.py（418） | bridge_poll.py、bridge_delivery.py、bridge_output.py | 保持 external poll 一次性语义 |
| backend/app/routes/channels.py（302） | channels.py（CRUD）、channel_runs.py（stop/live/mute）、channel_export.py | 路由前缀与鉴权依赖不变 |
| backend/app/routes/agents.py（294） | agents.py（CRUD）、agent_vm_files.py、agent_persona.py | download_router 独立鉴权保持不变 |
| frontend/src/components/ChatStage.vue（298） | ChatTimeline.vue、ChatComposer.vue、MemberDrawer.vue | 先抽展示组件，再抽状态 |
| frontend/src/components/AddAgentModal.vue（295） | AgentBasicsStep.vue、AgentMuseStep.vue、AgentReviewStep.vue | 步骤校验留在父组件 |
| frontend/src/components/FeishuCard.vue（287） | FeishuCardBlocks.vue、FeishuCardActions.vue | 纯展示拆分，无 API 变化 |
| frontend/src/components/CreateChannelModal.vue（281） | ChannelForm.vue、ChannelMemberPicker.vue | 表单状态上提 |

### 3.4 文档一致性

- docs/02-schema-and-api-contract.md 需补：scheduled_jobs、role_presets、app_settings 三表；/api/scheduled-jobs、/api/role-presets、/api/settings、/v1/models、/v1/chat/completions、live-status、burn-memory、burn-persona、meta-sessions、health-check、export、/api/ws。
- README.md:132 的 external_http 改为实际枚举 external_poll/external_ws；补充 transport 选择表。
- docs/01 与 docs/10 建议在 B 阶段做一次交叉校对；本轮未发现与代码事实冲突的阻断项，但未逐段重写。
- 建议 CI 增加“路由清单 vs docs/02”差异检查，避免再次漂移。

### 3.5 回归与验收策略

- A/B 阶段每项修复先写失败测试：限流轮换 XFF、双进程 queued->running、cancelled 后 _fail_run、异常哨兵不出现在消息/导出、SSRF 私网拒绝、池并发唯一性、live-status 查询次数、stop-generating 契约。
- C 阶段只做结构重构：每拆一个模块跑一次全量 pytest；前端每拆一个组件跑 npm run build；不改变 API 字段与 WS 事件名。
- 性能验收：live-status P95 < 100ms（本地 1000 runs 数据）；空闲页面 5 分钟请求数下降 ≥80%；无重复 run 回复。

## 4. 门禁自检回执

### 4.1 门禁结果

| 门禁项 | 命令/口径 | 结果 | 回执 |
|---|---|---|---|
| 后端全量测试 | cd backend && .venv/Scripts/python.exe -m pytest -q | 174 passed；1 个 Starlette TestClient DeprecationWarning；EXIT 0 | PASS |
| 前端构建 | cd frontend && npm run build | vue-tsc --noEmit && vite build；1653 modules；2.21s；EXIT 0 | PASS |
| Python 函数行数（生产） | AST 扫描 backend/app | 85 文件 / 628 函数 / 0 个 >50 | PASS |
| Python 函数行数（测试） | AST 扫描 backend/tests | 281 函数 / 0 个 >50 | PASS |
| Python 函数行数（脚本） | AST 扫描 backend/scripts | 82 函数 / 0 个 >50 | PASS |
| Vue 行数 | 扫描 frontend/src/**/*.vue | 35 文件 / 0 个 >300；最大 ChatStage.vue 298 | PASS |
| 编译检查 | .venv/Scripts/python.exe -m compileall -q app tests scripts | EXIT 0 | PASS |
| 空白/补丁检查 | git diff --check + 新增 8 个文件尾随空白扫描 | git diff --check EXIT 0；新增文件 0 处尾随空白 | PASS |
| 18 项全链路冒烟 | smoke_full_e2e.py --local --mode sandbox | 18 passed / 0 failed / 0 skipped；29.4s（复核 28.3s）；EXIT 0 | PASS |
| readonly 冒烟 | smoke_full_e2e.py --local --mode readonly | 4 passed / 0 failed / 14 skipped；2.8s；EXIT 0 | PASS |
| 防泄密扫描 | 全工作区 200 个文本文件正则扫描（含新增脚本） | 0 公网 IPv4；0 私钥片段；无真实 Cookie/密码/Webhook；1 处个人邮箱样式测试常量（已脱敏，建议替换） | PASS（附建议） |
| 生产代码改动 | git status / diff | 未修改 backend/app 与 frontend | PASS |

### 4.2 本轮产物

新增文件：

- backend/scripts/smoke_support.py（191 行）
- backend/scripts/smoke_scenarios_a.py（138 行，场景 01-05）
- backend/scripts/smoke_scenarios_b.py（158 行，场景 06-08）
- backend/scripts/smoke_scenarios_c.py（119 行，场景 09-10）
- backend/scripts/smoke_scenarios_d.py（157 行，场景 11-14）
- backend/scripts/smoke_scenarios_e.py（172 行，场景 15-18）
- backend/scripts/smoke_full_e2e.py（174 行，CLI 入口）
- docs/11-deepseek-audit-report.md（本报告）

未修改：backend/app/**、frontend/**、数据库结构、现有 API 契约。任务输入 docs/11-deepseek-smoke-audit-and-design-review.md 保持原样。

### 4.3 红线合规声明

- 每条问题均给出 文件:行号 与复现/命令证据；未使用“可能”“大概”作为唯一依据。
- 报告与脚本未写入真实服务器 IP、密码、Cookie、Webhook URL；XFF 复现使用 TEST-NET 文档地址；个人邮箱仅做“已脱敏”描述。
- 仅新增/修复测试与冒烟脚本；未修生产代码、未拆大文件、未改表结构、未做 API 破坏性调整。
- 所有新增 Python 函数 ≤50 行；脚本单文件均 <300 行；未新增 Vue 文件。
- sandbox 脚本使用临时库并在 finally 清理；readonly 脚本不写业务数据；外部网络全部桩替代。

### 4.4 审计局限与结论

- 局限：未连接 8910 真实服务做在线压测；未做真实浏览器 375px 视觉回归；XSS、SSRF 结论来自源码与本地桩，生产反代配置需另行核对。
- 结论：当前版本可继续使用；建议先执行阶段 A 的 4 个 P1 修复，再进入阶段 B；阶段 C 的结构拆分等总指挥审核后再启动。
- 本轮不自行修改生产代码，等待总指挥审核报告并决定下一阶段范围。
