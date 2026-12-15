# 25 角色卡 × 协作剧本闭环

## 缺口

- 剧本步骤要求角色标识（`required_tags`，dispatch 同时匹配 `agent.role` 与 `agent.capabilities`），
  但角色卡片只用 `agent.role === preset.role` 统计「成员在用」，两套判断不一致。
- 剧本卡片没有「角色是否齐备」的反馈；启动弹窗不知道所选频道缺哪个角色，也没有去角色库的入口。
- 新建剧本的步骤角色只能从 `WORKFLOW_ROLES` 选，自定义角色卡里的 `role` 写不进 `required_tags`。

## 改动

- 新增 `frontend/src/components/roles/rolePlaybookCoverage.ts`：
  `normalizeRoleTag` / `agentRoleTags` / `agentCanTakeStep` / `stepCandidateCount` / `playbookCoverage`，
  按 dispatch 的规则（去小写、中文与字母数字之间连字符、role ∪ capabilities）计算步骤覆盖。
- `PlaybookCard` 显示「角色齐备」或「缺 xxx」。
- `PlaybookLaunchModal` 按所选频道成员（`ChannelOut.members`）计算覆盖：缺失时显示警告和
  「去角色库补角色」按钮，发出 `openRoles(tag)`；每步显示「N 人可接」。
- `PlaybookGalleryPane` 把 `agents`、`roleOptions` 传给卡片/弹窗/创建器，并把 `openRoles` 冒泡；
  顶部显示 `角色就绪 ready/total`。
- `RoleGalleryView` 把全部角色（含自定义角色卡）的 `role` 作为 `roleOptions` 传给创建器，
  `openRoles(tag)` 时切回角色页并按该 `role` 筛选。
- `PlaybookCreatorModal` 的步骤角色下拉改为 `WORKFLOW_ROLES + 自定义 role`（去重）。
- `RolePresetCard` 的「成员在用」改用 `agentRoleTags`，与 dispatch 一致。

## 验证

- `frontend/src/components/roles/__tests__/rolePlaybookCoverage.spec.ts`：归一化、AND 标签匹配、覆盖统计。
- `frontend/src/components/roles/__tests__/rolePlaybookLoop.spec.ts`：卡片就绪态、启动弹窗缺角色 + 跳转。
- `npx vitest run`、`npm run build` 全绿；Vue 文件均 ≤ 300 行，函数 ≤ 50 行。
