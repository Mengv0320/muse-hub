# E · P1 | 作品墙、Space 与军团邮箱

先读 [总单](19-polish-dispatch.md)。独占 `frontend/src/components/agents/` 中 `FleetGalleryModal.vue`、`GalleryLightboxModal.vue`、`ArtifactsTabPane.vue`、`SpaceRunnerModal.vue`、`FleetEmailInboxModal.vue`、`EmailSettingsDrawer.vue`、`EmailSettingsForm.vue`、`FleetMailboxStatePanel.vue`。

## E1 作品与 Space

- 用至少 25 条混合样本，含两台 Agent、同名文件、失效封面和长标题。固定缩略图比例，图片迟到不推动列表。操作菜单触控可达，预览与删除区域分离。
- 筛选某台 Agent 的图片 → 第二页 → 预览 → 上一张 → 关闭。保留筛选、页码和位置。模拟删除页尾、最后一项、失败、筛选中刷新；始终按 Agent + 路径定位，不使用旧数组索引发操作。
- Space 卡直接运行带入当前 Agent 与 slug，旁注、预览、调试互不覆盖。旁注尚未加载或读取失败不可用空值覆盖原文；切换目标后旧请求不得写入新卡片。
- 保持 `sandbox="allow-scripts allow-forms"` 与既有 CSP，不添加 `allow-same-origin`。不新增批量删除、发布或分享流程。

## E2 邮箱

- 手机从列表进入正文再返回，保留 Agent、筛选、滚动和当前线程。超长标题、地址、正文链接和附件名称不得撑开页面。正文不可加载时仍可退出。
- 使用模拟响应分别验证：403 `email_not_enabled`、404 `emailMailboxNotFound`、已建箱、其他错误；不能把建议地址当作已建箱。收件列表和所有者列表覆盖 `data` 包装。
- 输入前缀 A→B，B 先返回，A 后返回；再测试换账号后相同前缀。旧成功、旧失败和旧 finally 均不得污染新状态。设置保存防连点、失败保留编辑，附件下载失败只提示一次。

## 验收

先跑 `npx vitest run FleetGalleryModal`，补邮箱乱序与旁注失败回归。提交手机列表→详情→返回录屏、空态对比、模拟网络断言。禁用真实邮件发送、真实建箱、删除、发布与转发。
