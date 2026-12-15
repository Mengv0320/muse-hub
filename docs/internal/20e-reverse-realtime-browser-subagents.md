# 20e（P1 · 逆向拓展 R1）：子代理实时态、远程浏览器接管、Noise 长流推送与能力探测矩阵

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 协议底稿：`docs/16-muse-api-reverse.md`、`docs/18-muse-capability-map.md`
> 可与 `20f` 并行开发；先完成「阶段 1 真机只读探测与文档归档」，再做「阶段 2 后端封装 + 前端克制集成」。

---

## 一、逆向基线与待攻克目标

依据 `docs/18-muse-capability-map.md`（91 域 / 457 路由）与当前 `backend/app/services/muse_direct/` 已接入清单，以下四块属于**高价值、已有部分真机证据但尚未产品化落地**的协议拓展：

| 模块 | 涉及 Muse 路由 | 当前状态 | 本单目标 |
|---|---|---|---|
| **1. 子代理实时运行态** | `subagents.list`、`subagents.status` | `list` 已证实 `ok`，返回 `{active, active_count, limit, recent, recent_count, scope}`；产品未接入 | 完整封装后端查询 + 在总控与聊天进度条展示子代理实时并发/状态 |
| **2. 远程浏览器接管** | `browser_task.*`（14 条）、`browser_activity`、`browser_stream`、`browser.debug_access.get` | `debug_access.get` 已 `ok`；`browser_task.*` 需 `task_id` | 逆向 `task_id` 发现链路、租约/接管/剪贴板与 `websockify` 流协议，提供只读快照与可控接管 |
| **3. Noise 长流订阅** | `activity.subscribe`、`tasks.subscribe`、`artifacts.subscribe`、`spaces.subscribe`、`computer.subscribe`、`identity.subscribe` | 仅接入 `chat.subscribe`；其余仍靠轮询 | 逆向各域长流帧格式、心跳与断线重连，封装统一轻量订阅器替代高频轮询 |
| **4. 全账号能力探测矩阵** | 全量只读 GET/只读 POST（`docs/18 §5.4`） | 仅手工测过 agent 3 | 产出可复用只读探测脚本 `tools/muse_capability_probe.py`，按账号输出真实门控矩阵 |

---

## 二、独占新增文件边界（避免冲突）

### 后端新增（严禁大改既有 `chat.py` / `fleet_control.py` 主干）
- `backend/app/services/muse_direct/subagents_browser.py`（子代理 + 远程浏览器直连封装）
- `backend/app/services/muse_direct/noise_streams.py`（多域 Noise 长流订阅解析器与退避重连）
- `backend/app/services/subagents_browser_service.py`（业务封装 + 403/404 门控降级）
- `backend/app/routes/subagents_browser.py`（新增 REST/SSE 路由，交付时列出 `main.py` 挂载一行 diff）
- `backend/tests/test_v20_subagents_browser.py`（后端单测）

### 前端新增与极简接入
- `frontend/src/api/subagentsBrowser.ts`
- `frontend/src/components/agents/SubagentsStatusPane.vue`（极简灰白卡片，展示活跃/最近子代理、限额与状态）
- `frontend/src/components/vm/BrowserTaskPane.vue`（展示当前远程浏览器任务、动作快照与接管/释放入口）
- `frontend/src/components/agents/__tests__/SubagentsStatusPane.spec.ts`

### 逆向脚本与文档沉淀
- `tools/muse_capability_probe.py`（纯只读能力探测 CLI，禁止任何写操作，输出脱敏 Markdown/JSON 矩阵）
- 补充实测结果到 `docs/18-muse-capability-map.md` 末尾新增 `## 附录 B：Phase 20 实测补录`

---

## 三、分步逆向与实现规格

### 阶段 1：只读探测与契约确认（必做，禁止猜字段）
1. **能力探测工具**：编写 `tools/muse_capability_probe.py`，支持 `--agent-id` 或 `--all`，仅调用 `docs/18 §5.4` 只读安全列表（含 `subagents.list`、`browser.debug_access.get`、`computer.context`、`voice.active_voice`、`email.mailbox.get`、`peers.status`、`whatsapp_companion.status`、`feed.list`、`podcasts.*`），自动归类 `ok / forbidden(403) / unsupported(404) / needs_params(400) / timeout`。
2. **`subagents` 实测**：核验 `subagents.list` 与 `subagents.status` 入参/返回结构（每个子代理的 id、标题/意图、状态、耗时、父会话关联），记录脱敏示例。
3. **`browser_task` & `browser_stream` 逆向**：
   - 从 `muse_cli` 本地包 `routes.json` 读取全部 14 条 `browser_task.*` + `browser_activity` + `browser_stream` 的精确 HTTP 方法、路径占位符、service ID 和超时配置；
   - 查清运行中浏览器任务的 `task_id` 从何处获取（`computer.context` / `activity.list` / `chat.subscribe` 事件体）；
   - 只读测试 `browser.debug_access.get` 与 `browser_activity`，梳理 `browser_task.lease` / `heartbeat` / `takeover` / `clipboard` / `close` 契约，标清哪些已真机证实、哪些因当前无活跃浏览器任务仅静态确认。
4. **`*.subscribe` 长流帧逆向**：实测 `activity.subscribe`、`tasks.subscribe`、`computer.subscribe` 首包与增量帧结构（使用短时 `max_records=3` + 10s 超时避免挂死），确认心跳与关闭码语义。

### 阶段 2：后端与前端克制落地
1. **后端接口规范**：
   - `GET /api/agents/{id}/subagents` → 返回 `{active, active_count, limit, recent, recent_count, unsupported}`；
   - `GET /api/agents/{id}/browser-tasks/context` → 汇总调试准入状态、活跃浏览器任务与动作快照；
   - `POST /api/agents/{id}/browser-tasks/{task_id}/lease|takeover|release|clipboard` → 明确参数校验、超时控制与 `403/404` 清晰中文提示（不伪装为代理故障）；
   - `GET /api/agents/{id}/stream/{domain}`（`activity|tasks|computer`）→ SSE 桥接 Noise 长流，支持客户端断开立即释放底层 Noise stream，防止连接泄漏。
2. **前端极简组件**：
   - 严格使用「极简高级灰白」令牌，`.vue ≤ 300` 行；
   - 无活跃子代理或无远程浏览器任务时展示极简低噪单行空态，不占大片版面；
   - 在交付说明中给出接入 `FleetControlDrawer` / `VmScreenModal` 的最小挂载点说明，由集成人统一接线。

---

## 四、验收标准

1. `backend/app/services/muse_direct/subagents_browser.py` 与 `noise_streams.py` 所有 Python 函数含 `async def ≤ 50` 行。
2. 单测覆盖：子代理正常/空列表/404 降级；浏览器任务参数校验/403 门控/租约释放；Noise 长流断连清理与防泄漏。
3. 交付报告必须**明确区分**：哪些路由经过真机实测并附上脱敏 schema，哪些路由仅静态确认（标注 `[未真机验证]`），绝不拿 mock 冒充真机结果。
4. 全量 `pytest`、`npx vitest run`、`npm run build` 全部通过。
