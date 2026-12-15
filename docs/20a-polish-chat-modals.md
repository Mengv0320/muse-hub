# 20a（P0 · 存量打磨）：聊天辅件、移动端 40px 触控与全局高频弹窗

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 可与 `20b / 20c / 20d` 完全并行。

---

## 一、独占文件范围

### 1. 聊天辅件与触控收口
- `frontend/src/components/chat/MessageAttachmentGrid.vue`
- `frontend/src/components/chat/LiveProgressBar.vue`
- `frontend/src/components/chat/ChatHeaderMenu.vue`
- `frontend/src/components/chat/ChatSearchBar.vue`
- `frontend/src/components/chat/ChatScrollControls.vue`
- `frontend/src/components/chat/ComposerAttachmentStrip.vue`
- `frontend/src/components/chat/ComposerToolSheet.vue`
- `frontend/src/components/chat/ChatStage.vue`
- `frontend/src/components/chat/ChatHeader.vue`（仅限手机端触控区从 36px 提升到 `≥ 40px`）
- `frontend/src/components/chat/MessageActionBar.vue`（仅限手机端触控区热区补足，保持视觉紧凑）

### 2. 全局弹窗、频道安全与提示栈
- `frontend/src/components/layout/CommandPalette.vue`
- `frontend/src/components/layout/MobileMoreSheet.vue`
- `frontend/src/components/shared/ToastStack.vue`
- `frontend/src/components/shared/YoloNoticePill.vue`
- `frontend/src/components/settings/SettingsModal.vue`
- `frontend/src/components/settings/SettingsSecurityTab.vue`
- `frontend/src/components/settings/SettingsWebhookTab.vue`
- `frontend/src/components/channels/CreateChannelModal.vue`
- `frontend/src/components/channels/SecretDispatchModal.vue`
- `frontend/src/components/channels/ChannelFilesPane.vue`
- `frontend/src/components/channels/ChannelMemoryPane.vue`
- `frontend/src/components/channels/MemoryBurnBox.vue`

---

## 二、视觉统一要求（清零旧版样式）

1. 将上述全部文件中的 `#3370FF` / `#1F2329` / `#F7F8FA` / `from-[#3370FF]` 迁移至极简高级灰白令牌：
   - 弹窗外壳统一 `rounded-2xl bg-white border border-[#EAEAEF] shadow-[0_20px_50px_rgba(0,0,0,0.12)]`（手机端统一底部抽屉圆角 `rounded-t-2xl` + `safe-bottom`）。
   - 主提交按钮统一炭黑 `bg-[#18181B] hover:bg-[#27272A] text-white rounded-xl`，次操作统一 `bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113]`。
   - 去掉不必要的彩色大块 Header 横幅与多层嵌套灰框。
2. 逐项检查暗色模式：严禁在暗色模式下出现白色浮层、亮蓝徽章或低对比度文字（需要新增全局暗色类映射时，在交付说明列出类名交由集成人合入 `style.css`）。

---

## 三、深度功能打磨清单

### 1. 移动端 40px 触控闭环（对应 `tools/ui_polish_check.py` 实测项）
- `ChatHeader.vue` 窄屏下返回、看 VM、右侧抽屉、菜单按钮当前为 `w-9 h-9`（36×36px），统一调整为 `min-w-[40px] min-h-[40px]`（桌面端保持 `sm:w-8 sm:h-8` 紧凑比例），同时确保 320px 宽度不挤出频道标题与 0px 横向溢出。
- `MessageActionBar.vue` 移动端「···」操作触发器与弹出菜单项热区 `≥ 40px`（可通过透明内边距扩大点击区而不拉高气泡行距）。

### 2. 聊天辅件交互打磨
- **`MessageAttachmentGrid.vue`**：图片加载失败展示清晰占位与「重试/下载」动作；非图片文件显示清晰文件类型、大小与一键下载；多图排列规整，避免单张超长图撑爆视口。
- **`LiveProgressBar.vue`**：精简流式思考/工具调用进度条视觉噪音，支持点击展开/折叠当前运行工具步骤；停止按钮有明确防重复点击态（停止中 disabled）。
- **`ChatSearchBar.vue`**：支持输入防抖、回车跳转下一条、显示 `当前第 X / 共 Y 条` 计数、无结果明确空态、按 `Esc` 立即关闭并归还焦点。
- **`ComposerAttachmentStrip.vue` & `ComposerToolSheet.vue`**：上传中显示进度或加载态、失败附件支持单条重试或移除；手机端 `+` 工具抽屉按钮大热区且关闭后焦点流畅。

### 3. 全局高频弹窗打磨
- **`CommandPalette.vue`**：支持上下键循环选中、回车执行、`Esc` 关闭、自动滚动选中项进视口；分组标题极简克制，支持拼音/关键词空态提示。
- **`SettingsModal.vue`（安全 + Webhook）**：表单字段实时校验（Webhook URL 格式、密码长度），保存失败保留用户输入并精准指出错误字段；测试 Webhook 按钮给出明确延迟/状态码反馈。
- **`CreateChannelModal.vue` & `SecretDispatchModal.vue`**：创建群聊支持成员快速全选/清空、重复名提示；密文投递清晰区分「单次阅后即焚」提示与目标 Agent 选择校验。
- **`ChannelMemoryPane.vue` & `MemoryBurnBox.vue` & `ChannelFilesPane.vue`**：三层记忆卡片去重阴影与嵌套边框，长摘要支持折叠展开；记忆焚毁操作保留二次确认与明确不可逆文案。

---

## 四、验收标准

1. grep 确认本单全部 22 个文件内 `#3370FF` / `#1F2329` / `#F7F8FA` / `from-[#3370FF]` 命中数归零。
2. 所有修改文件 `.vue ≤ 300` 行。
3. 新增或补强 Vitest 单测：覆盖 `ChatSearchBar` 跳转/关闭、`CommandPalette` 键盘导航、`SettingsModal` 校验与失败保值、`MessageAttachmentGrid` 破图兜底。
4. 运行 `npx vitest run`、`npm run build`、`tools/ui_lazy_check.py`、`tools/ui_polish_check.py`，在 320/375/390/768/1440px 与深浅双主题下核验 0px 溢出且聊天页移动 `<40px` 告警显著收口。
