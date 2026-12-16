import type { AgentStatus } from '@/types/agents'

export type AvatarScene = 'idle' | 'working' | 'making_something' | 'waking' | 'milestone_level_up'

const MAKING_PATTERN =
  /(?:\u751f\u6210.*(?:\u56fe\u7247|\u56fe\u50cf|\u89c6\u9891|\u622a\u56fe)|(?:\u56fe\u7247|\u56fe\u50cf|\u89c6\u9891|\u622a\u56fe).*\u751f\u6210|\u751f\u56fe|\u6587\u751f\u56fe|\u56fe\u751f\u56fe|\u753b\u56fe|\u7ed8\u56fe|\u51fa\u56fe|screenshot|\bimage\b|\bvideo\b)/i

export function resolveAvatarScene(
  status?: AgentStatus | null,
  step?: string | null,
  progress?: number | null,
): AvatarScene {
  if (status === 'pending_handshake') return 'waking'
  if (status === 'working' || status === 'thinking' || status === 'discussing') {
    return step && MAKING_PATTERN.test(step) ? 'making_something' : 'working'
  }
  if (status === 'idle' && (progress ?? 0) >= 100 && /\u5b8c\u6210|\u901a\u8fc7/.test(step ?? '')) {
    return 'milestone_level_up'
  }
  return 'idle'
}

export function avatarSceneAssetId(scene: AvatarScene): string {
  return `status.${scene}`
}
