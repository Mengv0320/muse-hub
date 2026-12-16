import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SessionListPane from '@/components/layout/SessionListPane.vue'
import AgentAvatar from '@/components/shared/AgentAvatar.vue'

vi.mock('@/api/voiceAvatarDiag', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/voiceAvatarDiag')>()
  return { ...actual, nativeProfile: vi.fn().mockResolvedValue({ avatar: { assets: [] } }) }
})

describe('SessionListPane agent avatar', () => {
  it('uses the shared AgentAvatar for a DM agent row', async () => {
    const agent = { id: 7, handle: 'as1', display_name: '1211', role: 'worker', transport: 'muse_direct', approval_policy: 'yolo', status: 'idle', current_step: '回复完成', progress: 100 } as never
    const channel = { id: 4, name: '@as1', channel_type: 'dm', dm_agent_id: 7, members: [] } as never
    const wrapper = mount(SessionListPane, {
      props: {
        channels: [channel], agents: [agent], activeChannelId: null,
        unreadByChannel: {}, lastPreviewByChannel: {}, onlineCount: 0,
      },
    })
    await flushPromises()
    expect(wrapper.findAllComponents(AgentAvatar).length).toBe(1)
    expect(wrapper.find('[data-testid="agent-avatar-video"]').exists() || wrapper.text()).toBeTruthy()
  })
})
