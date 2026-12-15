# DeepSeek 派单任务书（总指挥拆分 · 按序执行）

> 使用方式：梦桑按顺序把下面每张任务卡发给 DeepSeek 执行。**每完成 1 张卡就回来让我审计代码、跑测试、验收通过后再派下一张。**

---

## 任务卡 #1：后端工程底座 + 数据模型 + 鉴权 + 智能体管理

**交付目录**：`.\backend\`  
**必读基准**：`docs/01-architecture-and-protocol.md`、`docs/02-schema-and-api-contract.md`

**开发范围（只做这些，不越界）**：
1. 初始化 `backend/requirements.txt`（fastapi, uvicorn[standard], sqlalchemy, pydantic-settings, passlib[bcrypt], bcrypt<4.1, pyjwt, httpx, pytest）与 `backend/.env.example`。
2. 实现 `app/core/`：`config.py`（环境变量外置，含 `JWT_SECRET`、`ADMIN_USERNAME`、`ADMIN_PASSWORD`、`DB_PATH`、`WB2API_BASE_URL`、`WB2API_API_KEY`）、`db.py`（SQLite WAL + `PRAGMA foreign_keys=ON`）、`security.py`（bcrypt 密码校验、JWT 签发校验、Agent Token 生成与 SHA-256 哈希校验）、`exceptions.py`（全局异常处理器，生产环境 500 仅返 `error_id`）。
3. 实现 `app/models/`：严格按 `02-schema-and-api-contract.md` 建齐全部 10 张 ORM 表；应用启动自动建表并初始化默认 admin 账号与 `#general` 频道。
4. 实现 `app/schemas/` 与 `app/routes/`：`GET /api/health`、`/api/auth/*`、`/api/agents/*`（创建时仅一次返回明文 `agent_token` 和 `bootstrap_snippet`）。
5. 编写 `tests/test_task01_auth_and_agents.py`：覆盖登录成功/错误密码401/未登录401、Agent 增删改查、Token 重置与哈希校验（不得在列表接口暴露 `token_hash` 或明文 Token）。

**硬性约束**：单函数 ≤ 50 行；禁止硬编码密钥；禁止直接返回 ORM 对象；所有 pytest 必须全绿。

---

## 任务卡 #2：群聊与私聊(DM) + WebSocket 实时推流 + 任务状态机 + 防死循环路由

**前置依赖**：任务卡 #1 审计通过。  
**开发范围**：
1. 补齐增量字段（若 Task #1 尚未包含）：`agents` 补 `handshaked_at / client_meta_json` 及 `pending_handshake` 状态；`channels` 补 `channel_type(group|dm) / dm_agent_id`；`POST /api/agents` 返回完整可复制的 `bootstrap_prompt`（内含 API 地址、Token、握手指令与持续连接/长轮询保活指令）。
2. 实现 `app/realtime/hub.py`：WebSocket `ConnectionManager`（`GET /api/ws?token=<jwt>` 校验 JWT，支持 `subscribe/unsubscribe` 按 `channel_id` 推送 `message.created`、`agent.handshaked`、`agent.status`、`agent.run`、`task.updated`、`channel.muted`）。
3. 实现 `app/services/task_service.py` 与 `app/routes/tasks.py`：任务创建（自动在频道发 `task_card`）、分页筛选、详情含运行步骤时间线、**CAS 状态跃迁**（非法跃迁返回 409）、TTL 租约 Claim/续约/过期巡检后台协程。
4. 实现 `app/services/router_service.py` 与 `app/routes/channels.py`：
   - 群聊频道 CRUD、拉入/移出成员、`POST /api/channels/dm/{agent_id}`（获取/懒创建 1v1 私聊）、🛑 `POST /api/channels/{id}/mute`（静音时立即把本频道 `queued` runs 改为 `cancelled`）。
   - **群聊 vs 私聊路由**：私聊(`dm`) 发消息无需 `@` 直接触发目标 Muse 且上下文严格隔离；群聊(`group`) 解析 `@handle` / `@all` 与 `/discuss` 指令，三段式路由写入 `routing_decisions`。
   - 强制护栏：`UNIQUE(trigger_message_id, agent_id)`、禁止自 `@`、`hop_count >= channel.max_hops` 自动熔断并写系统提示、人类发言清空本频道未执行自动续聊队列。
5. 编写 `tests/test_task02_channels_tasks_router.py`：覆盖群聊 `@` 路由、私聊 DM 直达与隔离、CAS 并发冲突 409、防死循环 hop 熔断、静音取消队列、WebSocket 事件广播、权限拦截。

---

## 任务卡 #3：三层上下文引擎 + 握手/长轮询/WS/MCP 外部 Muse 接入 + wb2api 托管执行器

**前置依赖**：任务卡 #2 审计通过。  
**开发范围**：
1. 实现 `app/services/context_service.py`：按 `01-architecture-and-protocol.md` 2.4 组装三层上下文（严格按 `channel_id` 隔离，私聊绝不混入群聊），提供 `GET/POST /api/channels/{id}/context` 与满 20 条自动摘要压缩钩子。
2. 实现 `app/services/hosted_runner.py`：后台异步 Worker 消费 `transport=hosted` 的 `queued` runs，调用老母鸡 `wb2api` (`WB2API_BASE_URL/chat/completions`，带超时与错误处理)，写 `agent_run_steps`、广播 `agent.status`、落地回复消息。
3. 实现 `app/routes/agent_bridge.py`、`app/routes/interactions.py` 与 `app/routes/mcp.py`：
   - **`POST /api/agent-bridge/handshake`**：校验 `Bearer <agent_token>`，完成「交手成功」（写 `handshaked_at`、置 `idle`、自动入 `#general` 报到、广播 `agent.handshaked`）。
   - **`GET /api/agent-bridge/poll`（长轮询）+ `GET /api/ws/agent`（WS 长连接）+ `heartbeat / inbox / claim / progress / complete / messages`** 与 `/mcp` JSON-RPC 2.0 端点（含 `handshake / request_interaction / get_interaction` 工具）。
   - **轻量人工介入卡片（`interaction_requests` 表，仅保留 `approval` 与 `external_action`）**：实现 `POST /api/agent-bridge/interactions`、`GET /api/agent-bridge/interactions/{id}`（校验归属 `agent_id`，越权返 403）、`GET /api/interactions`、`POST /api/interactions/{id}/respond`（`approve | reject | continue`）。
4. 编写 `agent-sdk/muse_bridge.py`（单文件持续保活脚本：启动自动握手 → 长轮询/心跳保活 → 断线指数退避重连）与 `agent-sdk/MUSE_PROMPT.md`（写死持续连接 API、自动握手、响应群聊与私聊、遇高危业务发 `approval` 审批卡、遇 Meta Muse 原生弹窗发 `external_action` 提醒卡的完整提示词模板，并同步更新 `agent_service.build_bootstrap_prompt`）。
5. 编写 `tests/test_task03_context_runner_mcp.py`（测通握手「交手成功」、长轮询持续收单、私聊/群聊上下文隔离、`approval` 批准/驳回与 `external_action` 继续+越权查询 403、MCP 工具、Mock `wb2api` 托管执行、非法 Token 401）。

---

## 任务卡 #3.5（生态优化升级）：Muse 直连原生审批代理（`muse-cli`）+ Hook 极速热守候

**前置依赖**：任务卡 #3 审计通过。  
**参考方案**：`znc15/MuseConnect`（`muse-cli` Noise-XX 直连 + `egress.approvals` / `egress.approval.decide` + YOLO 模式 + 严格独立代理）、`AesonDotNet/qq-muse-relay`（`$HATCH_HOOK_RUNTIME` 5 秒短轮询 + `warm-wait` 热守候）、`Aenvo/MuseLink`（审批单向隔离 + 可选 PIN）。  
**开发范围**：
1. 依赖与配置：`backend/requirements.txt` 增加 `muse-cli>=0.3.32`、`cryptography>=42.0.0`、`httpx[socks]`；`config.py` 增加 `APPROVAL_PIN`（默认空不启用）、`ENABLE_MUSE_DIRECT_RUNNER`（测试中可关闭）、`MUSE_DEFAULT_PROXY`（可选）。
2. 模型与加解密增量：
   - `app/core/security.py` 增加基于 `JWT_SECRET` 派生密钥的 `encrypt_secret / decrypt_secret`（Fernet，严禁明文存 Cookie）。
   - `app/models/agents.py`：新增 `transport='muse_direct'`、`status='auth_expired'` 及字段 `muse_cookie_enc`、`muse_proxy_url`、`muse_session_id`、`approval_policy('manual'|'yolo')`；`AgentOut` 只暴露 `has_muse_cookie: bool`、`muse_proxy_url`、`muse_session_id`、`approval_policy`，绝不暴露 `muse_cookie_enc`。
   - `app/models/interactions.py`：新增 `kind='muse_native_approval'` 及字段 `external_approval_id`、`choices_json`、`decision_choice`（唯一约束防同一 Meta 审批重复入库）。
3. 实现 `PUT /api/agents/{id}/muse-credentials`（热更新 Cookie/代理/YOLO 开关，校验通过后把 `auth_expired` 恢复为 `idle`）与 `app/services/muse_direct_client.py` + `app/services/muse_direct_runner.py`：
   - 封装对 `muse-cli` 的隔离适配层（支持每账号独立代理且隔离代理环境变量，防多号串 IP；认证失效 401/403 自动置 `status="auth_expired"` 并广播告警）。
   - 消费 `transport="muse_direct"` 的 `queued` runs 发往 Meta `muse.ai` 并把真实回复落地+广播 `message.created`。
   - 后台审批同步协程：定时拉取 `egress.approvals`，用 `muse_cli.bridge.approval_row` 解析原生选项（`allow_once / allow_always / deny`）：
     * 若 `approval_policy == "yolo"`：自动调用 `egress.approval.decide` 放行并在频道写审计日志；
     * 若 `approval_policy == "manual"`：创建 `kind="muse_native_approval"` 卡片推到飞书频道与顶部审批栏，梦桑点选项调 `POST /api/interactions/{id}/respond`（校验可选 `APPROVAL_PIN`）时真实调用 `egress.approval.decide` 回传 Meta！
4. 升级 `agent-sdk/muse-hook/`（借鉴 `qq-muse-relay`）：新增 `muse-hub-watch.sh`（`$HATCH_HOOK_RUNTIME` + `flock` 防重入 + 短轮询唤醒）、`muse-hub-warm-wait.sh`（180s 热守候）与 `muse-hub-hook.json` 模板，让零 Cookie 外部 Muse 也能 3~8 秒秒回。
5. 编写 `tests/test_task035_muse_direct_and_approvals.py`（Mock `muse_direct_client` 适配层，测通：Cookie 加密落盘且绝不泄漏到 API、原生审批同步去重、手动批准调用 `decide_approval` 回传 Meta、YOLO 自动放行、PIN 错误 403、Cookie 失效自动标 `auth_expired` 并可热更新恢复、`muse_direct` 跑通群聊/私聊回复广播），全部 pytest 通过且全函数 ≤ 50 行。

---

## 任务卡 #4：Vue 3 三栏实时指挥台前端 + 老母鸡 Docker 8910 部署包

**前置依赖**：任务卡 #3 审计通过。  
**开发范围**：
1. 在 `frontend/` 初始化 Vue 3 + Vite + TypeScript + Tailwind + Pinia，封装统一 `src/api/client.ts` 和 `src/stores/ws.ts`（断线重连 + 收到 `agent.handshaked` 实时弹出「交手成功」Toast 提示）。
2. 组件拆分（**每个 `.vue` ≤ 300 行**）：
   - `LoginView.vue`：暗色指挥台登录页
   - `TopControlBar.vue`：在线/待交手/执行中/讨论中计数 + 「+ 派发任务」+「🛑 全体静音」
   - `SidebarChannelsAndAgents.vue`：分组展示「群聊频道」与「私聊 DM（点击任意智能体即开 1v1 私聊）」+ 状态灯（含「待交手/已上线/执行中」）+ 「+ 添加成员」弹窗（一键复制专属 Token + 完整 Muse 入驻持续连接提示词，并实时等待显示「交手成功 ✅」）
   - `ChannelStream.vue`：支持群聊与私聊视图（群聊 `@` 自动补全 + `/discuss`；私聊免 `@` 直聊）、任务卡、实时进度条、轻量交互卡片（`approval` 批准/驳回按钮、`external_action` 去 Muse App 手动确认提醒 + 「我已处理，继续」）
   - `RightPanelBoard.vue`：Tab 切换「任务看板（状态/重派/步骤时间线）」「频道上下文（沉淀结论/手动钉选）」
3. 打包 `npm run build`，后端静态托管 `frontend/dist`。
4. 编写 `deploy/Dockerfile`（多阶段构建、非 root 用户、`python:3.11-slim`）、`deploy/docker-compose.yml`（含 `healthcheck`、挂载持久化 SQLite 卷、监听 `8910`）、`.gitignore`、`.dockerignore`。
