# Muse Hub 全场景使用体验巡检与优化任务卡（派发给 DeepSeek）

> **任务目标**：请你（DeepSeek）以「真实重度用户 + 多 Agent 协同压力测试者」的身份，自己编写并运行多角色模拟探针/子代理脚手架，把 Muse Hub 从「刚部署首次登录」到「5～6 个 Muse 并发干活」的真实使用体验完整跑一遍，系统性找出**卡顿、静默、报错不友好、状态不同步、并发排队阻塞、代理切换/重连痛点、多端体验断层**，并按优先级落地一批高性价比的后端/协议层体验优化。
>
> **硬性规范**：
> - 所有 Python 函数（含异步）单函数 **≤ 50 行**（AST 扫描 0 超标）；
> - 不破坏现有 160 项 pytest 测试，所有新增优化均附带自动化回归测试；
> - 严禁在报告、日志或测试代码中写入任何真实服务器 IP、真实密码、真实 Cookie 或明文密钥。

---

## 第一部分：自主体验巡检（请先输出体验诊断报告 `docs/09-ux-audit-report.md`）

请针对以下 **7 条真实用户高频路径**，逐一检查代码逻辑 + 用脚本/模拟代理实跑，记录每条路径的「真实痛点、触发条件、用户看到的表象、建议修复方案（按 P0/P1/P2 分级）」：

1. **首日接入与多号管理体验**
   - 接入 5～6 个 `muse_direct` 账号时：Handle 冲突提示、Cookie 失效自动降级提示、云端浏览器并发上限（`MAX_CONCURRENT_SESSIONS=3`）满载时的排队/报错文案是否直观？
   - `POST /api/agents/health-check` 批量巡检 6 个号时，单个号代理超时是否拖慢整体返回？是否应加单号超时隔离与结构化错误归类（网络不通 / 代理拒连 / Cookie 过期 / VM 冷启动）？
2. **群聊与单聊响应流畅度**
   - 当同一个 Agent 连续收到 2～3 条消息（用户补发一句话、或群里连发两句）时：当前排队、合并、打断体验如何？用户发新消息时能不能明确知道「前面还有几条在排队」？
   - 当 Meta 返回 `commentary`（如「我先查一下」）后进入长耗时工具调用，用户切频道再切回来，`GET /api/channels/{id}/live-status` 里的 `current_step` 是否准确反映最新旁白，而不是停留在「正在思考回复」？
3. **浏览器操作与卡顿接管体验**
   - Agent 操作网页遇到 Cloudflare/登录验证码卡住 35 秒以上时，除了 `stalled=true`，是否能把当前 `vm_screen` 里正在跑的 `current_url` / `page_title` 摘要也带给用户，一眼看出卡在哪个网站？
   - 多个独立浏览器窗口（如 AI 窗口 + 手动窗口）并存时，`release(close_browser=True)` 或切换窗口是否存在旧 token 残留？
4. **定时任务与主动推送体验**
   - 本地秒级调度器（`scheduled_jobs`）与 Meta 原生定时任务（`tasks.runs`）并存时，如何避免重复提醒、如何支持对失败的定时任务查看具体失败原因（目前 `last_status` 只有 `ok`/`error`，缺 `last_error` 摘要）？
   - 本地定时任务支持哪些时区？若用户传入 `UTC+8` 或标准 IANA 时区，容错是否足够友好？
5. **三层记忆与上下文噪声控制**
   - 频道消息很多时，自动压缩摘要（`_summary_content`）是否把 `@handle` 指令前缀或长报错堆栈塞进「关键进展」？能否让摘要更像人话（去掉冗余 `@xxx`、去重相似提问、保留核心结论）？
6. **热代理、网络容错与 OpenAI `/v1` 网关体验**
   - 切换全局 `default_proxy` 后，除了新请求走新代理，旧代理池里的废弃连接是否会滞留内存直到 240s TTL？能否在更新 `default_proxy` 时主动清理旧池连接？
   - OpenAI `/v1/chat/completions` 在 `muse-pool` 模式下，如果轮询到的那个 Agent 恰好 Cookie 过期或临时报错，是否能**自动故障转移到下一个在线 Muse**，而不是直接给客户端抛 503？
7. **错误提示人话化审计**
   - 全盘扫描 `backend/app/routes/` 与 `backend/app/services/` 中抛出的 `AppError` / `ConflictError` / `MuseDirectError`：把生硬的英文异常（如 `TimeoutError`、`ConnectError`、raw HTTP status）统一翻译成带**操作建议**的中文提示（例如「连接 Meta 超时，建议去系统设置测速或检查代理」）。

---

## 第二部分：优先落地的高价值体验优化（直接编码实现）

完成上面巡检报告后，请直接落地以下 **5 项确定高收益优化**（加上你在巡检中发现的其他 P0/P1 问题）：

1. **OpenAI `/v1` `muse-pool` 自动故障转移**：当 `model="muse-pool"` 选中的成员失败（`MuseAuthError` / 瞬时通信失败）时，自动按序尝试池中下一个可用在线成员（最多试完当前池内成员），并把失败成员标记状态，避免外部客户端（Cursor / Cherry Studio / OpenClaw）偶发报错。
2. **热代理切换即时清池**：修改 `default_proxy` 时主动调用 `muse_direct_client.clear_gateway_pool()` 立即关闭并清空旧连接池，避免旧隧道残留。
3. **定时任务记录 `last_error` 摘要**：为 `scheduled_jobs` 补充可空迁移列 `last_error`（TEXT，≤ 200 字，仅存错误类型与安全中文提示，绝不存 Cookie/密钥），执行失败时写入，让用户一眼知道为什么没发出去。
4. **进度旁白同步写入 `agent.current_step` 并优化 `live-status` 展示**：在 `_progress_callback` 收到实质进度变化（含 Meta `commentary`）时更新对应进度记录，并确保 `GET /api/channels/{id}/live-status` 返回当前排队人数 `queue_position`（从 1 开始）及更清晰的中文步骤。
5. **结构化记忆提炼清洗 + 常见网络/代理异常中文友好翻译**：
   - 记忆摘要剔除无意义的纯 `@handle` 前缀和重复前缀；
   - 统一封装 `_friendly_error(exc)`，把 `ReadTimeout`、`ConnectError`、`ProxyError`、`RemoteProtocolError` 转成带排查建议的中文错误文案。

---

## 第三部分：验收与交付清单

完成后请回报以下 4 项验证结果：
- [ ] 输出完整体验巡检报告：[docs/09-ux-audit-report.md](docs/09-ux-audit-report.md)（按 P0/P1/P2 列出痛点与改进建议）；
- [ ] 完成第二部分全部 5 项体验优化代码，新增回归测试文件 `backend/tests/test_ux_optimizations.py`；
- [ ] 全量 `pytest -q` **0 失败**；
- [ ] AST 扫描 `backend/app/**/*.py` 全部单函数 **≤ 50 行**。
