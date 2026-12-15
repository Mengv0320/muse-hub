# Muse Hub 全功能端到端测试与 Agent 实时执行进度追踪任务卡（派发给 DeepSeek）

> **目标**：解决两大问题：
> 1. **实时可见、告别黑盒**：当 Agent 正在执行指令或操作 VM 浏览器时，面板必须能实时看到它「当前执行到哪一步、已耗时几秒、是否卡在验证码/审批/网络」，不再干等猜测；
> 2. **全链路自动化回归测试**：覆盖从「敏感凭证卡片输入」到「浏览器操作、选择卡、审批卡、VM 接管、灵魂文件、记忆与安全限流」的完整功能矩阵，跑完直接输出验收报告。
>
> **硬性规范**：
> - 所有 Python 函数（含异步）单函数 **≤ 50 行**（AST 扫描 0 超标）；
> - 不破坏现有 126 项 pytest 测试；
> - 测试与日志中严禁泄露任何真实/测试明文密码、Cookie、Webhook URL。

---

## 第一部分：Agent 实时进度追踪与卡顿预警增强

### 1.1 丰富 Meta 执行步骤解析与耗时心跳（`app/services/muse_direct_client.py`）
1. 升级 `_progress_text(event: dict) -> str | None`：
   - 除 `tool.call` / `tool.start` / `delta.status` / `thinking` 外，补充识别浏览器与工具结果事件（如 `browser`、`computer`、`action`、`navigate`、`click`、`screenshot`、`delta.presentation`）；
   - 若事件载荷包含目标网址（`url` / `domain`）或动作名（`action` / `title` / `step`），提炼成可读中文步骤，例如：
     - `正在打开网页: example.com`
     - `正在浏览器操作: 点击/输入...`
     - `正在生成截图或文件...`
     - `正在运行工具: python`
2. 在 `_await_rich(..., on_progress=...)` 轮询循环中增加 **静默耗时心跳与卡顿识别**：
   - 记录 `started_at = time.monotonic()` 与 `last_event_at = started_at`；
   - 若超过 **12 秒** 未收到新事件，每 10 秒回调一次心跳进度：
     - `12s <= silent < 35s`：`已运行 {elapsed}s，等待 Muse 返回下一步...`
     - `silent >= 35s`：`已等待 {elapsed}s 无新进度（可能卡在网页验证或待审批，可点「看 VM」接管或「停止」）`
   - 保持现有 1.5 秒节流，绝不刷爆 WebSocket。

### 1.2 步骤时间线落库与实时诊断接口（`app/services/muse_direct_runner.py` + `app/routes/channels.py`）
1. 在 `muse_direct_runner._progress_callback` 中：
   - 广播 `agent.status` 时附带 `elapsed_seconds: int` 与 `stalled: bool`（当步进文案包含「无新进度」或静默 ≥ 35s 时为 `True`）；
   - 当进度文案发生实质变化（非纯秒数心跳）时，轻量追加一条 `AgentRunStep(run_id=run_id, step_no=..., kind="progress", detail_json=...)`（最多记录 20 步，异常静默忽略不阻塞主流程），便于右侧任务看板展开回溯每一步执行轨迹。
2. 新增管理端诊断接口 `GET /api/channels/{channel_id}/live-status`（Admin JWT）：
   - 返回该频道当前正在运行或排队的 `runs` 列表，每项包含：`run_id`、`agent_id`、`handle`、`status`、`current_step`、`started_at`、`elapsed_seconds`、`stalled`、`recent_steps`（最近 8 条步骤记录），供前端或巡检脚本一眼确认「有没有卡住、卡在哪一步」。

---

## 第二部分：全功能自动化端到端测试套件

### 2.1 新增全链路回归测试文件：`backend/tests/test_e2e_full_journey.py`
使用 FastAPI `TestClient` + 精准 Mock Meta Gateway，完整串联以下 **10 大业务场景**（全部断言 HTTP 状态码、数据库状态、WebSocket/广播载荷与安全边界）：

1. **场景 1｜敏感凭证卡片（阅后即焚全校验）**
   - 调用 `POST /api/channels/{cid}/secret-dispatch` 传入账号 `demo_user@example.com`、唯一哨兵密码 `E2E_Sentinel_Pwd_9988`、备注说明；
   - 断言返回 `201`、`msg_type == "secret_receipt"`、`meta.secret_receipt.masked_account == "dem***@example.com"`；
   - 扫描 SQLite `messages`、`agent_runs`、`agent_run_steps` 与捕获日志（`caplog`）：**哨兵密码出现次数必须严格为 `0`**；
   - 验证 `muse_direct` 后台投递收到完整指令且仅将脱敏回复写入群聊；验证 `external_http` 一次性队列读取一次后即焚（第二次 poll 为空）。
2. **场景 2｜指令路由、防环跳数与免打扰**
   - 群内 `@单成员` 仅触发 1 个 Run；无 `@` 普通消息仅智能单点触发 1 个 Run；`/discuss` 模式可触发接力且触达 `max_hops` 自动停机；
   - 关闭某成员 `PATCH /api/channels/{cid}/members/{aid}` `auto_reply=false` 后，无 `@` 不触发、显式 `@` 正常触发；
   - 频道静音 `POST /api/channels/{cid}/mute` 立即取消所有 `queued` runs。
3. **场景 3｜操作浏览器实时进度、卡顿识别与中途打断**
   - 模拟一次分阶段执行的浏览器任务（阶段 1 `打开网页` → 阶段 2 `点击元素` → 阶段 3 模拟静默超时触发 `stalled` 预警）；
   - 验证 `on_progress` 回调按序收到可读中文步骤并写入 `agent_run_steps`；
   - 验证 `GET /api/channels/{cid}/live-status` 准确返回当前 `current_step`、`elapsed_seconds`、`stalled` 与 `recent_steps`；
   - 调用 `POST /api/channels/{cid}/stop-generating` 验证取消排队/运行中 Run 并调用 `cancel_chat`（`slot="approval"`），Agent 恢复 `idle`。
4. **场景 4｜VM 实时画面唤醒、接管、交还与剪贴板**
   - 模拟 `computer.context` 返回处于 `parked/completed` 的已有浏览器任务，验证 `POST /api/agents/{id}/vm-screen/start` 自动调用 `browser_task.present` 唤醒并返回有效 `vnc_url`；
   - 依次测试 `takeover`（`control_owner == "user"`）、`clipboard` 写入中文、`release(close_browser=False)`（交还给 `agent`）、`release(close_browser=True)`（关闭回收）；
   - 验证非法 WebSocket `session_token` 连接 `/api/vm-screen/ws/invalid` 被 `4401` 拒绝。
5. **场景 5｜互动选择卡与原生审批卡（手动 + YOLO）**
   - 选择卡：`POST /api/messages/{id}/choose` 锁定选中项、禁止非法选项、生成 `@原Agent 选项` 定向触发回复；
   - 手动审批：`approval_policy="manual"` 生成 `muse_native_approval` 审批卡，调用 `POST /api/interactions/{id}/respond`（`decide` / `allow_once` 与 `deny`）正确回写 Meta 并更新状态；
   - YOLO 审批：`approval_policy="yolo"` 自动放行且不产生阻塞卡。
6. **场景 6｜双向图片/附件与无后缀中文名兜底**
   - 上传合法 PNG（含无扩展名文件名但 `content_type=image/png`）成功落盘；拒绝 `.exe` 与超限文件；
   - 验证 `media_service.save_bytes` 与 `_save_vm_attachments` 优先取真实路径扩展名；
   - 验证 `upload_file_to_vm` 发送完整的 `{"path", "data_base64", "overwrite": True, "append": False, "create_parent": True}` 载荷。
7. **场景 7｜VM 原生灵魂文件读写与全军团同步**
   - `GET/PUT /api/agents/{id}/workspace-files` 验证发送完整 `{"path", "text", "overwrite": True, "append": False, "create_parent": True}`；拒绝 `../evil.md`；
   - `POST /api/agents/sync-user-profile` 验证并发写入与单号失败容错；
   - `GET /api/agents/{id}/vm-files` 验证识别 Meta `type="directory"` / `modifiedAt`、过滤隐藏 `.ssh` 目录、拦截路径穿越。
8. **场景 8｜三层记忆、历史向上分页与 Markdown 导出**
   - 钉选 Tier 1 记忆 → 查询存在 → `DELETE /api/channels/{cid}/context/{item_id}` 删除成功；
   - `before_id` 向上分页返回正序结果与准确 `has_more`；
   - `GET /api/channels/{cid}/export?format=markdown` 返回正确 `UTF-8` 附件头且不含明文密钥。
9. **场景 9｜定时主动推送与内部标记清洗**
   - 验证 `[[hatch_widget:...]]` 自动从助手文本中剥离；
   - 验证 `tasks.runs` 兜底同步能捕获发往子会话的 `scheduled` 成功任务，同时自动跳过空的 `heartbeat` 运行。
10. **场景 10｜运维安全（Webhook 加密、网络测速、登录限流、改密码）**
    - Webhook URL 落库为 `webhook_url_enc` 密文且对外脱敏；
    - `POST /api/settings/check-network` 拒绝非法代理协议，正常返回各节点延迟；
    - `POST /api/auth/login` 连续错误 10 次触发 `429 Too Many Requests`（测试结束清理该测试 IP 计数避免影响后续用例）；
    - `POST /api/auth/change-password` 校验旧密码并生效新密码。

---

### 2.2 新增可选真机冒烟巡检脚本：`backend/scripts/smoke_live_e2e.py`
编写一个独立的命令行巡检脚本（支持参数 `--base-url http://127.0.0.1:8910 --username admin --password ...`），可在真实部署环境一键跑完无损冒烟（健康检查、登录、网络测速、读取成员、频道分页、导出 Markdown、记忆增删、实时状态查询、只读检测 VM 灵魂文件与目录），以表格形式打印每项 `PASS / FAIL` 与耗时 `ms`，任何失败返回非零退出码。

---

## 验收交付清单（DeepSeek 完成后回报）
- [ ] `muse_direct_client.py` 增强浏览器/工具进度识别 + 静默耗时心跳与卡顿提示；
- [ ] `muse_direct_runner.py` 广播 `elapsed_seconds` / `stalled` 并记录 `AgentRunStep`，新增 `GET /api/channels/{id}/live-status`；
- [ ] `backend/tests/test_e2e_full_journey.py` 10 大场景全部通过，全量 `pytest -v` 0 失败；
- [ ] `backend/scripts/smoke_live_e2e.py` 可直接运行且语法/类型无误；
- [ ] AST 扫描 `backend/app/**/*.py` 全部函数 ≤ 50 行。
