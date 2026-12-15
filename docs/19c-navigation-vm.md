# C · P0 | 移动导航、抽屉与 VM 画面

先读 [总单](19-polish-dispatch.md)。独占 `frontend/src/components/layout/` 下的 `MobileBottomNav.vue`、`MobileMoreSheet.vue`、`SessionListPane.vue`、`RightDrawer.vue`，以及 `frontend/src/components/vm/` 下的 `VmScreenModal.vue`、`VmHeaderBar.vue`、`VmMobileToolbar.vue`、`VmSideChatPane.vue`。外层导航接线由 F 统一处理。

## 导航与弹层

- 会话列表滑到中间 → 进入聊天 → 打开更多/右抽屉 → 关闭 → 返回列表。每次返回只退一层，保持列表位置和原频道。遮罩点击不穿透；无弹层时不拦系统正常返回。
- 输入框聚焦、键盘弹起、横竖屏切换、收起键盘后检查底栏、安全区和滚动锁。不要把底部工具栏留在屏幕中间；软键盘与桌面窄窗分开测试。
- 移动更多入口沿用现有排序和名称。长账号名、离线标记、未读数一起出现时，主操作仍可见。关闭还原焦点，Escape 只关闭最上层。

## VM 画面

- 竖屏、横屏、全屏退出时画面保持比例，接管/交还保留文字；工具栏和旁聊不能永久盖住远端操作区。不要改变远端输入权限或自动接管。
- 逐条核对连接、状态轮询、唤醒、接管、交还、关闭的请求身份。模拟 A 慢响应 → 切 B → A 返回；再模拟 A → B → A。旧响应不能改变新画面、Toast 或 loading。
- 休眠提示只依据明确状态；普通 502、连接超时、账号失效分别走既有错误界面。点击一次重试不能留下多组轮询；关闭后不继续唤醒。

## 验收

先跑 `npx vitest run VmScreenModal`。用延迟替身覆盖轮询、切机、关闭，附 375×812 与 812×375 截图，记录滚动锁与焦点恢复。真实手机软键盘和 VM 触控映射需单列，浏览器缩放不能代替真机。
