import { createPinia } from 'pinia'
import { flushPromises, mount, shallowMount } from '@vue/test-utils'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import LoginView from '@/views/LoginView.vue'
import TaskBoardPanel from '@/components/tasks/TaskBoardPanel.vue'
import ChatHeader from '@/components/chat/ChatHeader.vue'
import { setLocale } from '@/i18n'
import type { ChannelOut } from '@/types/muse'

vi.mock('@/api/auth', () => ({
  authApi: {
    loginOptions: vi.fn(async () => ({ passwordless: false })),
    login: vi.fn(),
    passwordlessLogin: vi.fn(),
  },
}))

const han = /[\u4e00-\u9fff]/

describe('i18n view rendering', () => {
  beforeAll(() => setLocale('en-US'))
  afterAll(() => setLocale('zh-CN'))

  it('renders LoginView in English without Chinese text', async () => {
    const wrapper = mount(LoginView, { global: { plugins: [createPinia()] } })
    await flushPromises()
    expect(wrapper.text()).not.toMatch(han)
    expect(wrapper.text()).toContain('Muse Hub')
  })

  it('renders TaskBoardPanel in English without Chinese text', () => {
    const wrapper = shallowMount(TaskBoardPanel, { props: { tasks: [], agents: [] } })
    expect(wrapper.text()).not.toMatch(han)
  })

  it('renders ChatHeader in English without Chinese text', () => {
    const channel: ChannelOut = {
      id: 1, slug: 'general', name: 'general', topic: '', channel_type: 'group',
      dm_agent_id: null, is_muted: false, max_hops: 3, created_at: '2026-01-01T00:00:00Z', members: [],
    }
    const wrapper = shallowMount(ChatHeader, {
      props: { channel, hasDirectAgent: false, searchOpen: false, onlineMemberCount: 0 },
    })
    expect(wrapper.text()).not.toMatch(han)
  })
})
