# D · P1 | 总控、角色与工作区文件

先读 [总单](19-polish-dispatch.md)。独占 `frontend/src/components/` 下的：

- `agents/FleetControlDrawer.vue`、`agents/FleetNativeTabPane.vue`、`agents/AgentNativeProfilePane.vue`、`agents/FleetSecurityAdvancedPane.vue`。
- `roles/RoleGalleryView.vue`、`vm/WorkspaceFilesModal.vue`、`vm/SoulToolsBar.vue`、`vm/VmFilesBrowserPane.vue`、`vm/VmFilePreviewModal.vue`。
- 后端独占范围：`backend/app/services/muse_direct/fleet_control.py` 内的 `get_egress_overview`（仅限安全审计权限摘要与审批历史归一化/条数截断，不得修改同文件中的邮件、模型、连接器或 Space 方法）及对应单测 `backend/tests/test_v15_fleet_control.py`。

## D1 总控

1. **【P0】修复「安全审计」Tab 裸打全量 JSON 导致卡死**：
   - 现状：`get_egress_overview` 原样返回整棵 `egress.permissions` 与无上限 `egress.approval.history`，`FleetControlDrawer.vue` 的 `security` Tab 直接对两者执行 `JSON.stringify` + `break-all` 全量渲染，且与下方 `FleetSecurityAdvancedPane` 重复。
   - 后端：`get_egress_overview` 将 `permissions` 提炼为精简摘要（开关/计数等标量，不裸传深层大对象），将 `history` 归一化为结构化摘要字段（时间、类型/动作、目标、决定、简短说明）并截断至最近 20 条，保持既有错误降级键兼容。
   - 前端：`FleetControlDrawer.vue` 移除 `security` Tab 中裸打原始 JSON 的「当前权限」块（由 `FleetSecurityAdvancedPane` 承接），将「审批历史」改为结构化列表 + 分页/展开上限，禁止把未知大对象直接 `JSON.stringify` 渲染到 DOM。
2. 用两个 Agent，A 模型和连接器响应延迟，B 正常。首次打开仅加载一次；切换立即清掉 A 的临时选择、失败提示和确认状态。旧请求不能填回 B 或结束 B 的加载。
3. 在已有 Tab 内收拢重复标题和说明。当前 Agent、已生效值、待保存值清晰区分。模型名称很长时不挤掉保存；局部接口失败只影响对应区域，其他区域可操作。
4. 加载失败不能外观上等同“已关闭”或空列表。明确区分未登录、账号无此能力、未配置、网络错误；只展示能证实的原因。
5. 切换角色检查语气字段、空值回退、长中文标签；保存失败保留输入。不得修改原有确认、权限或默认策略。

## D2 文件

1. 手机端沿用现有列表、预览、编辑入口，一次突出一个操作区。返回目录后保留位置；长路径、代码、图片、空文件和无法预览的二进制分别展示。
2. 连续切换文件时只呈现最后选择。缓存至少按 Agent 和路径区分；切文件不重复拉整套灵魂文件。切换前保护未保存输入；失败不显示“已同步”。
3. 大文件和导出沿用已有下载流，不把 HTML 当可信文档执行。预览关闭释放对象 URL。禁止绕过 Noise 直连。

## 验收

给出 A/B 乱序与文件 X/Y 乱序的组件测试、超大 `permissions` / 100 条 `history` 样本下「安全审计」无原始 JSON 倾倒与卡顿的回归测试、打开和切换请求计数、保存失败前后内容对比。只用本地样本，不修改生产 Agent 人设、模型或工作区。
