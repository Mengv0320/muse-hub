# 20d（P1 · 存量打磨）：VM 远控、文件管理、作品墙、Spaces 与军团邮箱深度打磨

> 配套总纲：`docs/20-deep-polish-and-reverse-plan.md` · 可与 `20a / 20b / 20c` 完全并行。

---

## 一、独占文件范围

### 1. VM 远程桌面与云端登录（`vm/` 全目录 + 预览墙）
- `frontend/src/components/vm/VmScreenModal.vue`
- `frontend/src/components/vm/VmHeaderBar.vue`
- `frontend/src/components/vm/VmMobileToolbar.vue`
- `frontend/src/components/vm/VmSideChatPane.vue`
- `frontend/src/components/vm/CloudLoginModal.vue`
- `frontend/src/components/vm/WorkspaceFilesModal.vue`
- `frontend/src/components/vm/VmFilesBrowserPane.vue`
- `frontend/src/components/vm/VmFilePreviewModal.vue`
- `frontend/src/components/vm/SoulToolsBar.vue`
- `frontend/src/components/overview/VmPreviewWall.vue`（清零残余 2 处 `#3370FF`）

### 2. 作品墙、Spaces 与军团邮箱
- `frontend/src/components/agents/FleetGalleryModal.vue`
- `frontend/src/components/agents/ArtifactsTabPane.vue`
- `frontend/src/components/agents/GalleryLightboxModal.vue`
- `frontend/src/components/agents/SpaceRunnerModal.vue`
- `frontend/src/components/agents/FleetEmailInboxModal.vue`
- `frontend/src/components/agents/FleetMailboxStatePanel.vue`
- `frontend/src/components/agents/EmailSettingsDrawer.vue`
- `frontend/src/components/agents/EmailSettingsForm.vue`

---

## 二、视觉统一要求

1. 清零上述 18 个文件中全部 `#3370FF` / `#1F2329` / `#F7F8FA` / 渐变蓝；统一采用「极简高级灰白」令牌与暗色无漏白规范。
2. **VM 舞台专业感**：`VmScreenModal.vue` 画布区保持深炭黑无干扰底色，顶栏（`VmHeaderBar`）与手机底栏（`VmMobileToolbar`）改为极简半透明磨砂按钮，不再出现刺眼高饱和色块。
3. **邮箱与作品墙阅读感**：去掉多余外框与彩色徽章，把视觉重心让给图片缩略图、Space 渲染内容与邮件正文排版。

---

## 三、深度功能打磨清单

### 1. VM 远控与手机端操作打磨
- **`VmScreenModal.vue` & `VmHeaderBar.vue` & `VmMobileToolbar.vue`**：
  - 接管/交还状态指示一目了然，手机端工具栏按键全部 `≥ 40px` 且按频率分组（虚拟键/粘贴剪贴板/横屏全屏/旁注聊天）；
  - 休眠、断线、鉴权失效三类状态文案清晰，均提供一键重连或跳转去更新登录态，保留 `useVmScreenSession` 双重切机隔离，不得回退；
  - `VmSideChatPane.vue` 在窄屏改为顺滑抽屉层，不挤压远控画布到不可操作。

### 2. 工作区文件管理与灵魂编辑
- **`WorkspaceFilesModal.vue` & `VmFilesBrowserPane.vue` & `VmFilePreviewModal.vue` & `SoulToolsBar.vue`**：
  - 面包屑支持深层长路径自动中间省略 + 点击直达上级目录；
  - 文件列表增加按文件名快速过滤、大小与修改时间等宽对齐；
  - 预览弹窗对超大文本/二进制文件给出安全截断提示与直接下载按钮，防止大文件卡死浏览器；
  - 灵魂文件编辑保持未保存保护（切换文件或关闭前提示），保存成功给出克制状态反馈。

### 3. 作品墙与 Space 交互
- **`FleetGalleryModal.vue` & `ArtifactsTabPane.vue` & `GalleryLightboxModal.vue` & `SpaceRunnerModal.vue`**：
  - 缩略图统一纵横比骨架占位，图片加载失败有清晰降级卡片；
  - Lightbox 支持键盘左右切换、`Esc` 关闭、移动端顶部/底部工具栏不遮挡画面；删除项后平滑衔接下一项或回到空态；
  - `SpaceRunnerModal.vue` 当前刚好 300 行，**严禁超 300 行**（如需优化可拆出子组件）；调试日志区统一限高与一键复制，旁注读取失败绝不覆盖已有编辑。

### 4. 军团邮箱体验
- **`FleetEmailInboxModal.vue` & `FleetMailboxStatePanel.vue` & `EmailSettingsDrawer.vue` & `EmailSettingsForm.vue`**：
  - 清晰保持邮箱三态（`enabled` / `missing` / `unavailable`）及加载失败态，视觉更简洁克制；
  - 邮件列表区分发件人、主题、时间与摘要，长地址/长标题不撑破手机宽度；正文支持安全滚动与附件名完整展示/下载；
  - 保留前缀可用性检查去抖与乱序保护，保存失败保留表单输入。

---

## 四、验收标准

1. grep 确认本单全部 18 个文件 `#3370FF` / `#1F2329` / `#F7F8FA` 命中数为 0。
2. 所有 `.vue ≤ 300` 行（重点盯紧 `SpaceRunnerModal.vue` 与 `WorkspaceFilesModal.vue`）。
3. 补强前端 Vitest 测试：覆盖文件长路径面包屑/大文件截断兜底、VM 断线重连态、作品墙破图占位与键盘切图、邮箱长标题不溢出与失败保值。
4. 运行 `npx vitest run`、`npm run build` 及 Playwright 390px / 1440px 深浅主题验证 VM 弹窗、工作区文件、作品墙与邮箱。
