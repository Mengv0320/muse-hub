import { describe, expect, it, vi } from 'vitest'
import { shallowMount } from '@vue/test-utils'

import { t } from '@/i18n'
import FeishuCard from '@/components/shared/FeishuCard.vue'

const actionUrl = 'https://agent.meta.ai/connect/browser-credentials#page_url=https%3A%2F%2Fconsole.example.com%2Flogin'

function makeInteraction() {
  return {
    id: 41,
    agent_id: 7,
    kind: 'external_action',
    status: 'pending',
    title: '安全登录卡 · Secure Store',
    description: 'Sign in',
    action_url: actionUrl,
  }
}

describe('FeishuCard credential card', () => {
  it('shows the target host and emits openCloud instead of window.open', async () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null)
    const wrapper = shallowMount(FeishuCard, { props: { interaction: makeInteraction() as never } })
    expect(wrapper.text()).toContain('console.example.com')

    const button = wrapper.findAll('button').find((item) => item.text().includes(t('common.10473')))
    expect(button).toBeTruthy()
    await button!.trigger('click')
    expect(wrapper.emitted('openCloud')).toEqual([[{ agentId: 7, url: actionUrl }]])
    expect(open).not.toHaveBeenCalled()
    open.mockRestore()
  })
})
