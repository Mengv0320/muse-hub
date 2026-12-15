# Muse Hub v1.2 后端任务卡：原生人格烧录瘦身 + 限时安全熔断 + 审计日志 + 手机快捷配对（派发给 DeepSeek）

> **背景**：借鉴 `Aenvo/MuseLink` 的零信任安全与工程规范，并落地「身份角色卡直写 VM 文件、不再每轮重复塞上下文」架构升级。前端界面由总指挥负责对接，你专注后端接口、安全边界与全量自动化测试。
>
> **硬性规范**：
> - 所有 Python 函数（含异步）单函数 **≤ 50 行**（AST 扫描 0 超标）；
> - 不破坏现有 **160 项 pytest 测试**（注意：新增表放进 `db.py` 独立建表函数，不修改老表基线测试断言）；
> - 严禁在数据库、审计日志、接口返回值或测试代码中泄露明文密码、Cookie、Webhook URL 或 API Key。

---

## 任务卡 #15｜角色卡直写 VM 原生三件套 + 对话零冗余瘦身

### 1. 数据模型与平滑迁移
- 在 `Agent` 模型（`app/models/agents.py`）与 `app/core/db.py` 幂等迁移中新增可空字段：`persona_synced_at: datetime | None`（SQLite 列 `DATETIME`）；
- `AgentOut`（`app/schemas/agent.py`）补充返回 `persona_synced_at: datetime | None = None`。

### 2. 一键烧录 VM 原生三件套（`workspace_service.py` + `routes/agents.py`）
- 新增 `POST /api/agents/{agent_id}/burn-persona`（Admin JWT），请求体：
  `{"label": "前端专家", "role": "developer", "tagline": "...", "prompt": "...", "write_team_rules": true}`
- 逻辑：
  1. 校验为已登录 `muse_direct` 成员；
  2. 通过 `muse_direct_client.write_workspace_file` 并发写入 3 个 VM 原生文件：
     - `SOUL.md`：`# {label} ({role})\n\n{tagline}\n\n{prompt}`
     - `IDENTITY.md`：记录成员在 Muse Hub 中的 `@handle`、备注名 `display_name` 与角色 `role`；
     - `AGENTS.md`（当 `write_team_rules=true`）：写入 `DEFAULT_TEAM_RULES`（团队协作守则）；
  3. 更新 `agent.role`、`agent.system_prompt` 与 `agent.persona_synced_at = utcnow()` 并入库，返回 `{"agent_id", "written_files", "persona_synced_at"}`；
  4. 同步增强 `workspace_service.write_workspace`：手动保存 `SOUL.md` 或 `IDENTITY.md` 成功时也刷新 `agent.persona_synced_at = utcnow()`。

### 3. 对话提示词零冗余瘦身（`muse_direct_runner.py`）
- 升级 `_build_prompt(agent, task, trigger, context=None, roster="", channel_type="group")`（保持旧调用签名完全向后兼容）：
  - 当 `agent.transport == "muse_direct"` 且 `getattr(agent, "persona_synced_at", None)` 非空时：
    - **1v1 单聊（`channel_type == "dm"` 且 `task.id is None`）**：**完全不拼 `DEFAULT_TEAM_RULES` 与 `【你的专属职责】`**，若无 Tier 1 钉选规则，直接返回用户消息正文（极大节省 Token 与首字延迟）；有 Tier 1 钉选规则时仅前置简洁的 `【长期规则】`；
    - **多人群聊（`channel_type == "group"`）**：不再重复拼 `DEFAULT_TEAM_RULES` 与 `【你的专属职责】`，仅轻量附带 `【群成员】`、Tier 1 规则、最近队友发言与当前待回复消息；
  - 未烧录（`persona_synced_at is None`）或非 `muse_direct` 成员：保持原完整注入逻辑兜底，零回归。
- 在 `process_run` 与 `preview_prompt` 中传入真实频道的 `channel.channel_type`。

---

## 任务卡 #16｜分档限时免审批（Timed YOLO）+ 高危强制拦截 + L1 紧急熔断

### 1. 仅存内存的限时免审批服务（`app/services/timed_grant_service.py`）
- 数据仅存进程内存字典（容器重启自动清空，绝不落盘）：`agent_id -> expires_at_monotonic / expires_at_utc`；
- 提供：
  - `grant_timed_yolo(agent_ids: list[int], duration_minutes: int) -> list[dict]`（限制 `1 <= duration_minutes <= 1440`）；
  - `is_timed_yolo_active(agent_id: int) -> bool`（读取时自动清理已过期项）；
  - `revoke_timed_yolo(agent_id: int | None = None) -> int`；
  - `list_active_grants() -> list[dict]`（返回 `agent_id`, `expires_at`, `remaining_seconds`）；
  - `is_high_risk_approval(row: dict) -> bool`：检查审批 `title` / `action` / `summary` / `details` 是否命中高危词（`pay`, `payment`, `checkout`, `purchase`, `付款`, `支付`, `转账`, `sudo`, `rm -rf`, `delete_account`, `keychain`, `credential`, `password`, `.ssh`）。

### 2. 接入审批同步与高危硬拦截（`muse_direct_runner.py`）
- 在 `sync_agent_approvals` 中判定是否自动放行：
  - `can_auto = (agent.approval_policy == "yolo" or timed_grant_service.is_timed_yolo_active(agent.id))`；
  - **高危熔断**：只要 `is_high_risk_approval(row)` 为 `True`，**强制 `can_auto = False`**，绝不自动放行，必须生成人工审批卡并在标题/描述标明 `⚠️ 高危操作已拦截 YOLO，需人工确认`（若系统配置了 `approval_pin`，沿用已有 PIN 校验）。

### 3. 安全控制路由（`app/routes/security.py`，挂载 `/api/security`，Admin JWT）
- `GET /api/security/timed-yolo`：列出所有生效中的限时免审批及剩余秒数；
- `POST /api/security/timed-yolo`：请求 `{"agent_ids": [1, 2], "duration_minutes": 120}`，开启或续期限时 YOLO 并写审计日志；
- `DELETE /api/security/timed-yolo`：可选 Query `?agent_id=1`，撤销单号或全部限时免审批并写审计日志；
- `POST /api/security/emergency-stop`：**L1 一键紧急制动**：
  1. 清空全部内存限时免审批；
  2. 将数据库中所有 `approval_policy == "yolo"` 的成员瞬间改回 `"manual"`；
  3. 取消全站所有 `queued` / `running` `AgentRun`，对正在运行的 `muse_direct` 成员调用 `cancel_chat`（`slot="approval"`，best-effort），恢复 Agent 状态为 `idle`；
  4. 写入高优审计日志，返回 `{"revoked_grants", "downgraded_agents", "cancelled_runs"}`。

---

## 任务卡 #17｜集中式审计与运行日志中心（筛选 + JSONL/CSV 导出）

### 1. 数据表与服务（`app/models/audit_log.py` + `app/services/audit_service.py`）
- 在 `db.py` 的 `_create_v11_tables`（或 `_create_v12_tables`）中创建 `audit_logs` 表及索引（`category`, `created_at`）：
  `id`, `category` (`approval` / `security` / `vm_file` / `scheduler` / `openai_v1` / `auth`), `action` (VARCHAR 64), `actor` (VARCHAR 64), `agent_id` (INT nullable), `channel_id` (INT nullable), `status` (`ok` / `denied` / `error`), `summary` (VARCHAR 300), `created_at` (DATETIME)；
- `record_audit(db_or_none, category, action, actor, status="ok", summary="", agent_id=None, channel_id=None)`：
  - 内置脱敏清洗（自动剔除 `sk-muse-*`、`hatch_sess=*`、`Bearer *` 等敏感片段，截断至 300 字）；
  - 异常静默捕获，绝不阻塞主业务；超过 5000 条时按最旧记录自动清理。

### 2. 关键链路埋点与查询/导出路由（`app/routes/audit.py`，Admin JWT）
- 在审批响应/高危拦截、定时任务执行、VM 上传/删除/烧录、限时 YOLO 与 L1 熔断、OpenAI `/v1/chat/completions` 调用、登录限流与改密码处调用 `record_audit`；
- 接口：
  - `GET /api/audit-logs?category=&status=&agent_id=&q=&page=1&page_size=50`：按时间倒序分页筛选；
  - `GET /api/audit-logs/export?format=jsonl|csv&category=&status=&q=`：返回带 `Content-Disposition: attachment` 的 JSONL 或 UTF-8 BOM CSV 文件；
  - `DELETE /api/audit-logs`：清空历史审计日志并写入一条 `clear_audit_logs` 记录。

---

## 任务卡 #18｜手机端 3 分钟一次性配对码（免输长密码快捷登录）

- 在 `app/routes/auth.py`（可抽小模块 `app/services/pairing_service.py`）实现仅存内存的一次性配对码：
  - `POST /api/auth/pairing-code`（Admin JWT）：生成 6 位高熵无歧义大写字母数字码（排除 `0/O/1/I`），有效期 **180 秒**，最多保留 5 个未用码，写审计日志，返回 `{"code", "expires_in_seconds": 180}`；
  - `POST /api/auth/pairing-exchange`（公开接口，复用现有登录 IP 限流防爆破）：接收 `{"code": "..."}`，恒定时间比对，单码错 5 次立即作废，成功则**立即销毁该码（用后即焚）**、写审计日志并签发标准管理员 JWT（与 `/api/auth/login` 返回结构一致）。

---

## 验收与交付清单（完成后逐项回报）
- [ ] 新增回归测试：`test_task15_persona_burn.py`、`test_task16_security_timed_yolo.py`、`test_task17_audit_logs.py`、`test_task18_pairing_code.py`；
- [ ] 重点覆盖：烧录三件套后 DM 零模板/群聊去冗余、高危操作强制拦截 YOLO、限时免审批到期失效、L1 一键熔断降级所有 YOLO 并停机、审计脱敏与 JSONL/CSV 导出、配对码用后即焚与 5 次错码作废；
- [ ] 全量 `pytest -q` **0 失败**；
- [ ] AST 扫描 `backend/app/**/*.py` 全部单函数 **≤ 50 行**。
