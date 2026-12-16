import { describe, expect, it } from 'vitest'
import { shallowMount } from '@vue/test-utils'
import ChatHeader from '@/components/chat/ChatHeader.vue'

function channel(channelType = 'group') {
  return {
    id: 1, name: '#general', channel_type: channelType, is_muted: false,
    max_hops: 6, topic: '测试', members: [{ agent_id: 1 }, { agent_id: 2 }, { agent_id: 3 }, { agent_id: 4 }],
  } as never
}
const base = { channel: channel(), hasDirectAgent: false, searchOpen: false }

describe('ChatHeader online member count', () => {
  it('shows x/y 在线 in red when every member is offline', () => {
    const wrapper = shallowMount(ChatHeader, { props: { ...base, onlineMemberCount: 0 } })
    expect(wrapper.text()).toContain('0/4 在线')
    expect(wrapper.html()).toContain('text-[#B42318]')
  })

  it('shows the green dot when at least one member is online', () => {
    const wrapper = shallowMount(ChatHeader, { props: { ...base, onlineMemberCount: 2 } })
    expect(wrapper.text()).toContain('2/4 在线')
    expect(wrapper.html()).toContain('bg-[#10B981]')
  })

  it('does not show the count for a dm or when the prop is omitted', () => {
    expect(shallowMount(ChatHeader, { props: { ...base, channel: channel('dm'), onlineMemberCount: 2 } }).text()).not.toContain('在线')
    expect(shallowMount(ChatHeader, { props: base }).text()).not.toContain('/4 在线')
  })
})
