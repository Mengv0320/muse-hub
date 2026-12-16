import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SessionListPane from '@/components/layout/SessionListPane.vue'

vi.mock('@/api/voiceAvatarDiag', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/voiceAvatarDiag')>()
  return { ...actual, nativeProfile: vi.fn().mockResolvedValue({ avatar: { assets: [] } }) }
})

describe('SessionListPane status copy', () => {
  it('uses 握手 copy and Chinese status labels instead of raw status codes', async () => {
    const pending = { id: 1, handle: 'pending', display_name: '待握手成员', role: 'worker', transport: 'external_mcp', status: 'pending_handshake', current_step: '', progress: 0 } as never
    const working = { id: 2, handle: 'busy', display_name: '执行成员', role: 'worker', transport: 'external_mcp', status: 'working', current_step: '', progress: 0 } as never
    const wrapper = mount(SessionListPane, {
      props: {
        channels: [], agents: [pending, working], activeChannelId: null,
        unreadByChannel: {}, lastPreviewByChannel: {}, onlineCount: 0,
      },
    })
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('待握手')
    expect(text).toContain('等待握手报到')
    expect(text).toContain('执行中')
    expect(text).not.toContain('待交手')
    expect(text).not.toContain('等待交手')
    expect(text).not.toContain('working')
  })
})
