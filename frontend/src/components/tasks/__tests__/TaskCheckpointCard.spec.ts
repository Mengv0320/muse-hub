import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import TaskCheckpointCard from '@/components/tasks/TaskCheckpointCard.vue'
import type { TaskOut } from '@/types/tasks'

const task: TaskOut = {
  id: 1,
  channel_id: 1,
  parent_task_id: null,
  depends_on_task_id: null,
  title: 'demo',
  instruction: 'demo',
  expected_output: null,
  acceptance_criteria: [],
  required_tags: [],
  assignee_agent_id: null,
  status: 'pending',
  priority: 'normal',
  progress: 0,
  current_step: null,
  result_summary: null,
  error_detail: null,
  lease_expires_at: null,
  review_mode: 'auto',
  review_note: null,
  artifacts: [],
  created_by: 'admin',
  created_at: '',
  updated_at: '',
}

describe('TaskCheckpointCard', () => {
  it('展示检查点摘要、尝试次数与保存时间', () => {
    const wrapper = mount(TaskCheckpointCard, {
      props: {
        task: {
          ...task,
          checkpoint: { summary: '已完成步骤 2，下一步跑单测', saved_at: '2026-12-15T12:00:00' },
          attempt_count: 2,
        },
      },
    })
    expect(wrapper.text()).toContain('上次执行检查点')
    expect(wrapper.text()).toContain('已完成步骤 2，下一步跑单测')
    expect(wrapper.text()).toContain('第 2 次尝试')
    expect(wrapper.text()).toContain('2026')
  })

  it('没有检查点时什么都不渲染', () => {
    const wrapper = mount(TaskCheckpointCard, { props: { task } })
    expect(wrapper.find('[data-testid="task-checkpoint"]').exists()).toBe(false)
  })
})
