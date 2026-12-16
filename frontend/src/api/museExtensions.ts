/** Phase 20f API client: session governance, device nodes, library/memory, voice/feed. */
import { apiRequest } from './client'

export type JsonRecord = Record<string, unknown>

export interface MuseFileEntry {
  name: string
  path: string
  size?: number
  modified_ms?: number
  media?: unknown
}

export interface MuseFilePage {
  entries: MuseFileEntry[]
  has_more: boolean
  total?: number | null
}

export type SessionStateAction = 'pin' | 'unpin' | 'archive' | 'unarchive'
export type NodeAction = 'heartbeat' | 'disconnect' | 'unpair'
export type FilePreset = 'media' | 'artifacts' | 'recents'

export interface VoiceCatalogParams {
  source?: string
  query?: string
  gender?: string[]
  accent?: string[]
  tone?: string[]
  limit?: number
  offset?: number
}

export interface FsSearchParams {
  path?: string
  name_contains?: string
  extensions?: string[]
  limit?: number
  offset?: number
}

function queryString(params: Record<string, unknown>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) value.forEach((item) => search.append(key, String(item)))
    else search.append(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

function post<T>(path: string, body: unknown = {}): Promise<T> {
  return apiRequest<T>(path, { method: 'POST', body: JSON.stringify(body) })
}

const prefix = (agentId: number) => `/api/agents/${agentId}/muse`

export const museExtensionsApi = {
  startSession: (agentId: number, origin = 'fresh', lifecycle = 'persistent') =>
    post<JsonRecord>(`${prefix(agentId)}/sessions/start`, { origin, lifecycle }),
  setSessionState: (agentId: number, sessionId: string, action: SessionStateAction) =>
    post<JsonRecord>(`${prefix(agentId)}/sessions/${encodeURIComponent(sessionId)}/state`, { action }),
  deleteSession: (agentId: number, sessionId: string, confirm: boolean) =>
    post<JsonRecord>(`${prefix(agentId)}/sessions/${encodeURIComponent(sessionId)}/delete`, { confirm }),
  historyWindow: (agentId: number, sessionId: string, anchorSeq: number, limit = 20) =>
    apiRequest<JsonRecord>(
      `${prefix(agentId)}/sessions/${encodeURIComponent(sessionId)}/history-window` +
        queryString({ anchor_seq: anchorSeq, limit }),
    ),
  markSeen: (agentId: number, threadId: string) =>
    post<JsonRecord>(`${prefix(agentId)}/chat/${encodeURIComponent(threadId)}/seen`),
  deleteMessage: (agentId: number, messageId: string, confirm: boolean, sessionId?: string) =>
    post<JsonRecord>(`${prefix(agentId)}/chat/delete-message`, { message_id: messageId, session_id: sessionId, confirm }),
  linkPreview: (agentId: number, url: string) =>
    post<JsonRecord>(`${prefix(agentId)}/link-preview`, { url }),

  listNodes: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/nodes`),
  renameNode: (agentId: number, nodeId: string, name: string) =>
    post<JsonRecord>(`${prefix(agentId)}/nodes/rename`, { node_id: nodeId, name }),
  nodeAction: (agentId: number, nodeId: string, action: NodeAction, confirm = false) =>
    post<JsonRecord>(`${prefix(agentId)}/nodes/${encodeURIComponent(nodeId)}/action`, { action, confirm }),
  sshBoundary: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/ssh/operator`),
  sshOperator: (agentId: number, enabled: boolean, confirm = false) =>
    post<JsonRecord>(`${prefix(agentId)}/ssh/operator`, { enabled, confirm }),

  fsLibrary: (agentId: number, preset: FilePreset, limit?: number, offset?: number) =>
    apiRequest<MuseFilePage>(`${prefix(agentId)}/fs/library` + queryString({ preset, limit, offset })),
  fsSearch: (agentId: number, params: FsSearchParams) => {
    const { extensions, ...rest } = params
    return apiRequest<MuseFilePage>(
      `${prefix(agentId)}/fs/search` + queryString({ ...rest, extension: extensions }),
    )
  },
  memorySearch: (agentId: number, query: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/memory/search` + queryString({ query })),
  memoryGet: (agentId: number, memoryUri: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/memory/get` + queryString({ memory_uri: memoryUri })),
  memoryReindex: (agentId: number, confirm: boolean) =>
    post<JsonRecord>(`${prefix(agentId)}/memory/reindex`, { confirm }),
  memoryConsolidate: (agentId: number, confirm: boolean) =>
    post<JsonRecord>(`${prefix(agentId)}/memory/consolidate`, { confirm }),

  connectorsList: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/connectors`),
  connectorPermissions: (agentId: number, connectorId: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/connectors/${encodeURIComponent(connectorId)}/permissions`),
  connectorWebhooks: (agentId: number, connectorId: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/connectors/${encodeURIComponent(connectorId)}/webhooks`),
  connectorAccounts: (agentId: number, connectorId: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/connectors/${encodeURIComponent(connectorId)}/accounts`),
  credentialsCatalog: (agentId: number, credentialType: string, cursor?: string) =>
    apiRequest<JsonRecord>(
      `${prefix(agentId)}/credentials/catalog` + queryString({ credential_type: credentialType, cursor }),
    ),

  voiceCatalog: (agentId: number, params: VoiceCatalogParams = {}) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/voice/catalog` + queryString({ ...params })),
  voiceCatalogFilters: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/voice/catalog-filters`),
  voiceActive: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/voice/active`),
  voiceCustomVoices: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/voice/custom-voices`),
  voiceAnnouncement: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/voice/announcement`),

  feedStatus: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/feed/status`),
  feedList: (agentId: number, limit?: number, cursor?: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/feed` + queryString({ limit, cursor })),
  feedSearch: (agentId: number, q: string, category?: string, limit?: number) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/feed/search` + queryString({ q, category, limit })),
  feedUnit: (agentId: number, unitId: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/feed/units/${encodeURIComponent(unitId)}`),

  podcastFeeds: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/podcasts/feeds`),
  podcastEpisodes: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/podcasts/episodes`),
  podcastFeed: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/podcasts/feed`),

  spaceDebugSummary: (agentId: number, slug: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/spaces/${encodeURIComponent(slug)}/debug/summary`),
  spaceDebugLog: (agentId: number, slug: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/spaces/${encodeURIComponent(slug)}/debug/log`),
  spaceDebugInvocations: (agentId: number, slug: string) =>
    apiRequest<JsonRecord>(`${prefix(agentId)}/spaces/${encodeURIComponent(slug)}/debug/invocations`),
  publishSpaceTemplate: (agentId: number, slug: string, confirm: boolean) =>
    post<JsonRecord>(`${prefix(agentId)}/spaces/${encodeURIComponent(slug)}/share/template/publish`, { confirm }),

  ecosystemOverview: (agentId: number) => apiRequest<JsonRecord>(`${prefix(agentId)}/ecosystem`),
}
