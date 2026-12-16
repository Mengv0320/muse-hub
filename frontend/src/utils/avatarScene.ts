import type { AgentStatus } from '@/types/agents'

export type AvatarScene = 'idle' | 'working' | 'making_something' | 'waking' | 'milestone_level_up'

const MAKING_PATTERN =
  /(?:生成.*(?:图片|图像|视频|截图)|(?:图片|图像|视频|截图).*生成|生图|文生图|图生图|画图|绘图|出图|screenshot|\bimage\b|\bvideo\b)/i

export function resolveAvatarScene(
  status?: AgentStatus | null,
  step?: string | null,
  progress?: number | null,
): AvatarScene {
  if (status === 'pending_handshake') return 'waking'
  if (status === 'working' || status === 'thinking' || status === 'discussing') {
    return step && MAKING_PATTERN.test(step) ? 'making_something' : 'working'
  }
  if (status === 'idle' && (progress ?? 0) >= 100 && /完成|通过/.test(step ?? '')) {
    return 'milestone_level_up'
  }
  return 'idle'
}

export function avatarSceneAssetId(scene: AvatarScene): string {
  return `status.${scene}`
}
