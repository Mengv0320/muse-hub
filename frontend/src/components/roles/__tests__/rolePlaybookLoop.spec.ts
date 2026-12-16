import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PlaybookCard from '@/components/roles/PlaybookCard.vue'
import PlaybookLaunchModal from '@/components/roles/PlaybookLaunchModal.vue'
import type { PlaybookOut } from '@/types/tasks'
import type { ChannelOut } from '@/types/channels'
import type { AgentOut } from '@/types/agents'

const book = {
  id: 1,
  name: '研发闭环',
  description: '',
  icon: 'code',
  builtin: true,
  created_by: 'system',
  created_at: '',
  steps: [
    { title: '实现', instruction: '实现 {topic}', required_tags: ['developer'], review_mode: 'auto' },
    { title: '验收', instruction: '验收 {topic}', required_tags: ['qa'], review_mode: 'human' },
  ],
} as unknown as PlaybookOut

const channel = {
  id: 1, slug: 'general', name: '综合', topic: '', channel_type: 'group', dm_agent_id: null,
  is_muted: false, max_hops: 50, created_at: '',
  members: [{ id: 1, agent_id: 7, handle: 'dev', display_name: 'Dev', auto_reply: true, joined_at: '' }],
} as unknown as ChannelOut

const agent = (id: number, role: string, capabilities: string[] = []) =>
  ({ id, role, capabilities }) as unknown as AgentOut

describe('角色卡 × 剧本闭环', () => {
  it('PlaybookCard 显示角色覆盖状态', () => {
    const ready = mount(PlaybookCard, { props: { book, agents: [agent(1, 'developer'), agent(2, 'qa')] } })
    expect(ready.find('[data-testid="playbook-ready"]').exists()).toBe(true)
    const missing = mount(PlaybookCard, { props: { book, agents: [agent(1, 'developer')] } })
    expect(missing.find('[data-testid="playbook-missing"]').exists()).toBe(true)
  })

  it('启动弹窗按频道成员报缺角色，并可跳到角色库', async () => {
    const wrapper = mount(PlaybookLaunchModal, {
      props: { book: null, channels: [channel], agents: [agent(7, 'developer')], submitting: false },
    })
    await wrapper.setProps({ book })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-testid="playbook-coverage-warning"]').exists()).toBe(true)
    await wrapper.find('[data-testid="playbook-coverage-warning"] button').trigger('click')
    expect(wrapper.emitted('openRoles')?.[0]).toEqual(['qa'])
  })

  it('缺角色时禁用创建任务链，覆盖齐后才可提交', async () => {
    const wrapper = mount(PlaybookLaunchModal, {
      props: { book: null, channels: [channel], agents: [agent(7, 'developer')], submitting: false },
    })
    await wrapper.setProps({ book })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-testid="playbook-launch-submit"]').attributes('disabled')).toBeDefined()
    await wrapper.setProps({ agents: [agent(7, 'developer', ['qa'])] })
    expect(wrapper.find('[data-testid="playbook-launch-submit"]').attributes('disabled')).toBeUndefined()
  })
})
