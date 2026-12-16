import { apiRequest } from './client'

export interface ArtifactItem {
  id: string
  artifact_ref: string
  title: string
  kind: string
  updated_at?: string | number | null
  pinned: boolean
  share_url: string
  preview_url: string
  agent_id?: number
  handle?: string
  display_name?: string
}

export interface ArtifactFailure {
  agent_id: number
  handle: string
  error: string
}

export interface FleetArtifactsOut {
  items: ArtifactItem[]
  failed: ArtifactFailure[]
  count: number
}

export interface ArtifactActionResult {
  artifact_ref: string
  pinned?: boolean
  removed?: boolean
  share_url?: string
  result: Record<string, unknown>
}

export interface GalleryPreviewItem {
  title: string
  kind: string
  preview_url: string
  download_url: string
  handle?: string
  agent_id?: number
  path?: string
}

export interface GalleryForwardResult {
  message_id: number
  channel_id: number
  agent_id: number
  file_id: string
  filename: string
  path: string
  triggered_agent_ids: number[]
}

export interface SpaceMutationResult {
  slug: string
  name?: string
  deleted?: boolean
  share_url?: string
  result?: Record<string, unknown>
}

export interface SpaceShareSettingsOut {
  slug: string
  settings: Record<string, unknown>
}

/**
 * 追加 download=1 查询参数：url 已含 `?` 时用 `&`，不含时用 `?`；
 * 已带 download=1 或尾部是 `?`/`&` 时原样返回，hash 片段保持不动。
 */
export function appendDownloadFlag(url: string): string {
  const raw = (url || '').trim()
  if (!raw) return raw
  const hashIndex = raw.indexOf('#')
  const base = hashIndex >= 0 ? raw.slice(0, hashIndex) : raw
  const hash = hashIndex >= 0 ? raw.slice(hashIndex) : ''
  if (/(?:^|[?&])download=1(?:&|$)/.test(base)) return raw
  if (/[?&]$/.test(base)) return `${base}download=1${hash}`
  const separator = base.includes('?') ? '&' : '?'
  return `${base}${separator}download=1${hash}`
}

export const artifactsSpacesApi = {
  list: (agentId?: number | null, limit = 40) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (agentId) params.set('agent_id', String(agentId))
    return apiRequest<FleetArtifactsOut>(`/api/fleet/artifacts?${params.toString()}`)
  },

  pin: (agentId: number, artifactRef: string, pinned: boolean) =>
    apiRequest<ArtifactActionResult>(`/api/agents/${agentId}/artifacts/pin`, {
      method: 'POST',
      body: JSON.stringify({ artifact_ref: artifactRef, pinned }),
    }),

  share: (agentId: number, artifactRef: string) =>
    apiRequest<ArtifactActionResult>(`/api/agents/${agentId}/artifacts/share`, {
      method: 'POST',
      body: JSON.stringify({ artifact_ref: artifactRef }),
    }),

  remove: (agentId: number, artifactRef: string) =>
    apiRequest<ArtifactActionResult>(`/api/agents/${agentId}/artifacts/remove`, {
      method: 'POST',
      body: JSON.stringify({ artifact_ref: artifactRef }),
    }),

  forwardToChannel: (payload: {
    agent_id: number
    channel_id: number
    path: string
    caption?: string | null
  }) =>
    apiRequest<GalleryForwardResult>('/api/fleet/gallery/forward', {
      method: 'POST',
      body: JSON.stringify({
        agent_id: payload.agent_id,
        channel_id: payload.channel_id,
        path: payload.path,
        caption: payload.caption || null,
      }),
    }),

  renameSpace: (agentId: number, slug: string, name: string) =>
    apiRequest<SpaceMutationResult>(`/api/agents/${agentId}/spaces/${encodeURIComponent(slug)}/rename`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),

  deleteSpace: (agentId: number, slug: string) =>
    apiRequest<SpaceMutationResult>(`/api/agents/${agentId}/spaces/${encodeURIComponent(slug)}`, {
      method: 'DELETE',
    }),

  getSpaceShareSettings: (agentId: number, slug: string) =>
    apiRequest<SpaceShareSettingsOut>(
      `/api/agents/${agentId}/spaces/${encodeURIComponent(slug)}/share-settings`,
    ),

  shareSpace: (agentId: number, slug: string, settings: Record<string, unknown> = {}) =>
    apiRequest<SpaceMutationResult>(`/api/agents/${agentId}/spaces/${encodeURIComponent(slug)}/share`, {
      method: 'POST',
      body: JSON.stringify(settings),
    }),
}
