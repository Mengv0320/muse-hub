# Subagent A 任务书：全军团语义记忆联搜 + 自动 Reindex/Consolidate + Git 时光机

> **独占文件**（严禁改动 `main.py` / `workspace_service.py` 等共享文件）：
> - 新增后端：`backend/app/services/muse_direct/memory_git.py`、`backend/app/services/fleet_memory_service.py`、`backend/app/routes/fleet_memory.py`、`backend/tests/test_v15_memory_and_git.py`
> - 新增前端：`frontend/src/api/fleetMemory.ts`、`frontend/src/components/agents/FleetMemoryModal.vue`、`frontend/src/components/agents/WorkspaceHistoryPane.vue`

---

## 一、底层 Gateway 适配 `backend/app/services/muse_direct/memory_git.py`

复用 `app.services.muse_direct.transport._session` 与 `WORKSPACE_PERSONA_FILES`（所有函数 ≤ 50 行）：

1. `search_memory(agent, query: str, limit: int = 10) -> list[dict]`
   - 调用 `gateway.call_json("memory.search", body={"query": query, "limit": limit}, timeout=15)`；
   - 兼容返回结构（`results` / `items` / `hits` / list），归一化为 `[{"id", "path", "snippet", "score", "updated_at"}]`。
2. `reindex_memory(agent) -> dict` → `gateway.call_json("memory.reindex", body={}, timeout=20)`
3. `consolidate_memory(agent) -> dict` → `gateway.call_json("memory.consolidate", body={}, timeout=30)`
4. `git_log(agent, path: str | None = None, limit: int = 20) -> list[dict]`
   - 若传入 `path`，必须校验属于 `WORKSPACE_PERSONA_FILES`；
   - 调用 `gateway.call_json("git.log", body={"path": path, "limit": limit} if path else {"limit": limit}, timeout=15)`；
   - 归一化为 `[{"commit", "message", "author", "timestamp"}]`。
5. `git_show_file(agent, commit: str, path: str) -> str`
   - 严格校验 `path in WORKSPACE_PERSONA_FILES` 且 `commit` 仅匹配 `^[a-fA-F0-9]{6,64}$`（防注入）；
   - 调用 `gateway.call_json("git.show_file", body={"commit": commit, "path": path}, timeout=15)`，提取文本返回。

---

## 二、业务服务 `backend/app/services/fleet_memory_service.py`

1. `search_fleet_memory(db: Session, query: str, agent_ids: list[int] | None = None, limit: int = 8) -> dict`
   - 筛选已登录的 `muse_direct` Agent，用 `ThreadPoolExecutor(max_workers=min(6, len))` 并发调用 `memory_git.search_memory`；
   - 单机失败不拖垮整体，按 `{"query", "agents": [{"agent_id", "handle", "display_name", "hits", "error"}]}` 返回。
2. `trigger_memory_maintenance(db: Session, agent_id: int, action: Literal["reindex", "consolidate"]) -> dict`
   - 调用对应 `reindex_memory` / `consolidate_memory`。
3. `list_workspace_history(db, agent_id, filename, limit=20)` & `preview_workspace_revision(db, agent_id, filename, commit)` & `restore_workspace_revision(db, agent_id, filename, commit)`:
   - 恢复前必须先用 `workspace_service._backup_vm_file` 备份当前版本，再调用 `workspace_service.write_workspace` 写回历史内容并 best-effort 调 `reindex_memory`！

---

## 三、REST 路由 `backend/app/routes/fleet_memory.py`（全部 `Depends(require_admin)`）

- `GET /api/fleet/memory/search?q=...&agent_ids=1,2&limit=8`
- `POST /api/agents/{agent_id}/memory/reindex`
- `POST /api/agents/{agent_id}/memory/consolidate`
- `GET /api/agents/{agent_id}/workspace-history?file=SOUL.md&limit=20`
- `GET /api/agents/{agent_id}/workspace-history/{commit}?file=SOUL.md`
- `POST /api/agents/{agent_id}/workspace-history/{commit}/restore`（Body: `{"file": "SOUL.md"}`）

---

## 四、前端组件

1. **`frontend/src/api/fleetMemory.ts`**：完整 TS 类型与 API 封装。
2. **`frontend/src/components/agents/FleetMemoryModal.vue`**（≤ 240 行）：
   - 顶部搜索框 + 回车并发搜全军团记忆；
   - 按 Agent 分组展示命中片段与路径，支持对单个 Agent 点击「重索引」/「整理压缩记忆」按钮；深色模式友好。
3. **`frontend/src/components/agents/WorkspaceHistoryPane.vue`**（≤ 220 行）：
   - Props：`agentId: number`、`filename: string`；Emits：`restored`、`toast`；
   - 展示 Git 提交列表、选中某次 commit 预览历史全文，提供带二次确认的「备份当前并回滚到此版本」按钮。

---

## 五、单测 `backend/tests/test_v15_memory_and_git.py`

覆盖：并发联搜（含单机异常隔离）、`reindex`/`consolidate` 路由鉴权与调用、`git_show_file` 拦截非法文件名（`../etc/passwd`）与非法 commit hash、回滚前先备份再写入 VM。
