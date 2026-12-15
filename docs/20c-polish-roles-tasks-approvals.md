# 20c（P1 · 存量打磨）：角色库、剧本、任务板与审批中心深度打磨

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 可与 `20a / 20b / 20d` 完全并行。

---

## 一、独占文件范围

### 1. 角色库与剧本目录（`roles/` 全目录）
- `frontend/src/components/roles/RoleGalleryView.vue`
- `frontend/src/components/roles/RolePresetCard.vue`
- `frontend/src/components/roles/RoleCardCreator.vue`
- `frontend/src/components/roles/PlaybookGalleryPane.vue`
- `frontend/src/components/roles/PlaybookCard.vue`
- `frontend/src/components/roles/PlaybookCreatorModal.vue`
- `frontend/src/components/roles/PlaybookLaunchModal.vue`

### 2. 任务板、定时任务、目标与审批中心（`tasks/` 全目录）
- `frontend/src/components/tasks/ApprovalCenterView.vue`
- `frontend/src/components/tasks/ApprovalEditModal.vue`
- `frontend/src/components/tasks/CreateTaskModal.vue`
- `frontend/src/components/tasks/DispatchPreviewPanel.vue`
- `frontend/src/components/tasks/TaskBoardPanel.vue`
- `frontend/src/components/tasks/TaskContractCard.vue`
- `frontend/src/components/tasks/TaskEventTimeline.vue`
- `frontend/src/components/tasks/ChannelSchedulePane.vue`
- `frontend/src/components/tasks/ScheduledJobsSection.vue`
- `frontend/src/components/tasks/NativeActivityGoalsPane.vue`
- `frontend/src/components/tasks/GoalSuggestionsPane.vue`
- `frontend/src/components/tasks/SoulProposalList.vue`

---

## 二、视觉统一要求

1. 清零上述 19 个文件中所有旧版 `#3370FF` / `#1F2329` / `#F7F8FA` / 彩色渐变边框（含 `TaskBoardPanel.vue` 残余 3 处）。
2. **`RoleGalleryView.vue` & `ApprovalCenterView.vue`**（独立主视图）：
   - 顶栏布局与 `OverviewView.vue` / `AgentDirectoryView.vue` 完全对齐（`h-14` 白底细边顶栏 + `bg-[#F7F7F8]` 内容画布 + `max-w-[1200px]` 居中留白）；
   - 卡片采用 `rounded-2xl bg-white border border-[#EAEAEF]`，移除旧版彩色图标底块与厚投影；
   - 手机端筛选条可横向滑动不换行挤爆布局。

---

## 三、深度功能打磨清单

### 1. 审批中心与外发改写体验（高频安全入口）
- **`ApprovalCenterView.vue` & `ApprovalEditModal.vue`**：
  - 清晰区分「待我处理」与「已处理历史」，待处理列表展示清晰摘要（发起 Agent、动作类型、目标对象、触发时间），严禁把整块原始元数据用裸 `JSON.stringify` 直接铺满卡片；
  - 批准 / 拒绝 / 修改后放行均加行级 loading 态防连点，操作失败时恢复按钮状态并展示原因；
  - 修改外发内容弹窗（`ApprovalEditModal`）保留原始正文对照，方便梦桑核对改动再放行。

### 2. 任务派发、契约与时间线
- **`CreateTaskModal.vue` & `DispatchPreviewPanel.vue`**：
  - 派任务表单支持模板/常用优先级快捷切换、截止/验收条件结构化展示，提交中禁用按钮防重复建单；
  - 派发预览明确指出目标 Agent 是否在线、是否存在低额度或未登录风险。
- **`TaskBoardPanel.vue` & `TaskContractCard.vue` & `TaskEventTimeline.vue`**：
  - 任务状态筛选器与计数同步；时间线长日志折叠显示（默认最多 3 行可点展开），避免单条长回执撑长整个右侧抽屉。

### 3. 定时任务、原生目标与灵魂提案
- **`ChannelSchedulePane.vue` & `ScheduledJobsSection.vue`**：
  - 为常见 Cron 表达式提供清晰中文可读解释（如「每天 09:00」「每 30 分钟」）与下次运行时间、上次运行状态（成功/失败原因展开）；
  - 启停开关与立即触发均带局部防抖，不刷新整页跳回顶部。
- **`NativeActivityGoalsPane.vue` & `GoalSuggestionsPane.vue` & `SoulProposalList.vue`**：
  - 目标卡片与建议卡片支持清晰展开详情，接受/忽略操作带乐观反馈与失败回滚；
  - 灵魂修改提案（`SoulProposalList`）以清晰增删对比（diff 样式，限高滚动）呈现变更内容，批准/拒绝有明确二次提示。

### 4. 角色库与剧本
- **`RoleGalleryView.vue` & `RolePresetCard.vue` & `PlaybookCard.vue`**：
  - 支持按角色分类与关键词组合筛选；一键应用到 Agent 后保持当前滚动位置与筛选词；
  - 剧本创建与启动弹窗参数校验完整（必填步骤/变量缺失时直接聚焦到缺项）。

---

## 四、验收标准

1. grep 确认 `roles/` 与 `tasks/` 全目录 `#3370FF` / `#1F2329` / `#F7F8FA` 命中数为 0。
2. 所有 `.vue ≤ 300` 行。
3. 新增/更新 Vitest 单测：覆盖审批单行防连点与失败恢复、Cron 可读解析/启停状态、角色筛选保活、灵魂提案 diff 渲染与操作回滚。
4. 运行 `npx vitest run`、`npm run build` 及 Playwright 390px / 1440px 深浅主题验证角色库与审批中心无溢出、无暗色泛白。
