# Muse Hub 5k Star 项目重审

> 日期：2026-12-15 ｜ 基线：`main` @ `f25fc24` + 当前未提交工作区 ｜ 审计者：lead

## 0. 总裁决

**代码底子是 8 分，开源包装是 2 分。**

这个项目不缺功能：59,941 行源码、467 个代码文件、110 个 Vue、262 个 Python，后端 pytest 全绿，
前端 194 个 vitest 用例全绿，`npm run build` 通过。它缺的是：陌生人点进 GitHub 的**前 30 秒**。

按现在状态直接公开：不会自然长到 5k star。不是代码不行，是「看不懂 + 跑不起来 + 不敢转」。

| 维度 | 分数 | 依据 |
|---|---:|---|
| 产品深度/差异化 | 9/10 | 群聊调度、VM 实时画面、SOUL 文件、任务看板，不是演示级玩具 |
| 工程测试 | 7/10 | 后端 + 前端测试全绿；但 CI 不跑前端测试 |
| 首屏转化 | 2/10 | README 18,991B 长文，无截图；标题只对 Meta Muse 用户有意义 |
| 上手门槛 | 1/10 | 必须 Meta 账号 + 云端浏览器登录；无 demo 模式 |
| 开源仓库就绪 | 2/10 | 207 条脏改动、无 remote、CI 会因 1 个 301 行 Vue 失败 |
| 文档 | 4/10 | docs 57 篇 497KB，无目录入口，全中文内部纪事风 |
| 社区运营 | 2/10 | 有模板/CI，但无 release、无 ghcr pull 指引、无 demo 链接 |

**一句话结论：先别再加功能。用 4–6 周把「让别人 3 分钟跑起来并愿意转发」补齐，最有机会冲 5k。**

---

## 1. P0：公开发布前必须清掉的 5 个阻断

### P0-1 工作区 207 条脏改动，git remote 为空

- `git status --short | wc -l` → **207**（148 modified + 59 untracked）；`git diff --stat` → 148 files, +4976/−3362。
- `git remote -v` → **空**；`git branch --show-current` → main；HEAD `f25fc24`，共 54 commits。
- 根目录还有未跟踪的 `.deploy_phase20.tar.gz`（652,007B）和 4 个 `e2e-task-contract*.db*` 残留。
- tag 里混着 20+ 个 `checkpoint-*` 与 `v2.0-checkpoint`/`v3.0-checkpoint`，社区看第一次会以为是私人备份仓库。

**动作**：`git add` 前逐个确认未跟踪文件 → commit 到干净 main → 建 GitHub 仓库 → push → 删 checkpooint tag / 切 protected branch。
（本轮按约定没有擅自 commit，这一条留给你拍板。）

### P0-2 CI 现在会红：`VmFilesBrowserPane.vue` 301 行

CI 的 Vue gate 是 `wc -l > 300` 即失败；该文件当前 **301 行**（newline 301，13,345 chars）。
紧跟其后是 4 个 300 行文件：`FirewallRulesPane.vue`、`ArtifactsTabPane.vue`、`AddAgentModal.vue`、`FleetGalleryModal.vue`。

**动作**：把 `hiddenCrumbs`/`shownCrumbs` 的分支提成 `vmFileUtils.ts` 函数（或把面包屑 JSX 拆成小组件），
先把 301 降到 ≤280，再谈 5k。CI 绿是「可信」的最低成本信号。

### P0-3 README 把现成的 7 张截图藏了起来

- `README.md:50` 写着「为避免暴露真实聊天记录与账号信息，开源仓库不附带界面截图」。
- 但 `docs/screenshots/` 里 **7 张已跟踪截图**一直躺着：desktop-workspace.png（142KB）、vm-file-browser.png、
  group-chat-memory.jpg、agent-fleet.png、vm-live-split.jpg、mobile-view.png、vm-soul-editor.png。
- README 全文只有 1 处 docs/ 链接，无一张图。三处 `<your-username>` 占位没换：README.md:23、:149、README_EN.md:13。

**动作**：首屏放 1 张主视觉 + 3 张图（三栏工作台 / VM 接管 / 灵魂文件）；
删掉「无可奉告」那句；替换占位 URL。这一条是 5k star 投产比最高的一步。

### P0-4 首屏卖的是「Meta Muse 多账号」，把 99% 的人挡在门外

README 的 H1 副标题是「把多个 Meta Muse 拉进同一个群聊，一起干活」。
不懂 Meta Muse 的人读完不知道这跟我有什么关系；懂的人也必须先有账号才能跑。

**动作**：把类别抬到「自托管 Multi-Agent 工作台」，Meta Muse 降级为「内置 connector」；
加一个不依赖真实账号的 demo 模式（录播/回放或本地 mock agent）；再补 OpenAI-compatible / CLI 的 adapter roadmap。
「3 秒看懂 + 3 分钟跑起来」是 5k star 的入场券。

### P0-5 docs 57 篇 497KB，无入口

`docs/` 57 个 md、64 个文件、497,102B，编号从 01 到 20f 混着 subagent 任务书、事故复盘、逆向分析。
新读者不知道从哪篇看，也不知道哪些是产品文档、哪些是内部笔记。

**动作**：建 `docs/README.md` 索引（30 秒阅读路径）；把 `1x-2x deepseek/v1.x master-plan` 和 subagent 任务书移进
`docs/internal/`；面向用户只留 Quickstart / 部署 / 架构 / 常见问题 4 篇；剩下的标「内部存档，不代表当前行为」。

---

## 2. 工程审计

### 2.1 流水线（最值得立刻补的洞）

`.github/workflows/ci.yml` 目前：
- backend：pip install → pytest -q → 函数 ≤50 行 AST gate → `smoke_full_e2e.py --local --mode sandbox` ✅
- frontend：npm ci → npm run build → Vue ≤300 行 gate

**缺口**：**前端 194 个 vitest 用例完全不在 CI 里**（`npm test` 没被调用）；无 lint；无 coverage；无依赖扫描。
直接改 `ci.yml` 前，先说事实：`npm run build` 里的 `vue-tsc --noEmit` 只保类型，不保行为。

### 2.2 构建性能

`npm run build` 通过，但有告警：`dist/assets/index-CJnRqM6B.js 682.29 kB │ gzip 198.33 kB`。
`vite.config.ts` 无 `manualChunks`；主 bundle 里塞着全部页面。建议：路由级 `defineAsyncComponent` 优先、`manualChunks`
拆 vue/pinia/lucide vendor、目标把首包压到 <350KB（gzip <130KB），加 `build.rollupOptions.output.manualChunks`。

### 2.3 测试与门禁

- backend pytest 全绿（625 条量级）；前端 vitest 43 文件 / 194 用例全绿（8s）。
- 函数 ≤50 gate: **over50=0，通过**。Vue gate: 1 个违规（见 P0-2）。
- 缺：前端进入 CI、coverage 基线、coverage 不倒退 gate、对 `npm run build` 的 chunk 体积 gate。

### 2.4 安全 / 依赖（审计要点）

- token 存在 `localStorage`（`frontend/src/api/client.ts:17`），任何 XSS 可读；未发现全站 CSP（只有 3 处 iframe 局部 CSP）。
  建议：上 `Content-Security-Policy` 响应头；或换 HttpOnly cookie + SameSite。
- `SECURITY.md` 自述旧 `?token=` 兼容入口仍存在、建议代理层拒绝——公开前至少在默认配置关闭。
- 正面：`frontend/src/utils/markdown.ts` 先 `escapeHtml` 再拼 HTML，未走 `v-html` 原始注入。
- `backend/requirements.txt` 里 `muse-cli>=0.3.32`、`cryptography>=42.0.0` 无上限未锁；建议 `uv pip compile` 出哈希 lock。
- 缺 `.github/dependabot.yml`、CODE_OF_CONDUCT、CODEOWNERS。
- 敏感扫描本轮未能完成（安全网拦截了含 .env 的 grep），发布前必须独立跑 gitleaks + `git log --all -p | grep` 全史检查。

### 2.5 代码规模分布的提醒

- 最大 Python：task_service.py 867、muse_direct/chat.py 670、firewall_native 643、fleet_control 591、hubctl_service 497。
- 110 个 Vue 中已有 5 个 ≥300 行；跑 `wc -l` 可复现。
- 不要为了 5k 再重构大文件，本轮只做「压回门禁内」的最小抽取。

---

## 3. 产品定位重写（5k star 的核心变量）

### 3.1 现在的定位是一个功能，不是一个类别

「把多个 Meta Muse 拉进同一个群聊」——没听过 Meta Muse 的人不知道跟自己有什么关系；
听过的人也得先有账号。**5k star 靠的是「哇」和「我也能跑」**，不是功能清单。

### 3.2 建议的一句话

- **H1**：Muse Hub
- **H2/H1 副标题**：Self-hosted, multi-agent workspace for a team of AI agents
  （中文：把一群 AI 装进一个群里，让它们真的干活）
- 副标题补充：群聊协作 · 共享任务看板 · 虚拟机接管 · 原生 SOUL 文件 · 单容器 · SQLite · MIT
- 首屏三件套：**一张主截图 / 一段 10 秒 GIF / 一行启动命令**
- 把「Bring your own agent」放出来：Muse 是第一个 connector，不是唯一前提。

### 3.3 README 首屏重写（19KB → 2KB 再展开）

1. 第一屏只留：一句定位 + 主截图 + 3 个 badge（License、CI、Latest release）。
2. 第二屏：`docker compose up -d` 三行 quickstart + 一键 demo。
3. 第三屏：三条差异化证据（多 Agent 群聊调度 / VM 实时接管 / SOUL 文件）。
4. 长文全部下沉到 `docs/guide/`；主 README 末尾一篇「Read more」。
5. 把 `docs/screenshots` 真实图放到 `docs/` 下并在 README 引用；补一张 GIF。
6. README_EN 与中文同结构（现在 3.3KB 只是中文版子集）。

### 3.4 差异化护城河（别让它们淹没在功能清单里）

- **群聊调度 + `max_hops`/`auto_reply` 防环 + `/discuss` 接力**：多 Agent 真正的「会议室」，不是 prompt 拼接。
- **VM 实时画面 + 人工接管 + 云端浏览器登录**：别的项目没有的「能看、能接管」。
- **SOUL.md / IDENTITY.md / AGENTS.md / USER.md 五件套 + 烧录**：Agent 有可读写的长期人格，而不是参数。
- **单容器 / 单端口 / SQLite**：一条命令自托管，不依赖云。

---

## 4. 90 天 5k Star 路线（按顺序做，别跳）

| 时间 | 动作 | 成功标准（可验收） |
|---|---|---|
| D1–D3 | 清工作区、建 remote、修 301 行 Vue gate、CI 绿；补 `npm test` 进 CI | GitHub 上 0 红 check |
| D4–D7 | README 首屏重写、放 7 张截图、补 GIF、换 `<your-username>` | 新人 30 秒说出产品是什么 |
| W2 | 免账号 demo（录播/回放或本地 mock agent）、GHCR 镜像 + `docker pull` | 陌生人 3 分钟能跑起来 |
| W2–W3 | docs 索引 + 4 篇用户文档 + 英文 README 对齐 | docs/README.md 有 30 秒阅读路径 |
| W3 | 发 `v1.2.0` / changelog / release notes / badge | Latest release 有内容 |
| W4 | Show HN + Reddit r/LocalLLaMA + Linux.do + V2EX + B站 / X | 首日 500+ star 冲刺素材 |
| W5–W12 | 48h 回 issue、每三周 release、good-first-issue、贡献者墙 | 30 日留存 & 贡献者 ≥10 |

**增长算账**：5,000 star 大约需要 10 万级真实到访 × 5% 转化。一次首页 = 2–5 万访问，
所以只有 2–3 次首发窗口——**每次都要有能转发的截图和能跑的命令**。

**绝不做的**：买 star、刷数据、把 20 篇内部 doc 全堆首页、为了 star 改方向。5k 是结果，不是 KPI。

---

## 5. 重新想清楚：五个根本判断

1. **这不是「多号管理器」，是「Agent 团队的工作台」**。用户不是在管理账号，是在指挥一支能交付的团队。
2. **目标用户不是有 5 个 Meta 账号的人**，是想让 AI 真干活、又不想把数据交给云端的开发者 / 自托管玩家。
3. **护城河不是模型，不是 prompt**，是「能看见、能接管、能留下痕迹」的运行时（VM 画面、SOUL 文件、任务看板）。
4. **5k star 的触发点不是功能数量，是一个可截图的瞬间**：3 个 Agent 在群里接力求职，你旁边看着它们开虚拟机干活。
5. **开源不是把文件推上 GitHub**，是给陌生人一条「30 秒懂 → 3 分钟跑 → 3 天愿意贡献」的路。

## 6. 今天就能开的 issue（按投入产出排序）

- [ ] P0 清理 207 条工作区改动并建立 GitHub remote（先做 secrets 全史扫描）
- [ ] P0 修复 `VmFilesBrowserPane.vue` 301 行，把 Vue gate 拉回绿
- [ ] P0 README 首屏：加主截图 + 3 张 docs/screenshots 图 + 替换 `<your-username>`
- [ ] P0 把 `npm test`（vitest 194）加进 `.github/workflows/ci.yml`
- [ ] P1 README 从 19KB 精简到 2KB（长文下沉 docs）
- [ ] P1 建 `docs/README.md` 索引；内部规划文档移 `docs/internal/`
- [ ] P1 加无账号 demo 模式 / GHCR 一键运行 / 启动 GIF
- [ ] P1 加 CSP 响应头、默认关掉 `?token=` 兼容入口
- [ ] P2 拆主 chunk（682KB → <350KB）；加 coverage、dependabot、CODE_OF_CONDUCT

## 7. 审计边界（诚实说明）

- 本次为静态审计 + 本地可复现验证；未修改业务代码（除新建本报告）。
- 敏感信息扫描被安全网拦截（无法对 .env 模式做 grep），**必须在 push 前独立跑 gitleaks 全史扫描**。
- 未连接生产环境、未做真实外部用户测试；5k 数字为经验估算，不是承诺。
- 关键证据均可复现：`git status --short | wc -l`=207、`git remote -v`=空、
  `wc -l frontend/src/components/vm/VmFilesBrowserPane.vue`=301、`npm run build` chunk 682.29kB、
  `npx vitest run`=43 files/194 tests。

## 8. 修复记录（2026-12-15 09:05）

- [x] P0-2 `VmFilesBrowserPane.vue` 301 → 292 行；`breadcrumbState` 抽到 `vmFileUtils.ts`，+3 tests
- [x] P0-3 README 首屏主图 + 6 张截图图库；删除「不附带截图」声明；加 docs 索引链接
- [x] CI 增加 `npm test`；vitest 44 files / 197 tests 全过
- [x] 新建 `docs/README.md` 文档索引
- [x] `.gitignore` 增加 `.deploy_*.tar.gz`
- [ ] P0-1 GitHub remote / push（需要你的 GitHub 仓库）
- [ ] P0-4 免账号 demo 模式；P0-5 内部文档归档拆分
