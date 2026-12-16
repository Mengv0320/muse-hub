import { describe, expect, it } from 'vitest'
import { avatarSceneAssetId, resolveAvatarScene } from '@/utils/avatarScene'

describe('avatarScene', () => {
  it('maps a pending handshake to the waking scene', () => {
    expect(resolveAvatarScene('pending_handshake', null, 0)).toBe('waking')
  })

  it('maps an image generation step to making_something', () => {
    expect(resolveAvatarScene('working', '正在生成图片/视频中...', 30)).toBe('making_something')
  })

  it('keeps other busy work on working', () => {
    expect(resolveAvatarScene('thinking', '正在思考...', 30)).toBe('working')
  })

  it('celebrates a completed idle agent', () => {
    expect(resolveAvatarScene('idle', '回复完成', 100)).toBe('milestone_level_up')
  })

  it('falls back to idle and builds the asset id', () => {
    expect(resolveAvatarScene('waiting_human', '等待审批', 100)).toBe('idle')
    expect(avatarSceneAssetId('making_something')).toBe('status.making_something')
  })
})
