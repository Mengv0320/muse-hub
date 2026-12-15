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
})
