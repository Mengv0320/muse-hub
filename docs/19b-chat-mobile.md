# B · P0 | 聊天阅读与输入

先读 [总单](19-polish-dispatch.md)。目录 `frontend/src/components/chat/`。独占 `ChatStage.vue`、`ChatScrollControls.vue`、`LiveProgressBar.vue`、`MessageActionBar.vue`、`MessageAttachmentGrid.vue`、`ChatComposer.vue`、`ComposerToolbar.vue`、`VoiceDictationButton.vue`。气泡外壳先记录问题，不与 A 抢文件。

## 优先按用户动作验收

1. 打开群聊 → 查看长回复。用连续 200 字符 URL、代码块、宽表格、4 个附件混排。仅代码和表格局部横滚，页面不横移；复制、引用、重试等已有操作不依赖鼠标悬停。手机端不常驻两排操作按钮。
2. 在底部接收流式回复 → 手动上滑阅读 → 加载旧消息 → 返回最新。上滑后新字、图片加载、进度切换都不抢滚动位置；插入旧消息后首个可见消息及屏内位置保持；最终消息不与临时进度重复。
3. 320px 群聊上检查加号、附件、@、模板、听写、发送。键盘弹起时看得到输入光标和发送键；取消录音不遮挡正文。长文件名截断但可辨认，附件移除不误发。
4. A 上传文件时切换 B，B 仍可独立发送；返回 A 保留附件。A 正在录音切 B 应释放麦克风；A 已上传转写切 B 应追加到 A 最新草稿，不覆盖后续文字、不抢 B 焦点，不自动发送。保留非直连频道无麦克风的行为。
5. 中文输入法选词回车不提交；手机回车换行；桌面 Enter 发送、Shift+Enter 换行；粘贴纯文本与带图片内容分别验收。失败后不得清空未成功发送的草稿。

## 交付证据

- 以滚动前后首条可见消息 ID、位置差、页面 `scrollWidth/clientWidth` 验证，而不是只看截图。附手机群聊键盘前后、长回复两组对比图。
- 先跑 `npx vitest run VoiceDictationButton MessageBubbleTts`，新增聊天舞台或输入组件回归。用延迟响应测试相同 Agent 的两个频道。
- 与 C 约定：B 管聊天列表和输入框，C 管外层高度、安全区及抽屉。不得两层同时补偿键盘高度。
