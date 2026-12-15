# Muse Hub v1.4 主开发计划：Agent 自主 Pull 上下文引擎 + 记忆进化 + 多媒体回传升级

> **背景**：经 Meta Muse 真机旁聊核实，旧版在用户气泡里硬塞 `【期间队友新消息】` 导致上下文膨胀、烧额度，且会把历史旧任务（如 `📋 任务 #4`）误当当前指令重复触发；同时生图/生视频存在文本先到丢附件、文本仅报文件名未挂卡、大视频缺 Range 206 黑屏等问题。
>
> **v1.4 核心范式**：**极简 1~2 行触发（Push） + Agent 自主调 API/MCP/hubctl 按需翻阅（Pull） + 自主沉淀 `MEMORY.md` / 审批进化 `SOUL.md` + 媒体回传 4 项硬修复**。

---

## 一、硬门禁（全仓强制，不可妥协）

1. **不要修改根目录 `VERSION` 文件**。
2. **所有 `.vue` 文件 ≤ 300 行**（新增/修改均须遵守）。
3. **所有 Python 函数（含 `async def`）≤ 50 行**。
4. **安全红线**：
   - Agent 仅可读取自己为成员的频道 + 自己与主人的 1v1 私聊，跨频道/越权下载媒体一律 `403`；
   - 所有 Pull 接口和本地缓存必须严格过滤 `msg_type == "secret_receipt"`；
   - `SOUL.md` / `AGENTS.md` 自动进化必须走审批提案，严禁无审批直接覆盖，批准落盘前必须先备份原文件；
   - `Agent` 表严禁新增明文 `agent_token` 字段——VM 内置 `hubctl` 使用绑定 `token_hash[:16]` 的作用域 JWT（重置 token 即自动吊销）。
5. **交付必跑**：
   - `cd backend && .venv/Scripts/pytest.exe -q`（全部通过，0 failed）
   - `cd frontend && npm run build`（`vue-tsc --noEmit && vite build` 0 error）
   - 全仓 `.vue` ≤ 300 行与 Python 函数 ≤ 50 行扫描均为空列表。

---

## 二、4 个并发 Subagent 文件所有权矩阵（零冲突）

主 Agent 请立即并行派生 **4 个 Subagent（A / B / C / D）**，严格按各自任务书和文件边界开发，**禁止 Subagent 改动共享集成文件**；4 个 Subagent 全部返回后，由主 Agent 统一完成「第三节：共享文件集成」并跑全量验证。

| Subagent | 任务书 | 独占新增/修改文件 |
|---|---|---|
| **Subagent A** | `docs/13a-subagent-a-pull-api-mcp.md` | `backend/app/core/security.py`、`backend/app/routes/deps.py`、`backend/app/services/agent_pull_service.py`（新）、`backend/app/routes/agent_pull.py`（新）、`backend/app/routes/mcp.py`、`backend/tests/test_v14_agent_pull_api.py`（新） |
| **Subagent B** | `docs/13b-subagent-b-slim-prompt-hubctl.md` | `backend/app/services/muse_direct_runtime/prompting.py`、`backend/app/services/hubctl_service.py`（新）、`backend/app/services/workspace_service.py`、`backend/tests/test_v14_slim_prompt_and_hubctl.py`（新） |
| **Subagent C** | `docs/13c-subagent-c-soul-proposals.md` | `backend/app/schemas/soul_proposal.py`（新）、`backend/app/services/soul_proposal_service.py`（新）、`backend/app/routes/soul_proposals.py`（新）、`frontend/src/api/soulProposals.ts`（新）、`frontend/src/components/tasks/SoulProposalList.vue`（新）、`backend/tests/test_v14_soul_proposals.py`（新） |
| **Subagent D** | `docs/13d-subagent-d-media-video-upgrade.md` | `backend/app/services/muse_direct/chat.py`、`backend/app/services/muse_direct_runtime/attachments.py`、`backend/app/services/media_service.py`、`backend/app/routes/agents.py`、`frontend/src/components/chat/MessageAttachmentGrid.vue`、`frontend/src/components/chat/MediaLightboxModal.vue`（新）、`backend/tests/test_v14_media_and_video.py`（新） |

---

## 三、主 Agent 最终集成清单（等 A/B/C/D 完成后统一执行）

1. **`backend/app/core/db.py`**：在 `_create_v11_tables` 中幂等建表 `soul_proposals`（见 `13c` SQL 定义）。
2. **`backend/app/main.py`**：挂载 `agent_pull.router` 与 `soul_proposals.router`。
3. **`backend/app/services/muse_direct_runtime/runs.py`**：
   - 执行直连对话前，若 `!hubctl_service.is_public_hub_url()`，静默调用 `hubctl_service.sync_local_pull_cache(db, agent, run.channel_id)`（包在 `try/except` 中，绝不阻塞主流程）；
   - `_rich_reply_meta(agent, rich)` 将 `rich.get("text")` 传入附件嗅探辅助，合并 `_sniff_reply_vm_files` 捕获到的漏挂媒体文件。
4. **`frontend/src/components/chat/MessageBubble.vue`**：转发 `MessageAttachmentGrid` 的 `preview-video` 事件。
5. **`frontend/src/components/chat/ChatStage.vue`**：用 `MediaLightboxModal` 替换底部内联图片灯箱，同时支持图片高清预览与视频大屏弹窗播放（保持 ≤ 300 行）。
6. **`frontend/src/components/tasks/ApprovalCenterView.vue`**：在审批中心新增「人设进化提案」区块/标签页，挂载 `SoulProposalList.vue`（保持 ≤ 300 行）。
7. **全量回归与交付报告**：
   - 运行 `pytest -q`、`npm run build`、Vue/Python 行数门禁；
   - 输出简洁交付报告（列出改动文件、单测总数、构建结果、最大文件/函数行数），等待审阅验收。
