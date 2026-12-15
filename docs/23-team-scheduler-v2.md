# 23 · Team Scheduler v2 — 一键派单 / 跨频道队列 / 传递阻塞链

> 对 `docs/22-team-scheduler-v1.md` §7 的三条未实现项补齐。
> 仍然只做「建议 + 确认后的单步动作」，不自动 claim、不改派、不建新表。

## 1. 三处升级

1. **一键派单** — `POST /api/tasks/{task_id}/assign`，body `{"assignee_agent_id": 2}`。
   仅允许 `pending` 任务，走 `task_service.update_task` 的既有赋值与排队链路，
   写 `assigned` 事件并广播 `task.updated`。前端 `SchedulerInsightBar` 在确认后调用。
2. **跨频道队列** — `GET /api/tasks/scheduler-overview` 返回
   `{total_ready, total_blocked, channels[]}`，每个 channel 一行
   `{channel_id, channel_name, channel_type, counts, next_task, recommended_agent_id, hint}`；
   按 ready→blocked→id 排序。`SchedulerOverviewPanel` 显示在「任务」Tab 顶部。
3. **传递阻塞链** — `SchedulerTaskBriefOut.blocked_by[]`（`id/title/status/depth`），
   `depth=1` 是直接依赖，`depth=2` 是上游的上游；遇到 done 或环即停止。

## 2. 接口示例

```http
GET /api/tasks/scheduler-overview
200 {"data":{"total_ready":2,"total_blocked":1,"channels":[{"channel_id":1,
     "channel_name":"发布冲刺","channel_type":"group","counts":{"ready":2,"blocked":1},
     "next_task":{...},"recommended_agent_id":3,"hint":"..."}]}}

POST /api/tasks/7/assign
{"assignee_agent_id": 2}
200 {"data":{"id":7,"assignee_agent_id":2,"agent_runs":[...],"events":[...]}}
409 {"detail":"只有待派任务可以一键派单"}
```

## 3. 文件

- `backend/app/services/team_scheduler_service.py`：`_blocked_chain()`；`build_scheduler_overview()`
- `backend/app/schemas/task.py`：`TaskAssignRequest`、`SchedulerBlockerOut`、`SchedulerChannelSummaryOut`、`SchedulerOverviewOut`
- `backend/app/routes/tasks.py`：`GET /api/tasks/scheduler-overview`、`POST /api/tasks/{task_id}/assign`
- `frontend/src/components/tasks/SchedulerOverviewPanel.vue`
- `frontend/src/components/tasks/SchedulerInsightBar.vue`：一键派单按钮
- `backend/tests/test_v21_team_scheduler.py`：+4 个 v2 测试
- `frontend/src/components/tasks/__tests__/SchedulerInsightBar.spec.ts`（+2）、`SchedulerOverviewPanel.spec.ts`（新）

## 4. 边界

- 一键派单要 `window.confirm` 二次确认；不自动派单。
- 跨频道总览是只读快照，20 秒手动刷新；不跨频道写操作。
- 依赖链只跟随 `depends_on_task_id` 单链；不解析别的 DAG 语义。
