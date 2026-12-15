import { describe, expect, it, vi, beforeEach } from 'vitest'
import { defineComponent } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import ApprovalCenterView from '@/components/tasks/ApprovalCenterView.vue'
import type { InteractionOut } from '@/types/interactions'

const respond = vi.fn()
vi.mock('@/api/interactions', () => ({
  interactionApi: { respond: (...args: unknown[]) => respond(...args) },
}))

const FeishuCardStub = defineComponent({
  name: 'FeishuCard',
  props: ['interaction'],
  emits: ['respond'],
  template: '<div class="feishu-card-stub" />',
})

const pendingInteraction: InteractionOut = {
  id: 11,
  channel_id: 2,
  message_id: 3,
  task_id: null,
  agent_id: 4,
  kind: 'approval' as const,
  external_approval_id: null,
  choices: [],
  title: '发布上线',
  description: '确认发布',
  action_url: null,
  status: 'pending',
  decision_choice: null,
  decision_note: null,
  expires_at: '2030-01-01T00:00:00Z',
  resolved_by: null,
  resolved_at: null,
  created_at: '2026-01-01T00:00:00Z',
}

function mountView() {
  return mount(ApprovalCenterView, {
    props: { interactions: [pendingInteraction], channels: [], agents: [] },
    global: { stubs: { FeishuCard: FeishuCardStub } },
  })
}

describe('ApprovalCenterView 行级防连点与失败恢复', () => {
  beforeEach(() => {
    respond.mockReset()
  })

  it('同一行提交中丢弃重复点击，失败后恢复并展示原因且可重试', async () => {
    let reject!: (reason?: unknown) => void
    respond.mockImplementationOnce(
      () => new Promise((_resolve, rej) => { reject = rej }),
    )
    const wrapper = mountView()
    const card = wrapper.findComponent({ name: 'FeishuCard' })

    card.vm.$emit('respond', { id: 11, action: 'approve' })
    await flushPromises()
    expect(respond).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('正在提交审批决策')

    card.vm.$emit('respond', { id: 11, action: 'approve' })
    await flushPromises()
    expect(respond).toHaveBeenCalledTimes(1)

    reject(new Error('网络中断'))
    await flushPromises()
    expect(wrapper.text()).toContain('提交失败：网络中断')
    expect(wrapper.text()).not.toContain('正在提交审批决策')
    expect(wrapper.emitted('toast')?.[0]?.[0]).toMatchObject({ tone: 'error' })

    respond.mockResolvedValueOnce({})
    card.vm.$emit('respond', { id: 11, action: 'approve' })
    await flushPromises()
    expect(respond).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('refresh')?.length).toBe(1)
  })

  it('成功提交后发出 refresh 与成功提示', async () => {
    respond.mockResolvedValue({})
    const wrapper = mountView()
    const card = wrapper.findComponent({ name: 'FeishuCard' })

    card.vm.$emit('respond', { id: 11, action: 'approve' })
    await flushPromises()

    expect(wrapper.emitted('refresh')?.length).toBe(1)
    expect(wrapper.emitted('toast')?.[0]?.[0]).toMatchObject({ tone: 'success' })
    expect(wrapper.text()).toContain('审批决策已提交')
  })
})
