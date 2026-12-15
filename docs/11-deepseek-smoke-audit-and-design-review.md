# Muse Hub 全链路冒烟测试、深度安全审计与设计规范体检任务书（派发给 DeepSeek）

> **任务背景**：Muse Hub 已迭代至 `v1.1.6`（涵盖 Meta Muse 直连群聊、单行实时进度条、VM 屏幕多窗接管、原生灵魂/全军团档案/记忆烧录与自动备份、旁聊会话隔离、定时任务与 OpenAI `/v1` 兼容网关）。在进入下一阶段大版本与开源发布前，需要你以**独立 QA + 安全审计员 + 架构师**视角，完成一次全链路冒烟测试、深度隐患审计与设计不规范专项体检。
>
> **硬性执行红线**：
> 1. **实锤优先，零臆测**：每条问题必须给出精确 `文件路径:行号`、复现步骤或命令输出证据，禁止泛泛而谈。
> 2. **安全脱敏**：严禁在任何脚本、测试、报告或日志中写入真实服务器 IP、真实密码、Cookie、Webhook URL 或个人隐私信息；线上参数一律通过环境变量或 CLI 交互输入。
> 3. **先审后改，边界清晰**：本次允许你**直接补齐冒烟/回归测试**并修复**明确无争议的 P0 Bug**；但涉及**大文件拆分、数据库表结构变更、API 破坏性调整**，一律只写重构方案到报告，等待总指挥拍板后再实施。
> 4. **代码门禁**：如有代码修改，必须保证 Python 单函数 **≤ 50 行**（AST 0 超标）、Vue 单文件 **≤ 300 行**、`pytest -q` **0 失败**、`npm run build` **0 报错**。

---

## 一、全链路冒烟测试与 E2E 验收（Smoke & E2E）

### 1.1 本地基线与静态门禁验收
在项目根目录依次执行并如实记录结果（禁止跳过）：
1. 后端全量测试：`cd backend && .venv/Scripts/pytest.exe -q`（当前基线 ≥ 174 项，必须 100% PASS）。
2. 前端类型与构建：`cd frontend && npm run build`（`vue-tsc --noEmit && vite build` 必须 0 Error）。
3. 工程行数门禁：扫描 `backend/app/**/*.py` 单函数行数（> 50 标红）与 `frontend/src/**/*.vue` 文件行数（> 300 标红）。
4. 开源防泄密扫描：正则扫描 `git ls-files` 中是否残留真实公网 IP、明文 `hatch_sess=`、真实密码、私钥片段或个人真实姓名/邮箱。

### 1.2 升级并执行全场景冒烟脚本
现有 [smoke_live_e2e.py](file:///c:/Users/admin/Desktop/muse/backend/scripts/smoke_live_e2e.py) 仅覆盖 11 项只读探测。请在其基础上扩展（或新增 `backend/scripts/smoke_full_e2e.py`），支持两种运行模式：
- `--mode readonly`：对线上环境零写入的只读全量探测；
- `--mode sandbox`：自动创建临时沙盒群聊/测试数据并在结束时 `finally` 彻底清理，覆盖全部写链路（默认针对本地 `TestClient` 或本地启动服务跑通，也可指定 `--base-url` 跑远程）。

必须逐项覆盖以下 **18 个核心场景** 并输出 `PASS / FAIL / SKIP` 耗时表：

| # | 场景模块 | 核心验证点（必须校验响应结构与副作用） |
|---|---|---|
| 1 | 鉴权与限流 | 正确登录拿 JWT、错误密码返回 401、连续失败触发限流、未带 Token 访问 `/api/agents` 返回 401 |
| 2 | WebSocket 实时通道 | 携 Token 建连 `/api/ws`，发消息/改状态能实时收到 `message.created` / `agent.status` / `agent.run` |
| 3 | 频道与接力上限 | 建群、改名/改 `max_hops`、加人/切 `auto_reply`、静音取消排队、删群清理 |
| 4 | 并发运行与关单顺序 | 同一 Agent 存在 `running` + 新 `queued` 时，旧 run 发回复必须关闭旧 run（防再卡「正在发布回复」） |
| 5 | 单人/全部停止生成 | `POST /api/channels/{id}/stop-generating`（带 `agent_id` 与不带）正确取消 run 并置 `idle` |
| 6 | 实时进度条接口 | `GET /api/channels/{id}/live-status` 正确返回 `queue_position`、`elapsed_seconds`、`stalled` 与 `recent_steps` |
| 7 | 敏感凭证卡片 | `POST /api/channels/{id}/secret-dispatch`：库中消息、上下文、导出 Markdown 与日志均**零明文** |
| 8 | 选择卡与审批卡 | `POST /api/messages/{id}/choose` 提交选项；审批卡 `approve/reject`（含配置 PIN 时错码拦截） |
| 9 | 媒体附件闭环 | `POST /api/media/upload` 上传 PNG/文件并附带发消息；`GET /api/media/{name}?token=...` 正常鉴权返回 |
| 10 | 频道三层记忆与烧录 | 钉选/编辑/删除 Tier 1、手动触发压缩摘要、查看历史、`burn-memory`（含 `backup_before_burn` 与标记块幂等合并） |
| 11 | 原生人格与全军团烧录 | `burn-persona` 写三件套后 `prompt-preview` 瘦身生效；`sync-user-profile` 支持 `USER.md` & `AGENTS.md` + 备份 + 成员过滤 |
| 12 | 旁聊会话隔离 | `session_mode`（`side_chat` / `main` / `custom`）与 `proactive_target`（`dm` / `general` / `off`）保存与回读；`/meta-sessions` 探测 |
| 13 | 官方 App 防串频 | 验证非本 Hub `device_id` 发起的官方私聊事件不会误投递进 `#general` |
| 14 | 定时任务与立即执行 | 建/改/启停/删 `scheduled-jobs`、`run-now` 立即触发并产生 WS 广播与状态更新；`muse-native` 列表 |
| 15 | VM 文件与防穿越 | 列目录、上传、下载（含 `?token=`）、删除；`../` 与修改灵魂受保护文件被 400/403 拦截 |
| 16 | 网络检测与热代理 | `PUT /api/settings` 更新 `default_proxy` 后，`check-network` 与直连客户端实时读取热配置 |
| 17 | OpenAI `/v1` 网关 | `GET /v1/models`、`POST /v1/chat/completions`（含非流式/流式）及 Key 轮换后旧 Key 立即失效 |
| 18 | 聊天记录导出 | `GET /api/channels/{id}/export?format=markdown` 返回正确 `Content-Disposition` 与完整脱敏 Markdown |

---

## 二、深度安全与可靠性代码审计（Security & Reliability）

请重点精读核心代码并针对以下 6 类高危维度逐项排查，标明「通过 / 发现缺陷（含行号）」：

1. **并发、竞态与数据库事务**：
   - 审查 [muse_direct_runner.py](file:///c:/Users/admin/Desktop/muse/backend/app/services/muse_direct_runner.py)、[bridge_service.py](file:///c:/Users/admin/Desktop/muse/backend/app/services/bridge_service.py)、[live_status_service.py](file:///c:/Users/admin/Desktop/muse/backend/app/services/live_status_service.py)：是否存在跨线程共享 SQLAlchemy ORM 实例、SQLite `database is locked` 风险、后台 `asyncio.Task` 异常静默丢失、或状态机终态回退问题。
   - 审查 [LiveProgressBar.vue](file:///c:/Users/admin/Desktop/muse/frontend/src/components/LiveProgressBar.vue) 与 `workspace.ts` Store：是否存在多组件重复轮询、切频道后旧请求串台、定时器未清理或 WS 断线重连后状态失步。
2. **认证、权限与凭据防泄露**：
   - 排查全部路由（`backend/app/routes/*.py`）是否遗漏 `require_admin` 或 Agent Token 鉴权；检查 `?token=` Query 传参接口（媒体/下载/导出/WS）是否存在越权或日志泄露风险。
   - 核查登录限流（是否信任可伪造的 `X-Forwarded-For`）、密码哈希、Fernet 密钥派生与 `secret_service.py` 阅后即焚全路径。
3. **注入、SSRF 与路径穿越**：
   - 核查 `webhook_url` / `default_proxy` / `muse_proxy_url` 是否缺少协议或内网地址校验（SSRF 风险）。
   - 核查 VM 文件路径规范化（`_normalize_vm_path` / `_normalize_vm_subdir`）、媒体上传文件名清洗与扩展名/MIME 限制。
   - 核查前端所有 `v-html` / Markdown 渲染（如 `MessageBubble.vue`、`FeishuCard.vue`）是否存在 XSS 注入面。
4. **外部资源与进程泄漏**：
   - 核查 [muse_direct_client.py](file:///c:/Users/admin/Desktop/muse/backend/app/services/muse_direct_client.py) 的 Gateway 连接池锁定与清理、`cloud_login_cdp.py` / `vm_screen_service.py` 的无头浏览器/noVNC 超时回收与并发上限。
5. **异常吞没与错误透传**：
   - 统计全仓库裸 `except Exception`（尤其带 `pass` 或静默吞错的），区分合理的 best-effort 与会掩盖线上故障的隐患点；检查是否向前端直接暴露原始 Python 堆栈或敏感 URL。
6. **时间与时区一致性**：
   - 排查 SQLite naive UTC `datetime` 与 aware `timezone.utc` 混用引发的 `TypeError` 风险（重点检查 `task_service.py`、`scheduler_service.py`、`live_status_service.py`、`muse_direct_runner.py`）。

---

## 三、架构与设计不规范专项体检（Design & Norm Audit）

请跳出单个 Bug，从「长期可维护性与开源代码质量」角度，系统审计以下 6 个维度的设计不规范点，并给出可落地的整改建议：

1. **超大文件与职责混杂（当前实测热点）**：
   - 后端：`muse_direct_runner.py`（1103 行，混杂了提示词拼装、队列调度、审批轮询、主动推送同步、附件转存）、`muse_direct_client.py`（931 行，混杂了连接池、协议解析、VM 文件操作、浏览器上下文探测）、`task_service.py`（424 行）、`bridge_service.py`（418 行）。
   - 前端：`ChatStage.vue`（298 行）、`AddAgentModal.vue`（295 行）、`FeishuCard.vue`（287 行）、`CreateChannelModal.vue`（281 行）均已贴近 300 行红线。
   - **要求**：给出高内聚、低耦合的模块拆分方案（具体到新文件名与函数归属），不要盲目先拆。
2. **API 契约与前后端类型对齐**：
   - 逐一比对 `backend/app/routes/*.py`、`backend/app/schemas/*.py` 与 [endpoints.ts](file:///c:/Users/admin/Desktop/muse/frontend/src/api/endpoints.ts)、[muse.ts](file:///c:/Users/admin/Desktop/muse/frontend/src/types/muse.ts)：
     - 找出返回结构不统一（有的包 `Data[T]`、有的裸 `dict`、有的字段命名蛇形/字段缺失）、HTTP 状态码不规范（400 vs 409 vs 422 混用）、以及未定义严格 Pydantic Response Schema 的接口。
3. **数据模型与迁移规范**：
   - 审查 `backend/app/models/*.py` 与 `backend/app/core/db.py`：检查高频查询列是否缺失索引、删除频道/Agent 时是否会留下孤儿 `AgentRun` / `ContextItem` / `InteractionRequest` / `ScheduledJob`、表结构迁移脚本是否幂等且易维护。
4. **前端架构、交互与响应式规范**：
   - 排查硬编码颜色/间距/文案、重复弹窗骨架、按钮缺少 `:disabled` 防连点、窄屏（375px）溢出或点击热区过小、以及轮询接口（如 `muse-native`、`live-status`、`scheduled-jobs`）在空闲态是否仍产生多余请求（参考线上日志短时间内多次请求同一接口的现象）。
5. **配置与魔数收敛**：
   - 排查分散在业务代码中的硬编码超时、重试次数、条数上限、正则阈值等，列出应收敛至 `app/core/config.py` 或常量模块的配置项。
6. **文档与实现一致性**：
   - 核对 `README.md`、[01-architecture-and-protocol.md](file:///c:/Users/admin/Desktop/muse/docs/01-architecture-and-protocol.md)、[02-schema-and-api-contract.md](file:///c:/Users/admin/Desktop/muse/docs/02-schema-and-api-contract.md) 与 [10-deepseek-v1.2-persona-security-audit-tasks.md](file:///c:/Users/admin/Desktop/muse/docs/10-deepseek-v1.2-persona-security-audit-tasks.md)（注意其中任务卡 #15 已在 `v1.1.3` 提前落地），列出所有过时或缺失的文档项。

---

## 四、交付物与输出格式要求

完成后请交付以下产物，并按清单逐项汇报：

1. **审计与冒烟总报告**：写入 `docs/11-deepseek-audit-report.md`，必须包含：
   - **第 1 节：冒烟测试执行总表**（基线 `pytest` + 前端 `build` + 18 项场景实测结果与耗时）；
   - **第 2 节：分级缺陷与设计不规范清单**（严格分为 `P0 阻断安全/数据缺陷`、`P1 高危稳定性/并发隐患`、`P2 设计不规范与契约漂移`、`P3 体验与开源打磨建议`；每条必须含 `编号 | 位置(文件:行号) | 问题描述与证据 | 影响面 | 建议修复方案`）；
   - **第 3 节：重点轮询/性能与大文件拆分路线图**（按投入产出比排序，标明推荐的下一阶段任务卡顺序）。
2. **升级后的冒烟测试脚本**：`backend/scripts/smoke_live_e2e.py`（或新增 `backend/scripts/smoke_full_e2e.py`）+ 对应补充的自动化回归测试（如有修复 P0 Bug 必须附带单测）。
3. **最终门禁自检回执**：
   - [ ] `pytest -q` 全量 0 失败（附上总用例数）
   - [ ] `npm run build` 0 报错（如改了前端）
   - [ ] AST 扫描 0 函数 > 50 行，Vue 0 文件 > 300 行
   - [ ] 敏感信息扫描 0 泄露
   - [ ] `docs/11-deepseek-audit-report.md` 已落盘且无空洞表述
