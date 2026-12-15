# 20f（P2 · 逆向拓展 R2）：原生会话治理、设备节点/SSH 边界、高级文件记忆与内容生态

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 协议底稿：`docs/16-muse-api-reverse.md`、`docs/18-muse-capability-map.md`
> 可与 `20e` 并行开发；遵循「先查 `routes.json` + 真机只读探测，再写代码，写操作全带确认与门控降级」。

---

## 一、逆向基线与待攻克目标

以下能力在 `docs/18-muse-capability-map.md` 中均存在原生路由，但当前 Hub 尚未打通或仅接入了最基础的一跳：

| 模块 | 涉及 Muse 路由 | 当前状态 | 本单目标 |
|---|---|---|---|
| **1. 原生会话与消息深度治理** | `session.start/archive/unarchive/pin/unpin/delete`、`chat.mark_seen`、`chat.delete_message`、`chat.history_window`、`pin.*`、`link_preview` | 仅接 `sessions.list`、`session.rename`、`chat.delete_turn` | 补齐云端会话完整操作、按 `anchor_seq` 窗口回溯历史、消息置顶与链接预览 |
| **2. 设备节点操作与 SSH 边界** | `node.rename/heartbeat/unpair/disconnect`、`nodes.invoke_ack/invoke_result/sync`、`ssh.operator.enable/disable` | 仅接 `node.list` 只读列表 | 补齐节点改名/断开/解绑（二次确认），静态还原 `nodes.*` 与 `ssh_access (svc:4)` 协议与权限边界 |
| **3. 高级文件库、记忆整理与连接器二跳** | `fs.library`、`fs.search`、`memory.reindex`、`memory.consolidate`、`connectors.permissions/webhooks/accounts`、`credentials.catalog` | `fs.library/search` 与 `connectors.*` 二跳已证实 `ok`；前端未接 | 产品化接入文件库三预设、结构化文件搜索、记忆索引维护、连接器权限/Webhook/多账号详情与凭据目录 |
| **4. 内容与空间深度生态** | `spaces.debug.*`、`spaces.share.template.publish`、`artifacts.slides.rebuild`、`feed.*`（16 条）、`podcasts.*`（4 条）、`voice.catalog`、`voice.custom_voices.*` | `feed` 3 条、`podcasts` 3 条、`voice.catalog` 已证实 `ok` | 归档完整 schema，首批落地 Space 调试摘要、幻灯片重建、音色目录筛选、播客/信息流只读浏览 |

---

## 二、独占新增文件边界（避免冲突）

### 后端新增
- `backend/app/services/muse_direct/session_node_ext.py`（会话生命周期 + 置顶/链接预览 + 设备节点操作 + SSH 探测）
- `backend/app/services/muse_direct/library_content_ext.py`（`fs.library` / `fs.search` / `memory` 维护 / `connectors` 二跳 / `credentials.catalog` / `feed` / `podcasts` / `spaces.debug` / `voice.catalog`）
- `backend/app/services/session_node_ext_service.py`
- `backend/app/services/library_content_ext_service.py`
- `backend/app/routes/muse_extensions.py`（统一挂载本单新增端点，交付时给出 `main.py` 挂载一行 diff）
- `backend/tests/test_v20_muse_extensions.py`

### 前端新增（极简灰白独立组件，等待集成人按需接线）
- `frontend/src/api/museExtensions.ts`
- `frontend/src/components/agents/ConnectorDetailDrawer.vue`（展示单连接器的权限分组、Webhook 来源、多账号状态——对单账号连接器的 `404` 正常显示「单账号模式」）
- `frontend/src/components/agents/VoiceCatalogPane.vue`（音色目录搜索、筛选、当前/自定义音色查看，区分 `voice_id` 与目录项 `id`）
- `frontend/src/components/vm/FileLibrarySearchPane.vue`（`media / artifacts / recents` 三预设 + 结构化文件名/后缀搜索 + 记忆重建/整合入口）
- `frontend/src/components/agents/FeedPodcastsModal.vue`（信息流搜索/阅读 + 播客单集只读浏览，按需懒加载）
- `frontend/src/components/agents/__tests__/MuseExtensions.spec.ts`

### 文档沉淀
- 在 `docs/16-muse-api-reverse.md` 或新建 `docs/20f-reverse-findings.md` 中记录本单从 `routes.json` 与只读探测中验证出的真实请求体/响应体字段与门控码。

---

## 三、关键技术与安全约束（必须踩准已知坑）

1. **`fs.*` 与 `memory.*` 严格契约**（来自 `docs/18 §4.6–4.7`）：
   - 输入路径**必须相对路径**（传入 `/` 会 400），且必须带非空 JSON body（空体 415）；
   - `fs.search` 的 `name` 必须是对象 `{"contains": "..."}`，不可传字符串；
   - `fs.library` 的 `preset` 严格限定 `media | artifacts | recents`。
2. **`connectors.accounts(id)` 正常 404 语义**：单账号连接器返回 `404 connector does not support multiple accounts`，后端必须翻译为 `{"supports_multiple_accounts": false, "accounts": []}`，禁止当报错弹出。
3. **`voice.catalog` 字段陷阱**：保存音色必须取 `voice_id`，不可误传目录项 `id`；遇到 `403 voice_calling_not_enabled` 或 `voice configuration overrides are not enabled` 必须返回明确中文门控说明。
4. **`chat.history_window` 参数要求**：`anchor_seq` 必须为正整数（`> 0`），前后端双重校验。
5. **高危写操作硬护栏**：
   - `session.delete`、`node.unpair`、`ssh.operator.enable`、`memory.reindex`、`memory.consolidate`、`spaces.share.template.publish` 全部视为敏感写操作：
     - 真机探测阶段**禁止执行**（仅静态读取 `routes.json` 契约 + 本地 mock 单测覆盖）；
     - 产品接口需校验显式确认参数（如 `confirm: true`），前端必须提供二次确认弹窗并写明后果。
6. **严禁新增顶层主导航菜单**：本单所有前端组件均作为现有抽屉/弹窗内的二级扩展或懒加载模块设计，保持主界面极简克制。

---

## 四、验收标准

1. 所有新增 Python 函数含 `async def ≤ 50` 行；所有新增 `.vue ≤ 300` 行且完全遵守极简高级灰白令牌与深浅双主题。
2. 后端单测全覆盖：`fs.library/search` 参数校验、`connectors.accounts` 单账号 404 归一化、`chat.history_window` 非法 `anchor_seq` 拦截、高危写操作未传 `confirm` 拒绝、`403/404` 门控映射。
3. 前端单测覆盖 `ConnectorDetailDrawer`、`VoiceCatalogPane`、`FileLibrarySearchPane` 的正常态、空态、门控态与切 Agent 防串写。
4. 全量 `pytest`、`npx vitest run`、`npm run build` 全部通过；交付报告诚实标明每条路由属于「真机只读已验」还是「静态契约 + Mock 已验」。
