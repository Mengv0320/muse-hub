# Team Collaboration v3：验收后的交接释放

## 问题

`bridge_service.complete_task` 在人工验收模式下会把负责人设为 `waiting_human`，并保留
`current_task_id`。但 `review_task` 的 approve / reject 以及 `_transition_task` 的
`waiting_human -> cancelled/failed` 都只关闭 `AgentRun`，不释放 Agent。

`muse_direct_runtime/helpers._direct_agents` 只会挑 `idle` / `thinking` 的 agent，因此被打回
重新排队的 run 永远无人领取。此前只能手工 SQL 把 agent 置回 idle 才能恢复。

## 修复

- 新增 `task_service._release_review_assignee(db, task_id, agent_id)`：仅当
  `status == "waiting_human"` 且 `current_task_id == task_id` 时，将其置回 `idle` 并清空
  `current_task_id` / `current_step` / `progress`。
- 在 `review_task` 的 approve、`_reject_review` 的 reject、`_transition_task` 的
  `waiting_human` 终态分支调用；reject 时按打回前的 assignee 释放（换人时也不漏旧人）。
- `GET /api/tasks/scheduler-overview` 新增 `total_waiting_review`，跨频道队列同时显示待验收数。

## 回归

`backend/tests/test_v22_review_handoff.py` 覆盖 approve / reject / cancel 的释放、
无关 agent 不受影响、以及 overview 的 `total_waiting_review`。
