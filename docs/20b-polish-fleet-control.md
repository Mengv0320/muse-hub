# 20b（P0 · 存量打磨）：全军团总控、防火墙、额度与连接器深度打磨

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 可与 `20a / 20c / 20d` 完全并行。

---

## 一、独占文件范围

### 1. 全军团总控抽屉与核心 Tab
- `frontend/src/components/agents/FleetControlDrawer.vue`
- `frontend/src/components/agents/FleetModelTab.vue`
- `frontend/src/components/agents/FleetReasoningCard.vue`
- `frontend/src/components/agents/FleetSecurityTab.vue`
- `frontend/src/components/agents/FleetSecurityAdvancedPane.vue`
- `frontend/src/components/agents/FleetNativeTabPane.vue`
- `frontend/src/components/agents/AgentNativeProfilePane.vue`
- `frontend/src/components/agents/AvatarIdentityCard.vue`
- `frontend/src/components/agents/AgentDeviceVoicePane.vue`
- `frontend/src/components/agents/ChannelsStatusMatrix.vue`
- `frontend/src/components/agents/DiagnosticsBundleButtons.vue`

### 2. 防火墙、连接器、额度、档案与云端会话弹窗
- `frontend/src/components/agents/FirewallRulesPane.vue`
- `frontend/src/components/agents/FirewallInventorySection.vue`
- `frontend/src/components/agents/FirewallProtocolSection.vue`
- `frontend/src/components/agents/FleetCustomConnectorsPane.vue`
- `frontend/src/components/agents/AgentQuotaCenter.vue`
- `frontend/src/components/agents/AgentQuotaDetail.vue`
- `frontend/src/components/agents/AgentInviteCenter.vue`
- `frontend/src/components/agents/AddAgentModal.vue`
- `frontend/src/components/agents/FleetProfileModal.vue`
- `frontend/src/components/agents/FleetMemoryModal.vue`
- `frontend/src/components/agents/HandshakePromptCard.vue`
- `frontend/src/components/agents/MuseDirectSessionSettings.vue`
- `frontend/src/components/agents/WorkspaceHistoryPane.vue`
- `frontend/src/components/agents/CloudSessionsModal.vue`
- `frontend/src/components/agents/CloudSessionsList.vue`

> 边界说明：本单**不修改**作品墙（`FleetGalleryModal` / `ArtifactsTabPane` / `GalleryLightboxModal` / `SpaceRunnerModal`）与邮箱（`FleetEmailInboxModal` / `FleetMailboxStatePanel` / `EmailSettings*`），它们归 `20d`。

---

## 二、视觉统一要求

1. 全部 26 个文件彻底迁移至「极简高级灰白」令牌，清零 `#3370FF` / `#1F2329` / `#F7F8FA` / 蓝紫渐变。
2. **`FleetControlDrawer.vue` 降噪**：
   - 顶部 Tab 栏改为极简下划线或单色分段胶囊（手机端支持横向平滑滚动且不遮挡文字）；
   - 消除子面板内部的「大卡套中卡套小灰框」三层嵌套，改用浅分割线 + 留白分区；
   - 保留现有 `skills.unsupported` 中性灰提示与底部具体异常项定位逻辑，不得回退。
3. **`AddAgentModal.vue` / `AgentQuotaCenter.vue` / `AgentInviteCenter.vue`**：简化表单卡片层级，数字指标统一 `tabular-nums`，按钮区固定底栏防止手机端长表单滑不到保存键。

---

## 三、深度功能打磨清单

### 1. 局部容错与慢请求隔离（防止单个子接口拖垮整屏）
- `FleetControlDrawer` 切 Tab 或刷新时，单个子分区失败（如某个连接器或设备节点超时）必须只在该分区内展示紧凑错误条与「单独重试」，不影响其他已加载分区。
- 检查全部含 `agentId` 的子组件（模型、推理、防火墙、连接器、档案、记忆、云端会话）：快速连续切换 Agent 时必须带请求序号防迟到覆盖，禁止把 A Agent 的加载结果渲染进 B Agent。

### 2. 未保存修改保护与生效态区分
- `FleetModelTab`、`FleetReasoningCard`、`FleetSecurityAdvancedPane`、`FirewallRulesPane`、`AgentNativeProfilePane`：
  - 明确区分「当前云端生效值」与「本地未保存改动」（出现脏标记与「还原」按钮）；
  - 保存成功后同步更新基准快照；保存失败保留用户输入并显示后端准确错误。
- `FirewallRulesPane` 增删域名/规则增加格式校验（拒绝空白/非法协议字符）与防重复添加；严禁任何处再次出现裸 `JSON.stringify` 大段倾倒。

### 3. 高频管理体验打磨
- **`AgentQuotaCenter.vue` & `AgentQuotaDetail.vue`**：清晰展示剩余百分比、加油包余额、重置时间；低额度（`< 20%`）醒目但克制标注；支持单机刷新与全军团批量刷新（不互相覆盖进度）。
- **`AddAgentModal.vue`**：Cookie 粘贴自动清洗首尾空白与换行、代理 URL 基本校验、接入失败保留已填表单方便直接改错重试；接入/更新直连 Cookie 时给出清晰的步骤引导。
- **`FleetMemoryModal.vue` & `WorkspaceHistoryPane.vue`**：跨军团记忆搜索支持关键词高亮、按 Agent 过滤、点击条目查看完整上下文且不丢失搜索词；Git 历史记录长 diff 限高可展开不卡页面。
- **`CloudSessionsModal.vue` & `CloudSessionsList.vue`**：搜索/过滤当前 Agent 的云端会话，清晰区分主会话与支线，重命名带内联确认与失败回滚。

---

## 四、验收标准

1. grep 确认本单全部 26 个文件内 `#3370FF` / `#1F2329` / `#F7F8FA` 命中数归零，且无新的大对象裸 `JSON.stringify` 渲染。
2. 所有修改文件 `.vue ≤ 300` 行（若 `FleetControlDrawer` 等接近上限，优先提炼纯展示小组件或 composable，严禁压缩可读性）。
3. 补强前端 Vitest 回归测试：覆盖切 Agent 竞态隔离、表单脏态还原、防火墙规则非法输入拦截、局部子分区失败不影响其余分区。
4. 运行 `npx vitest run`、`npm run build` 与 Playwright 390px / 1440px 深浅主题打开总控抽屉、额度中心、新增 Agent 弹窗截图验证。
