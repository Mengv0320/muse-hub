# Team Scheduler v1

> 把「现在该谁、做哪张任务单」从聊天里的即兴判断，变成一条可解释的只读建议。

## 1. 这一版解决什么

群聊已经能派任务：`POST /api/tasks/dispatch-preview` 会按技能、就绪度、队列和额度给成员打分。
但看板上回答不了三个问题：

1. 哪些任务已经 ready，哪些还被依赖卡住？
2. 如果不指定人，下一手最该派给谁？
3. 为什么推荐他，而不是另外两个队友？

Team Scheduler v1 在**不改写任何任务状态**的前提下回答这三个问题。
它就是一张「下一步行动建议卡」，不是自动派单器。

## 2. 数据结构

`GET /api/tasks/scheduler-plan?channel_id=<id>` 返回：

- `counts`：`pending / running / waiting_human / done / failed / cancelled`，外加派生桶 `ready`、`blocked`。
- `next_task`：`ready` 队列首位。排序规则是 priority 优先（urgent > high > normal > low），再按任务 id 升序。
- `ready` / `blocked`：所有 pending 任务的两分法。`depends_on_task_id` 尚未 done → blocked。
- `recommended_agent_id` / `candidates`：复用 `dispatch_service.preview_dispatch()` 的候选评分，不自造第二套评分。
- `hint`：一句自然语言，可直接显示在卡片上。

`blocked` 的判定只看**直接依赖**：`depends_on_task_id` 存在且不在 `done` 集合中。
只有 `pending` 的任务参与 ready/blocked，`running` / `waiting_human` 属于正在处理。

## 3. 评分来自哪里

`backend/app/services/dispatch_service.py` 已经是唯一事实来源：

- readiness：`idle 22 / thinking 15 / working 6 / waiting_human 3 / discussing 8`
- 技能匹配：命中 `required_tags` 得固定加分
- 队列惩罚、Muse 额度状态与额度百分比
- 平手时按分数与 id 稳定排序

`team_scheduler_service.build_scheduler_plan()` 只做**分组 + 排序 + 复用 preview**，
任何分数调整都应该改 `dispatch_service`，不要在调度服务里复制粘贴。

## 4. 接口示例

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://127.0.0.1:8910/api/tasks/scheduler-plan?channel_id=1"
```

```json
{
  "data": {
    "channel_id": 1,
    "counts": {"pending": 2, "running": 1, "ready": 1, "blocked": 1},
    "next_task": {"id": 7, "title": "端到端回归", "priority": "high", "required_tags": ["testing"]},
    "ready": [],
    "blocked": [],
    "recommended_agent_id": 2,
    "candidates": [],
    "hint": "下一手 #7「端到端回归」建议 @nova（88 分）"
  }
}
```

## 5. 前端落点

- 组件：`frontend/src/components/tasks/SchedulerInsightBar.vue`
- 位置：右侧「任务」Tab 的 `TaskBoardPanel` 顶部，频道 id 由 `RightDrawer.vue` 传入
- 行为：加载一次；切换频道重拉；失败降级为「调度建议暂时不可用」，不阻塞任务看板

## 6. 边界（v1 没做什么）

- 不写数据库、不发消息、不创建 AgentRun —— 纯读。
- 不自动改派、不自动 claim 任务；`assignee_agent_id` 已设置时只展示「已指定负责人」。
- 不新增表；不新增权限点，沿用任务接口的登录态。
- 不替代 `dispatch-preview`：创建任务弹窗仍可预览并手动选人。

## 7. 下一步（未实现）

- 把「下一个该谁」升级为按钮：一键 `POST /api/tasks/{id}/assign`（仍需确认）。
- 跨频道排程队列视图（当前只按单个 channel 计算）。
- 把 `blocked` 扩充为传递依赖的图嵌套（v1 只看直接依赖）。
