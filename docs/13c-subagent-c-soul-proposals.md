# Subagent C 任务书：`SOUL.md` / `AGENTS.md` 进化提案审批闭环（前后端）

> **独占文件**：
> - 新增后端：`backend/app/schemas/soul_proposal.py`、`backend/app/services/soul_proposal_service.py`、`backend/app/routes/soul_proposals.py`、`backend/tests/test_v14_soul_proposals.py`
> - 新增前端：`frontend/src/api/soulProposals.ts`、`frontend/src/components/tasks/SoulProposalList.vue`
> - **禁止修改**：`db.py`、`main.py`、`ApprovalCenterView.vue`（均由主 Agent 集成；本任务中 `soul_proposal_service` 可在首次访问时做安全幂等建表兜底，便于独立跑通单测！）

---

## 一、数据表定义（`soul_proposals`）

主 Agent 会在 `backend/app/core/db.py` 建表，同时 `soul_proposal_service.py` 提供 `ensure_soul_proposals_table(db)` 幂等建表（供独立测试兜底）：

```sql
CREATE TABLE IF NOT EXISTS soul_proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id INTEGER NOT NULL,
    channel_id INTEGER,
    target_file VARCHAR(32) NOT NULL DEFAULT 'SOUL.md',
    title VARCHAR(160) NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    proposed_content TEXT NOT NULL,
    diff_preview TEXT NOT NULL DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'pending',
    reviewed_by VARCHAR(64),
    review_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    reviewed_at TEXT
)
```

---

## 二、Schema `backend/app/schemas/soul_proposal.py`

1. `SoulTargetFile = Literal["SOUL.md", "AGENTS.md"]`（严格白名单，绝不允许越权改任意文件）
2. `SoulProposalCreate`：`target_file: SoulTargetFile = "SOUL.md"`, `title: str (1..160)`, `reason: str (0..2000)`, `proposed_content: str (1..50000)`, `channel_id: int | None = None`
3. `SoulProposalReview`：`action: Literal["approve", "reject"]`, `note: str = Field(default="", max_length=1000)`
4. `SoulProposalOut`：完整字段 + `agent_handle: str` + `agent_name: str`

---

## 三、服务层 `backend/app/services/soul_proposal_service.py`

所有函数 ≤ 50 行：

1. `create_proposal(db: Session, agent: Agent, payload: SoulProposalCreate) -> dict`
   - 若 `agent.transport == "muse_direct"` 且已登录，best-effort 调用 `muse_direct_client.read_workspace_file(agent, payload.target_file)` 获取旧内容（失败则视为空字符串）；
   - 用标准库 `difflib.unified_diff` 生成 `diff_preview`（限制最多 8000 字符）；
   - 时间戳使用 `utcnow().isoformat()`（避免 sqlite3 DeprecationWarning）；
   - 插入 `status='pending'` 并返回完整 DTO。
2. `list_proposals(db: Session, *, status: str | None = None, agent_id: int | None = None) -> list[dict]`
   - 按 `pending` 优先、`id DESC` 排序，补齐 `agent_handle` / `agent_name`。
3. `review_proposal(db: Session, proposal_id: int, payload: SoulProposalReview, reviewer: str) -> dict`
   - **CAS 强校验**：先查行是否存在（404），执行 `UPDATE soul_proposals SET status=:next, reviewed_by=:by, review_note=:note, reviewed_at=:at WHERE id=:id AND status='pending'`，若 `rowcount == 0` 抛 `ConflictError("该提案已处理，无法重复审批")`；
   - 若 `action == "approve"`：
     - 读取对应 `Agent`：若为直连且已登录，先通过 `workspace_service._backup_vm_file`（或同目录备份）把原文件备份到 `your_files/backups/`，再调用 `workspace_service.write_workspace(db, agent, {target_file: proposed_content})` 正式写入 VM 并更新 `system_prompt` / `persona_synced_at`；
     - 若是非直连外部 Agent，则更新 `agent.system_prompt`（仅 `SOUL.md`）并提交；
     - 注意：如果写入 VM 失败，必须回滚提案状态，避免“已批准但实际未落盘”的假成功！
   - 若 `action == "reject"`：仅更新状态与 `review_note`，不触碰 VM 文件。

---

## 四、路由 `backend/app/routes/soul_proposals.py`

- `POST /api/agent-bridge/soul-proposals`（`Depends(get_current_agent)`，201，返回 `Data[SoulProposalOut]`）
- `GET /api/soul-proposals`（`Depends(require_admin)`，支持 Query `status`, `agent_id`，返回 `Data[list[SoulProposalOut]]`）
- `POST /api/soul-proposals/{proposal_id}/review`（`Depends(require_admin)`，返回 `Data[SoulProposalOut]`）

---

## 五、前端组件

1. **`frontend/src/api/soulProposals.ts`**：封装 `list(status?)` 与 `review(id, { action, note })` 及 TS 类型 `SoulProposalOut`。
2. **`frontend/src/components/tasks/SoulProposalList.vue`**（≤ 220 行）：
   - 自动加载提案列表，顶部提供「待审批 / 全部」筛选与刷新；
   - 每条卡片展示：`@agent_handle`、`target_file` 徽章、`title`、`reason`、可折叠等宽字体的 `diff_preview`（`+` 行绿底、`-` 行红底，适配深色模式）；
   - `pending` 状态提供备注框 +「批准并写入 VM」（绿色）+「拒绝」（红色），提交中防连点，结果通过 `toast` 事件通知父组件。

---

## 六、单测 `backend/tests/test_v14_soul_proposals.py`

至少覆盖：
1. Agent 提交 `SOUL.md` 进化提案成功（201），自动生成 `diff_preview`；
2. 提交非法 `target_file`（如 `../etc/passwd` 或 `MEMORY.md`）返回 422；
3. 普通未认证访问 `GET /api/soul-proposals` 返回 401；
4. 管理员批准提案：mock `read_workspace_file` / `upload_workspace_bytes` / `write_workspace_file`，断言先备份再写入，状态变 `approved`；重复批准返回 409；
5. 管理员拒绝提案：状态变 `rejected`，不触发 VM 写入；
6. 批准时若 VM 写入抛错，提案仍保持 `pending`（事务原子性）。
