# Muse Hub | Phase 20：存量功能深度打磨与 Muse 协议逆向拓展总纲

> 基线版本：`1.1.17`（主工作台已完成「极简高级灰白」视觉重做并上线 `http://hub.example.com:8910`）
> 当前自动化基线：后端 `551 passed`（含最新 `fleet_control / realtime_sessions / voice_avatar_diag` 回归），前端 `26 files / 113 passed`，Vue 全量 `≤ 300` 行，Python 函数含 `async def ≤ 50` 行。

---

## 一、本轮目标与双轨拆分

本轮分**两条独立轨道**推进，禁止把「存量打磨」和「逆向新协议」混在同一批提交里：

1. **第一轨（P0/P1 · 存量深度打磨，A/B/C/D 四组并行）**
   - 核查发现当前主屏虽已切换为极简高级灰白，但仍有 **80+ 个二级抽屉、弹窗与子面板**残留旧版 `#3370FF` / `#1F2329` / `#F7F8FA` / 蓝紫渐变与盒子套盒子样式；同时移动端仍有部分按钮 `< 40px`、表单未保存提示和长列表细节待收口。
   - 目标：**不扩新业务菜单、不改数据表结构**，把全站已开发功能的视觉统一、深浅双主题零泛白、40px 移动触控、加载/空态/错态/跨账号防串写全部打磨到位。
2. **第二轨（P1/P2 · Muse 协议逆向拓展，R1/R2 两组并行）**
   - 依据 `docs/16-muse-api-reverse.md` 与 `docs/18-muse-capability-map.md`（91 域 / 457 路由），当前后端 `backend/app/services/muse_direct/` 已接入约 100 条路由。
   - 目标：**先真机只读探测验证契约并补全文档，再后端直连封装 + 前端克制集成**，重点攻克子代理实时态、远程浏览器接管、Noise 长流推送、设备节点管理、原生会话治理、高级文件库/记忆整理及内容生态。

---

## 二、任务分派矩阵与文件所有权（零冲突）

| 单号 | 轨道 | 负责范围 | 独占范围（摘要） | 出口条件 |
|---|---|---|---|---|
| [20a · P0](20a-polish-chat-modals.md) | 存量打磨 | 聊天辅件、40px 触控与全局弹窗 | `chat/` 剩余辅件、`channels/`、`settings/`、`CommandPalette`、`MobileMoreSheet`、`ToastStack` | 二级弹窗全统灰白、深浅零漏白、手机主触控 `≥ 40px` |
| [20b · P0](20b-polish-fleet-control.md) | 存量打磨 | 全军团总控、防火墙、额度与连接器 | `agents/` 总控/防火墙/额度/档案/记忆/会话/邀请/接入弹窗（不含作品墙与邮箱） | 25 个组件全统灰白、分项局部重试、未保存拦截 |
| [20c · P1](20c-polish-roles-tasks-approvals.md) | 存量打磨 | 角色库、剧本、任务板与审批中心 | `roles/` 全目录、`tasks/` 全目录 | 审批/任务/剧本操作流畅、无 JSON 倾倒、全统灰白 |
| [20d · P1](20d-polish-vm-gallery-mail.md) | 存量打磨 | VM 远控、文件管理、作品墙与邮箱 | `vm/` 全目录、`VmPreviewWall`、作品墙/Space 4 组件、邮箱 4 组件 | 手机 VM 键盘/文件预览/作品墙/邮箱三态体验拉齐 |
| [20e · P1](20e-reverse-realtime-browser-subagents.md) | 逆向拓展 | 子代理 + 远程浏览器 + Noise 长流 + 能力探测矩阵 | 新增 `subagents` / `browser_task` / `noise_stream` 独立后端模块与探测脚本 | 真机 schema 归档 + 可控降级 + 单测覆盖 |
| [20f · P2](20f-reverse-nodes-sessions-content.md) | 逆向拓展 | 原生会话治理 + 设备节点/SSH + 高级库/记忆/内容生态 | 新增 `session_lifecycle` / `node_ops` / `content_feeds` 独立后端模块与前端克制入口 | 写操作全带确认、403/404 门控优雅降级 |

### 共享入口保护规则
- `frontend/src/views/WorkspaceView.vue`、`frontend/src/style.css`、`frontend/src/stores/workspace.ts`、`backend/app/main.py` 由**最后串行集成人**统一接线；各分单不得擅自冲突修改。
- 新增后端能力必须按独立文件拆入 `backend/app/services/muse_direct/`、`backend/app/services/`、`backend/app/routes/`，并在交付说明中给出需在 `main.py` 挂载的 router 名称。

---

## 三、统一视觉规范（极简高级灰白 · Studio Neutral）

所有 20a–20d 与 20e–20f 前端改动**必须**严格遵守已上线的视觉令牌，禁止回退到旧蓝风格：

| 语义 | 浅色令牌 | 禁止继续使用 |
|---|---|---|
| 主画布 / 卡片 | `bg-white` / `bg-[#F7F7F8]` | `bg-[#F7F8FA]`、`shadow-lg`、多层嵌套白盒 |
| 边框 | `border-[#EAEAEF]` / `border-[#F1F1F3]` | `border-[#DEE0E3]` 叠加 `ring-2` |
| 主文字 / 次文字 / 弱文字 | `text-[#111113]` / `text-[#52525B]` / `text-[#8A8A93]` | `text-[#1F2329]`、`text-[#4E5969]` |
| 主按钮 | `bg-[#18181B] hover:bg-[#27272A] text-white rounded-xl` | `bg-[#3370FF]`、`bg-gradient-to-r from-[#3370FF]` |
| 次按钮 | `bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113] rounded-xl` | 彩虹底色块按钮 |
| 功能强调色 | 仅用于选中态/运行态/低额告警：`#2563EB` / `#10B981` / `#F59E0B` / `#EF4444` | 装饰性彩色背景与大面积渐变 |
| 深色模式 | 所有 `bg-white/95`、`bg-[#...]`、`divide-[#...]` 必须检查 `[data-theme='dark']` 覆盖，**零泛白块** | 写死浅色底且不在 `style.css` 映射 |

---

## 四、硬门禁与安全纪律

1. **基线保护**：必须基于当前完整本地工作区（含未提交的极简改版与线上修复）开发；禁止 `git reset`、回退节点、删减已有测试或改 `VERSION`。
2. **代码体积**：所有 `.vue ≤ 300` 行；所有 Python 函数含 `async def ≤ 50` 行；不引入第二套 CSS 框架或非必要依赖。
3. **逆向安全红线**：
   - 真机探测**默认只跑只读路由**（见 `docs/18-muse-capability-map.md §5.4`）；严禁对生产账号执行不可逆删除、真实外发邮件、真实审批放行、重置引导或修改生产代理。
   - 严禁在文档、测试或日志中粘贴 Cookie、Bearer Token、真实聊天隐私正文或未经脱敏的抓包。
   - 服务端返回 `403`（账号门控）或 `404`（服务端裁剪路由）必须优雅降级并明确标注原因，严禁把未开通能力伪装成失败或吞异常。
4. **验收必跑**：后端 `pytest` 全量通过 + 前端 `npx vitest run` 全量通过 + `npm run build` 通过 + `tools/ui_lazy_check.py` 与 `tools/ui_polish_check.py` 通过（320/375/390/768/1440px 0px 溢出）+ 深浅双主题截图验证。

---

## 五、可直接复制给 DeepSeek 的启动提示词

```markdown
先完整阅读 docs/20-deep-polish-and-reverse-plan.md 和我指定的分单文档（20a~20f 之一）。

当前版本 1.1.17。请务必基于当前完整工作区（含未提交改动）开展，禁止 git reset、回退节点、删减已有测试或修改 VERSION，禁止擅自 git commit 或部署。

执行纪律：
1. 严格遵守分单中的独占文件边界，不碰 WorkspaceView.vue / style.css / workspace.ts / main.py 等共享入口（若需接线，在交付说明列出精确 diff 清单由集成人合入）。
2. 所有前端改动严格遵循「极简高级灰白」令牌（#18181B 主按钮、#EAEAEF 细边框、#111113/#52525B/#8A8A93 字阶），清零分单文件内旧版 #3370FF / #1F2329 / #F7F8FA 与渐变蓝，并确保深色模式零泛白。
3. 移动端优先：覆盖 320/375/390/768/1440px，主要触控目标 ≥40px，禁止横向溢出，保留手机 Enter 换行 / 桌面 Enter 发送与 Lucide 图标。
4. 所有 .vue ≤300 行，Python 函数含 async def ≤50 行。
5. 若执行逆向拓展单（20e/20f）：先按 docs/18-muse-capability-map.md 的只读安全规则实测验证 schema 并更新文档，再实现后端直连与前端克制入口；所有 403/404 门控与慢请求/切账号竞态必须有单测覆盖，绝不拿 mock 冒充真机验证。

交付必须列出：改动文件清单、解决的具体痛点/逆向发现的真实字段、单测与 build 实际命令输出、Playwright 多尺寸深浅主题验证结果、真机已验与未验边界。
```
