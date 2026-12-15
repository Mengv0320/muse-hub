# F · P1 | 集成、公共样式和验收

先读 [总单](19-polish-dispatch.md)。只由集成人改 `frontend/src/views/WorkspaceView.vue`、`frontend/src/style.css`、`frontend/src/components/shared/ToastStack.vue` 和必要的共享接线。任务审批、实时订阅以回归为主，不另做一套状态系统。

## 集成动作

1. 先用当前完整工作区做同尺寸截图和请求基线。按 A → B → C → D → E 顺序集成，每次核对入口与事件参数，不用旧文件整份覆盖。
2. 统一已有按钮、弹层、焦点、空态、失败提示的间距和深浅色。优先复用已有变量；不引入新组件库，不以全局 `overflow:hidden` 掩盖溢出。同一失败只由一处提示，有上下文优先行内。
3. 验证快捷键、首次弹窗按需加载和关闭后资源回收。9 个低频弹窗首屏不应预取；Ctrl/Cmd+K 只触发一次，关闭后再开可用。不要调高打包告警阈值。
4. 审批中心模拟仅保存、放行、部分失败、已处理、连点。核对卡片状态、待处理数、任务恢复和实际调用次数。不要用前端临时标签替代持久状态。
5. 模拟两个 Agent 多主题订阅、429、断网和快速切换；连续关闭 10 次后配额可用。无消费者时无残留重试和定时器；指示灯状态与实际列表刷新分开记录。

## 执行清单（仓库根目录，Git Bash）

```bash
git status --short
git diff --check
(cd backend && .venv/Scripts/pytest.exe -q -o addopts=)
(cd frontend && npx vitest run && npm run build)
cat VERSION
```

另开终端 `(cd frontend && npx vite preview --port 4173 --strictPort)`，就绪后从根目录运行 `python tools/ui_lazy_check.py`。该脚本用替身 API，只证明资源请求时机。检查完成关闭本次预览，不终止别人的进程。

| 场景 | 证据 | 阻断条件 |
|---|---|---|
| 手机群聊、长回复 | 屏宽、焦点、可见按钮、滚动位置 | 发送被遮挡、跨频道写入 |
| 审批、VM、总控 | A/B 乱序、操作对象、请求次数 | 错对象、重复上游决定 |
| 朗读、听写 | 合成状态、音频格式、播放结果、取消后行为 | 假成功或无从定位 |
| 作品、邮件、文件 | 筛选后返回、读取失败、草稿 | 误删、丢编辑、串账号 |
| 真实设备 | 手机型号、浏览器、HTTPS、横竖屏 | 没有实测则明确待验 |

最终按“已复现 → 已修 → 自动化 → 浏览器 → 真机 → 未验”列证据。报告根版本、Vue 行数、Python AST 函数长度及构建警告；本轮不提交、不部署。
