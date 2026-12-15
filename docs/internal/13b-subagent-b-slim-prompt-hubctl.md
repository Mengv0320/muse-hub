# Subagent B 任务书：极简 1~2 行旁聊触发 + VM 内置 `hubctl.py` + 本机/公网双模缓存

> **独占文件**：
> - 修改：`backend/app/services/muse_direct_runtime/prompting.py`、`backend/app/services/workspace_service.py`
> - 新增：`backend/app/services/hubctl_service.py`、`backend/tests/test_v14_slim_prompt_and_hubctl.py`
> - **禁止修改**：`runs.py`、`main.py`、`db.py`、`security.py`（若需调用 `create_agent_bridge_jwt`，请安全导入；如 Subagent A 尚未写入，可先按约定签名 `create_agent_bridge_jwt(agent.id, agent.token_hash)` 编写并在本任务测试中验证）

---

## 一、彻底瘦身 `prompting.py`（消灭半屏大蓝泡泡与误接旧任务）

1. **核心改动（`synced=True` 路径）**：
   - **禁止再往已同步工作区的直连 Muse 用户消息里塞 `【期间队友新消息】` 多条历史正文或 1600 字 `【频道阶段摘要】`**！
   - 新增辅助函数 `_unread_peer_count(context, agent_id, trigger_id) -> int` 和 `_active_task_count(context) -> int`（基于 `context["tier2"]` 统计 `pending/running/waiting_human` 数量）。
   - **群聊普通消息（`ch_type != "dm"` 且 `task.id is None`）**极简格式：
     ```text
     [#频道名 (ch:{channel_id}) | 你=@{handle}({role}) | 未读:{unread}条 | 活跃任务:{active_tasks}个]
     {sender_label}：{body}
     ```
     - 若 `unread > 0` 或 `active_tasks > 0`，仅在末尾追加 1 行短指引：
       `（按需查上下文：python your_files/.hub/hubctl.py unread {channel_id} 或 tasks {channel_id}）`
     - 若 `unread == 0` 且 `active_tasks == 0`，**不加任何冗余块**，保证简单问候（如“在吗”）只有干净的 2 行！
   - **1v1 私人旁聊（`ch_type == "dm"` 且 `task.id is None`）**：
     - 保持极简：`body`（最多带 1 行 `[1v1私聊 | 你=@{handle}]` 标头，绝不塞历史流水账）。
   - **显式指派任务（`task.id is not None`）**：
     - 清晰标记 `【指派给你的任务 #{task.id}】{task.title}\n要求：{task.instruction}`，与普通聊天彻底隔离。
   - **向后兼容**：
     - 未同步工作区的普通/外部 Agent（`synced=False`）仍保留完整角色与规则兜底；
     - 保留 `__all__` 中已有导出符号，不破坏历史测试导入。
2. **升级 `DEFAULT_TEAM_RULES`**：
   - 新增第 7 条「按需查上下文与自主沉淀记忆」：
     - 需要了解群聊未读、1v1 私聊、任务分工或队友附件时，使用 `python your_files/.hub/hubctl.py <子命令>` 按需查询；
     - 阶段结论拍板、任务分工定版或主人明确偏好时，自主提炼 2~5 行精炼条目追加/去重到 `MEMORY.md`（严禁贴原始流水账、严禁写明文密码/凭据）；
     - 需要调整自身核心职责或行为规则（`SOUL.md` / `AGENTS.md`）时，**不要直接覆写**，调用 `hubctl.py propose-soul` 提交进化提案等主人一键批准。

---

## 二、新建 `backend/app/services/hubctl_service.py`

所有 Python 函数 ≤ 50 行：

1. `is_public_hub_url(url: str | None = None) -> bool`
   - 解析 `url or settings.public_base_url`：若是 `localhost`、`127.0.0.1`、`0.0.0.0`、`::1` 或 RFC1918 私网 IP（`10.*` / `172.16-31.*` / `192.168.*`）返回 `False`，其余 `http(s)` 公网域名/IP 返回 `True`。
2. `render_hubctl_script() -> str`
   - 返回一个纯 Python 3 标准库（零第三方依赖）的 `hubctl.py` 源码字符串，支持：
     - `channels` → `GET /api/agent-bridge/channels`
     - `unread <ch_id>` → `GET /api/agent-bridge/channels/{ch_id}/messages?unread_only=true`
     - `history <ch_id> [--limit N] [--before ID]` → `GET /api/agent-bridge/channels/{ch_id}/messages`
     - `search <ch_id> <keyword>` → `GET /api/agent-bridge/channels/{ch_id}/messages?q=...`
     - `dm [--limit N]` → `GET /api/agent-bridge/dm/messages`
     - `tasks [ch_id]` → `GET /api/agent-bridge/tasks`
     - `task <task_id>` → `GET /api/agent-bridge/tasks/{task_id}`
     - `fetch <file_id> [dest_path]` → `GET /api/agent-bridge/media/{file_id}` 保存到本地
     - `propose-soul --title <t> --reason <r> --content-file <path> [--target SOUL.md]` → `POST /api/agent-bridge/soul-proposals`
   - **透明双模兜底**：读取同目录 `config.json`（`hub_url`、`token`），若 HTTP 请求因连接失败/超时报错（例如 Hub 部署在本机 `127.0.0.1`），对只读查询命令自动读取同目录 `cache/` 下的 `channels.json` / `channel_{id}.json` / `dm.json` / `tasks.json` 并输出一致的 JSON！
3. `install_hubctl_to_vm(agent: Agent) -> dict`
   - 调用 `security.create_agent_bridge_jwt(agent.id, agent.token_hash)` 签发凭证；
   - 通过 `muse_direct_client.upload_workspace_bytes` 将 `hubctl.py` 和 `config.json` 写入 `your_files/.hub`。
4. `sync_local_pull_cache(db: Session, agent: Agent, channel_id: int) -> dict`
   - 查询该 Agent 有权访问的 `channels`、当前频道最近 30 条非 `secret_receipt` 消息、自身 DM 最近 15 条非 `secret_receipt` 消息、本频道活跃任务单，序列化后写入 VM `your_files/.hub/cache/`（每个文件限 64KB，容错不抛出）。
   - 注意：为避免与 Subagent A 强耦合，内部直接查 SQLAlchemy 或复用 `agent_pull_service`（若存在优先复用）。

---

## 三、接入 `backend/app/services/workspace_service.py`

- 在 `burn_persona_files(...)` 成功写完人设文件后，best-effort 调用 `hubctl_service.install_hubctl_to_vm(agent)`（捕获异常记日志但不阻断烧录），并在返回字典中附加 `"hubctl_installed": bool`。

---

## 四、单测 `backend/tests/test_v14_slim_prompt_and_hubctl.py`

至少覆盖：
1. `synced=True` 群聊消息：即便有 6 条未读队友消息（含一条旧 `📋 任务 #4：给我生成个美女视频`），生成的 Prompt **不包含** `【期间队友新消息】` 和旧任务正文，总长度简洁且包含 `未读:6条` 与 `hubctl.py unread` 指引；
2. `synced=True` 群聊无未读且无活跃任务时，生成极简 2 行，不含指引尾巴；
3. `synced=False` 保持完整角色规则兜底；
4. `is_public_hub_url` 正确区分 `http://127.0.0.1:8910`、`http://192.168.1.5:8910`（False）与 `https://hub.example.com`（True）；
5. `render_hubctl_script()` 生成的代码通过 `compile(..., "hubctl.py", "exec")` 语法检查，并在临时目录用 `subprocess` 实测离线读取 `cache/channel_1.json` 输出正确 JSON。
