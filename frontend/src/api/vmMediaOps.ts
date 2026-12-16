import { apiRequest, getStoredToken } from './client'

export interface FleetGalleryItem {
  name: string
  path: string
  size: number
  kind: string
  modified_at?: string | number | null
  agent_id: number
  handle: string
  thumbnail_url: string
  download_url: string
}

export interface VmMediaFailure {
  agent_id: number
  handle: string
  error: string
}

export interface FleetGalleryOut {
  items: FleetGalleryItem[]
  failed: VmMediaFailure[]
  count: number
}

export interface ClipboardPasteOut {
  operation_id: string
  [key: string]: unknown
}

export interface ClipboardCopyOut {
  outcome: string
  text: string
}

export interface VmPreviewItem {
  agent_id: number
  handle: string
  browser_task_id: string
  domain: string
  page_title: string
  preview_sha256: string
  step_count: number
  display_status: string
  preview_url: string
}

export interface FleetVmPreviewsOut {
  items: VmPreviewItem[]
  failed: VmMediaFailure[]
}

function mediaQuery(path: string, ticket?: string): string {
  const params = new URLSearchParams({ path })
  if (ticket) {
    params.set('ticket', ticket)
  } else {
    const token = getStoredToken()
    if (token) params.set('token', token)
  }
  return params.toString()
}

export const vmMediaOpsApi = {
  thumbnailUrl: (agentId: number, path: string, ticket?: string) =>
    `/api/agents/${agentId}/vm-files/thumbnail?${mediaQuery(path, ticket)}`,

  previewUrl: (agentId: number, taskId: string, sha256: string, ticket?: string) => {
    const base = `/api/agents/${agentId}/vm-preview/${encodeURIComponent(taskId)}/${encodeURIComponent(sha256)}`
    if (ticket) return `${base}?ticket=${encodeURIComponent(ticket)}`
    const token = getStoredToken()
    return token ? `${base}?token=${encodeURIComponent(token)}` : base
  },

  getGallery: (query = '', limit = 40) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (query.trim()) params.set('q', query.trim())
    return apiRequest<FleetGalleryOut>(`/api/fleet/gallery?${params.toString()}`)
  },

  pasteClipboard: (agentId: number, taskId: string, text: string, takeoverId?: string | null) =>
    apiRequest<ClipboardPasteOut>(`/api/agents/${agentId}/vm-screen/clipboard/paste`, {
      method: 'POST',
      body: JSON.stringify({ task_id: taskId, text, takeover_id: takeoverId || null }),
    }),

  copyClipboard: (agentId: number, taskId: string, takeoverId?: string | null) =>
    apiRequest<ClipboardCopyOut>(`/api/agents/${agentId}/vm-screen/clipboard/copy`, {
      method: 'POST',
      body: JSON.stringify({ task_id: taskId, takeover_id: takeoverId || null }),
    }),

  getVmPreviews: () => apiRequest<FleetVmPreviewsOut>('/api/fleet/vm-previews'),
}
