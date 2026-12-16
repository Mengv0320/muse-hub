import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SchedulerInsightBar from '@/components/tasks/SchedulerInsightBar.vue'
import { confirmState, resolveConfirm } from '@/composables/useConfirm'

const schedulerPlan = vi.fn()
const assignTask = vi.fn()

vi.mock('@/api/tasks', () => ({
  taskApi: {
    schedulerPlan: (...args: unknown[]) => schedulerPlan(...args),
    assign: (...args: unknown[]) => assignTask(...args),
  },
}))

const plan = {
  channel_id: 1,
  counts: { pending: 2, running: 1, ready: 1, blocked: 1 },
  next_task: { id: 7, title: '端到端回归', priority: 'high', required_tags: ['testing'], assignee_agent_id: null, depends_on_task_id: null },
  ready: [],
  blocked: [],
  recommended_agent_id: 2,
  candidates: [],
  hint: '下一手 #7「端到端回归」建议 @nova（88 分）',
}

describe('SchedulerInsightBar', () => {
  beforeEach(() => {
    schedulerPlan.mockReset()
    assignTask.mockReset()
  })

  it('加载并展示调度建议与三档数量', async () => {
    schedulerPlan.mockResolvedValueOnce(plan)
    const wrapper = mount(SchedulerInsightBar, { props: { channelId: 1 } })
    await flushPromises()
    expect(schedulerPlan).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('调度建议')
    expect(wrapper.text()).toContain('建议 @nova')
    expect(wrapper.text()).toContain('可派 1')
    expect(wrapper.text()).toContain('阻塞 1')
  })

  it('接口失败时显示降级文案', async () => {
    schedulerPlan.mockRejectedValueOnce(new Error('offline'))
    const wrapper = mount(SchedulerInsightBar, { props: { channelId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('调度建议暂时不可用')
  })

  it('频道切换后重新拉取', async () => {
    schedulerPlan.mockResolvedValue(plan)
    const wrapper = mount(SchedulerInsightBar, { props: { channelId: 1 } })
    await flushPromises()
    await wrapper.setProps({ channelId: 2 })
    await flushPromises()
    expect(schedulerPlan.mock.calls.slice(-1)[0][0]).toBe(2)
  })

  it('确认后一键派单并刷新建议', async () => {
    schedulerPlan.mockResolvedValueOnce(plan).mockResolvedValueOnce({ ...plan, next_task: null })
    assignTask.mockResolvedValue({})
    const wrapper = mount(SchedulerInsightBar, { props: { channelId: 1 } })
    await flushPromises()
    const button = wrapper.findAll('button').find((item) => item.text().includes('一键派单'))
    expect(button).toBeTruthy()
    await button!.trigger('click')
    expect(confirmState.open).toBe(true)
    resolveConfirm(true)
    await flushPromises()
    expect(assignTask).toHaveBeenCalledWith(7, 2)
    expect(schedulerPlan).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('changed')).toBeTruthy()
  })

  it('取消确认时不派单', async () => {
    schedulerPlan.mockResolvedValue(plan)
    const wrapper = mount(SchedulerInsightBar, { props: { channelId: 1 } })
    await flushPromises()
    const button = wrapper.findAll('button').find((item) => item.text().includes('一键派单'))
    await button!.trigger('click')
    expect(confirmState.open).toBe(true)
    resolveConfirm(false)
    await flushPromises()
    expect(assignTask).not.toHaveBeenCalled()
  })
})
