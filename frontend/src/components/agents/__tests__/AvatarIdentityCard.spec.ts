import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AvatarIdentityCard from '@/components/agents/AvatarIdentityCard.vue'

const avatarThumbnail = vi.fn()
const avatarVideo = vi.fn()

vi.mock('@/api/voiceAvatarDiag', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/voiceAvatarDiag')>()
  return {
    ...actual,
    avatarThumbnail: (...args: unknown[]) => avatarThumbnail(...args),
    avatarVideo: (...args: unknown[]) => avatarVideo(...args),
  }
})

const identity = { name: '小梦', tagline: '助手', description: '', updated_ms: null }
const avatar = {
  revision: 'r_1', display_id: 'hatch', active_id: 'hatch', source: 'stock', features: [],
  assets: [
    { id: 'call.idle@7:12', name: 'idle', kind: '', selected: false, family: 'call', preview_path: 'assets/avatar/reference/idle.png' },
    { id: 'portrait.base', name: 'base', kind: '', selected: false, family: 'portrait', preview_path: 'assets/avatar/reference/hatch.jpg' },
  ],
  updated_ms: null,
}

describe('AvatarIdentityCard main avatar', () => {
  beforeEach(() => {
    avatarThumbnail.mockReset()
    avatarVideo.mockReset()
    URL.createObjectURL = vi.fn(() => 'blob:avatar-preview') as unknown as typeof URL.createObjectURL
    URL.revokeObjectURL = vi.fn() as unknown as typeof URL.revokeObjectURL
  })

  it('uses the portrait preview as the header avatar', async () => {
    avatarThumbnail.mockResolvedValue(new Blob(['x'], { type: 'image/png' }))
    const wrapper = mount(AvatarIdentityCard, { props: { agentId: 1, identity, avatar } })
    await flushPromises()
    expect(wrapper.get('[data-testid="avatar-main-preview"]').attributes('src')).toBe('blob:avatar-preview')
    expect(avatarThumbnail).toHaveBeenCalledWith(1, 'assets/avatar/reference/hatch.jpg')
  })

  it('keeps the letter fallback when the avatar has no preview_path', async () => {
    const wrapper = mount(AvatarIdentityCard, {
      props: { agentId: 1, identity, avatar: { ...avatar, assets: [] } },
    })
    await flushPromises()
    expect(wrapper.find('[data-testid="avatar-main-preview"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('小')
  })

  it('uses the status.idle animation video in the header avatar', async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    avatarThumbnail.mockResolvedValue(new Blob(['x'], { type: 'image/png' }))
    avatarVideo.mockResolvedValue(new Blob(['v'], { type: 'video/mp4' }))
    const videoAvatar = {
      ...avatar,
      assets: [
        { ...avatar.assets[1], id: 'status.idle', video_path: 'assets/avatar/reference/idle.mp4', video_loop: true },
      ],
    }
    const wrapper = mount(AvatarIdentityCard, { props: { agentId: 1, identity, avatar: videoAvatar } })
    await flushPromises()
    expect(wrapper.get('[data-testid="avatar-main-video"]').attributes('src')).toBe('blob:avatar-preview')
    expect(avatarVideo).toHaveBeenCalledWith(1, 'assets/avatar/reference/idle.mp4')
    expect(wrapper.find('[data-testid="avatar-main-preview"]').exists()).toBe(false)
    expect(play).toHaveBeenCalled()
  })

  it('switches the header video to the making_something scene', async () => {
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    avatarThumbnail.mockResolvedValue(new Blob(['x'], { type: 'image/png' }))
    avatarVideo.mockResolvedValue(new Blob(['v'], { type: 'video/mp4' }))
    const makingAvatar = {
      ...avatar,
      assets: [
        { ...avatar.assets[1], id: 'status.making_something', video_path: 'assets/avatar/making.mp4' },
      ],
    }
    const wrapper = mount(AvatarIdentityCard, {
      props: { agentId: 1, identity, avatar: makingAvatar, agentStatus: 'working', agentStep: '正在生成图片/视频中...' },
    })
    await flushPromises()
    expect(avatarVideo).toHaveBeenCalledWith(1, 'assets/avatar/making.mp4')
  })

  it('keeps the previous header video on screen while the next scene loads', async () => {
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
    let n = 0
    URL.createObjectURL = vi.fn(() => `blob:avatar-${++n}`) as unknown as typeof URL.createObjectURL
    avatarThumbnail.mockResolvedValue(new Blob(['x'], { type: 'image/png' }))
    avatarVideo.mockResolvedValueOnce(new Blob(['v'], { type: 'video/mp4' }))
    let finish: ((blob: Blob) => void) | undefined
    avatarVideo.mockImplementationOnce(() => new Promise((resolve) => { finish = resolve }))
    const twoSceneAvatar = {
      ...avatar,
      assets: [
        { ...avatar.assets[1], id: 'status.idle', video_path: 'assets/avatar/idle.mp4' },
        { ...avatar.assets[1], id: 'status.making_something', video_path: 'assets/avatar/making.mp4' },
      ],
    }
    const wrapper = mount(AvatarIdentityCard, { props: { agentId: 1, identity, avatar: twoSceneAvatar } })
    await flushPromises()
    const before = wrapper.get('[data-testid="avatar-main-video"]').attributes('src')
    await wrapper.setProps({ agentStatus: 'working', agentStep: '正在生成图片/视频中...' })
    await flushPromises()
    expect(wrapper.get('[data-testid="avatar-main-video"]').attributes('src')).toBe(before)
    finish!(new Blob(['v2'], { type: 'video/mp4' }))
    await flushPromises()
    expect(wrapper.get('[data-testid="avatar-main-video"]').attributes('src')).not.toBe(before)
  })
})
