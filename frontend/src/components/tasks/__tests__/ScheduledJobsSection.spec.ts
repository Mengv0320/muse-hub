import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ScheduledJobsSection from '@/components/tasks/ScheduledJobsSection.vue'

const list = vi.fn()
const update = vi.fn()
const runNow = vi.fn()
const remove = vi.fn()

vi.mock('@/api/scheduled-jobs', () => ({
  scheduledJobApi: {
    list: (...args: unknown[]) => list(...args),
    update: (...args: unknown[]) => update(...args),
    runNow: (...args: unknown[]) => runNow(...args),
    remove: (...args: unknown[]) => remove(...args),
  },
}))
vi.mock('@/api/tasks', () => ({ taskApi: { dispatchPreview: vi.fn() } }))

const baseJob = {
  id: 5,
  channel_id: 1,
  target_agent_id: null,
  destination_type: 'main' as const,
  destination_channel_id: null,
  title: '喝水提醒',
  prompt: '喝水',
  schedule_type: 'once' as const,
  run_at: null,
  interval_seconds: null,
  daily_time: null,
  timezone: 'Asia/Shanghai',
  enabled: true,
  next_run_at: '2026-12-15T01:00:00Z',
  last_run_at: null,
  last_status: null,
  last_error: null,
  created_at: '2026-12-14T00:00:00Z',
}

function mountSection() {
  return mount(ScheduledJobsSection, {
    props: { channelId: 1, agents: [], channels: [] },
  })
}

describe('ScheduledJobsSection 启停与失败原因', () => {
  beforeEach(() => {
    list.mockReset()
    update.mockReset()
    runNow.mockReset()
    remove.mockReset()
    list.mockResolvedValue({ items: [baseJob], total: 1, page: 1, page_size: 50 })
  })

  it('启停使用局部更新，不重新加载整页，并切换开关状态', async () => {
    let resolveUpdate!: (value: unknown) => void
    update.mockReturnValue(new Promise((resolve) => { resolveUpdate = resolve }))
    const wrapper = mountSection()
    await flushPromises()

    const sw = wrapper.find('button[role="switch"]')
    expect(sw.attributes('aria-checked')).toBe('true')
    expect(list).toHaveBeenCalledTimes(1)

    await sw.trigger('click')
    await sw.trigger('click')
    expect(update).toHaveBeenCalledTimes(1)
    expect(update).toHaveBeenCalledWith(5, { enabled: false })

    resolveUpdate({ ...baseJob, enabled: false })
    await flushPromises()
    expect(list).toHaveBeenCalledTimes(1)
    expect(wrapper.find('button[role="switch"]').attributes('aria-checked')).toBe('false')
    expect(wrapper.emitted('toast')?.slice(-1)[0]?.[0]).toMatchObject({ text: '已暂停「喝水提醒」' })
  })

  it('上次失败时展示原因，并可展开查看错误文本', async () => {
    list.mockResolvedValue({
      items: [{ ...baseJob, last_run_at: '2026-12-14T01:00:00Z', last_status: 'error', last_error: '执行超时：模型接口 504' }],
      total: 1,
      page: 1,
      page_size: 50,
    })
    const wrapper = mountSection()
    await flushPromises()

    expect(wrapper.text()).toContain('失败')
    expect(wrapper.text()).not.toContain('执行超时：模型接口 504')
    const toggle = wrapper.findAll('button').find((b) => b.text().includes('查看失败原因'))
    await toggle!.trigger('click')
    expect(wrapper.text()).toContain('执行超时：模型接口 504')
  })
})
