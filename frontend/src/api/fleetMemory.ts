import { apiRequest } from './client'

export interface FleetMemoryHit {
  id: string
  path: string
  snippet: string
  score: number
  updated_at: string | null
}

export interface FleetMemoryAgentResult {
  agent_id: number
  handle: string
  display_name: string
  hits: FleetMemoryHit[]
  error: string | null
}

export interface FleetMemorySearchResult {
  query: string
  agents: FleetMemoryAgentResult[]
}

export interface MemoryMaintenanceResult {
  agent_id: number
  handle: string
  action: 'reindex' | 'consolidate'
  result: Record<string, unknown>
}

export interface WorkspaceCommit {
  commit: string
  message: string
  author: string
  timestamp: string | null
}

export interface WorkspaceHistoryResult {
  agent_id: number
  file: string
  commits: WorkspaceCommit[]
}

export interface WorkspaceRevisionResult {
  agent_id: number
  file: string
  commit: string
  content: string
}

export interface WorkspaceRestoreResult {
  agent_id: number
  file: string
  commit: string
  backup_path: string | null
  reindexed: boolean
}

export const fleetMemoryApi = {
  search: (query: string, agentIds?: number[], limit = 8) => {
    const params = new URLSearchParams({ q: query, limit: String(limit) })
    if (agentIds?.length) params.set('agent_ids', agentIds.join(','))
    return apiRequest<FleetMemorySearchResult>(`/api/fleet/memory/search?${params.toString()}`)
  },
  reindex: (agentId: number) =>
    apiRequest<MemoryMaintenanceResult>(`/api/agents/${agentId}/memory/reindex`, { method: 'POST' }),
  consolidate: (agentId: number) =>
    apiRequest<MemoryMaintenanceResult>(`/api/agents/${agentId}/memory/consolidate`, { method: 'POST' }),
  history: (agentId: number, filename: string, limit = 20) => {
    const params = new URLSearchParams({ file: filename, limit: String(limit) })
    return apiRequest<WorkspaceHistoryResult>(
      `/api/agents/${agentId}/workspace-history?${params.toString()}`,
    )
  },
  preview: (agentId: number, commit: string, filename: string) => {
    const params = new URLSearchParams({ file: filename })
    return apiRequest<WorkspaceRevisionResult>(
      `/api/agents/${agentId}/workspace-history/${encodeURIComponent(commit)}?${params.toString()}`,
    )
  },
  restore: (agentId: number, commit: string, filename: string) =>
    apiRequest<WorkspaceRestoreResult>(
      `/api/agents/${agentId}/workspace-history/${encodeURIComponent(commit)}/restore`,
      { method: 'POST', body: JSON.stringify({ file: filename }) },
    ),
}
