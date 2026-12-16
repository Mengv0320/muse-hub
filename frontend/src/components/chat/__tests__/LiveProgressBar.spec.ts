import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import LiveProgressBar from '@/components/chat/LiveProgressBar.vue'
import type { AgentOut, MessageOut } from '@/types/muse'

const { liveStatus } = vi.hoisted(() => ({ liveStatus: vi.fn() }))
vi.mock('@/api/channels', () => ({ channelApi: { liveStatus } }))

const agent = {
  id: 1, handle: 'muse', display_name: 'Muse 小助', role: 'dev',
  transport: 'muse_direct', status: 'working', current_step: '正在思考回复',
} as AgentOut

const message = (createdAt: string): MessageOut => ({
  id: 9, channel_id: 1, thread_id: null, sender_type: 'agent', sender_id: 1,
  sender_name: 'Muse 小助', msg_type: 'chat', content: '最终回复', mentions: [],
  task_id: null, hop_count: 0, created_at: createdAt,
})

describe('LiveProgressBar 临时进度与最终消息', () => {
  beforeEach(() => {
    liveStatus.mockResolvedValue({
      items: [{
        run_id: 7, agent_id: 1, handle: 'muse', status: 'running', current_step: '正在思考回复',
        started_at: '2026-12-14T10:00:00', elapsed_seconds: 3, stalled: false,
        browser_url: null, browser_title: null, recent_steps: [],
      }],
      total: 1,
    })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('最终消息已到达时不再显示同一 Agent 的临时进度', async () => {
    const wrapper = mount(LiveProgressBar, {
      props: { channelId: 1, thinkingMembers: [agent], messages: [] },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('正在思考回复')

    await wrapper.setProps({ messages: [message('2026-12-14T10:00:05')] })
    await flushPromises()
    expect(wrapper.text()).not.toContain('正在思考回复')
    wrapper.unmount()
  })

  it('上一轮最终消息早于本轮开始时间时仍显示新进度', async () => {
    const wrapper = mount(LiveProgressBar, {
      props: { channelId: 1, thinkingMembers: [agent], messages: [message('2026-12-14T09:59:00')] },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('正在思考回复')
    wrapper.unmount()
  })

  it('轮询失败后本地秒数清零，不会把陈旧进度累加到上百秒', async () => {
    vi.useFakeTimers()
    const wrapper = mount(LiveProgressBar, {
      props: { channelId: 1, thinkingMembers: [agent], messages: [] },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('3s')

    liveStatus.mockRejectedValueOnce(new Error('network'))
    await vi.advanceTimersByTimeAsync(2200)
    await flushPromises()

    expect(wrapper.text()).toContain('3s')
    expect(wrapper.text()).not.toMatch(/\b(?:[1-9]\d|1\d\d+)s\b/)
    wrapper.unmount()
  })

  it('连续轮询失败后收起陈旧的实时进度条', async () => {
    vi.useFakeTimers()
    const wrapper = mount(LiveProgressBar, {
      props: { channelId: 1, thinkingMembers: [agent], messages: [] },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('正在思考回复')

    liveStatus.mockRejectedValue(new Error('network'))
    await vi.advanceTimersByTimeAsync(5000)
    await flushPromises()

    expect(wrapper.text()).not.toContain('3s')
    wrapper.unmount()
  })

  it('停止按钮进入停止中状态，连点只触发一次并在 3 秒兜底后恢复', async () => {
    vi.useFakeTimers()
    const wrapper = mount(LiveProgressBar, { props: { channelId: 1, thinkingMembers: [agent], messages: [] } })
    await flushPromises()
    const stopButton = wrapper.findAll('button').find((button) => button.text().trim() === '停止')!
    await stopButton.trigger('click')
    expect((wrapper.emitted('stopGenerating') as unknown[][]).length).toBe(1)
    expect(stopButton.attributes('disabled')).toBeDefined()
    expect(stopButton.text()).toContain('停止中')
    await stopButton.trigger('click')
    expect((wrapper.emitted('stopGenerating') as unknown[][]).length).toBe(1)
    vi.advanceTimersByTime(3000)
    await flushPromises()
    expect(stopButton.attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })

  it('Esc 收起展开的执行详情', async () => {
    const wrapper = mount(LiveProgressBar, { props: { channelId: 1, thinkingMembers: [agent], messages: [] } })
    await flushPromises()
    const toggle = wrapper.get('[aria-label="展开或收起执行详情"]')
    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(toggle.attributes('aria-expanded')).toBe('false')
    wrapper.unmount()
  })
})
