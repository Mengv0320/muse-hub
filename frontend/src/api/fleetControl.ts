import { t as i18nText } from '@/i18n'
import { ApiError, apiRequest, getStoredToken } from '@/api/client'

export interface FleetSkill {
  id: string
  name: string
  description: string
  disabled: boolean
  source: string
}

export interface FleetConnectorAccount {
  id: string
  label: string
  status: string
  connected: boolean
}

export interface FleetConnector {
  id: string
  name: string
  status: string
  connected: boolean
  needs_reauth?: boolean
  description?: string
  icon_url?: string
  transport?: 'native' | 'mcp'
  accounts: FleetConnectorAccount[]
}

export interface FleetModelOption {
  id: string
  display_name: string
  context_window_tokens?: number | null
  preview: boolean
}

export interface FleetModel {
  selected: string
  display_name: string
  default: string
  available: FleetModelOption[]
}

export interface FleetEgress {
  permissions: Record<string, unknown>
  history: Array<Record<string, unknown>>
  errors: Record<string, string>
}

export interface FleetSpace {
  slug: string
  name: string
  description: string
  updated_at?: string | null
  visibility: string
  is_shared?: boolean
  construction_status?: string
  preview_card_url?: string
}

export interface FleetSection<T> {
  data: T | null
  error: string | null
  unsupported?: boolean
}

export interface FleetOverview {
  agent_id: number
  handle: string
  display_name: string
  ok: boolean
  model: FleetSection<FleetModel>
  skills: FleetSection<FleetSkill[]>
  connectors: FleetSection<FleetConnector[]>
  egress: FleetSection<FleetEgress>
  spaces: FleetSection<FleetSpace[]>
}

export interface FleetThreadPreview {
  id: string
  subject: string
  snippet: string
  from: string
  updated_at?: string | null
  unread: boolean
}

export type FleetMailState = 'enabled' | 'creatable' | 'unavailable' | 'unknown'

export interface HandleAvailability {
  handle: string
  available: boolean
  reason?: string
}

export interface FleetEmailRow {
  agent_id: number
  handle: string
  display_name: string
  address: string | null
  threads: FleetThreadPreview[]
  error: string | null
  mail_state: FleetMailState
  mail_hint: string | null
}

export interface FleetEmailInbox {
  emails: FleetEmailRow[]
  total: number
  ready: number
}

export interface FleetEmailMessage {
  id: string
  from: string
  to: string
  subject: string
  body: string
  created_at?: string | null
}

export type FleetHitlChanges = Partial<{
  enabled: boolean
  mode: string
  auto_approve: boolean
  require_approval: boolean
  timeout_seconds: number
}>

export const fleetControlApi = {
  overview: (agentId: number) => apiRequest<FleetOverview>(`/api/agents/${agentId}/control-overview`),
  setModel: (agentId: number, model: string) =>
    apiRequest<Record<string, unknown>>(`/api/agents/${agentId}/model`, {
      method: 'POST',
      body: JSON.stringify({ model }),
    }),
  toggleSkill: (agentId: number, skillId: string, disabled: boolean) =>
    apiRequest<Record<string, unknown>>(`/api/agents/${agentId}/skills/${encodeURIComponent(skillId)}`, {
      method: 'POST',
      body: JSON.stringify({ disabled }),
    }),
  reconnect: (agentId: number, connectorId: string, accountId?: string) =>
    apiRequest<Record<string, unknown>>(`/api/agents/${agentId}/connectors/${encodeURIComponent(connectorId)}/reconnect`, {
      method: 'POST',
      body: JSON.stringify(accountId ? { account_id: accountId } : {}),
    }),
  updateHitl: (agentId: number, changes: FleetHitlChanges) =>
    apiRequest<Record<string, unknown>>(`/api/agents/${agentId}/egress-hitl`, {
      method: 'PATCH',
      body: JSON.stringify(changes),
    }),
  emails: () => apiRequest<FleetEmailInbox>('/api/fleet/emails'),
  thread: (agentId: number, threadId: string) =>
    apiRequest<FleetEmailMessage[]>(`/api/agents/${agentId}/emails/threads/${encodeURIComponent(threadId)}`),
  provisionMailbox: (agentId: number, handle?: string, name?: string) =>
    apiRequest<Record<string, unknown>>(`/api/fleet/emails/${agentId}/provision`, {
      method: 'POST',
      body: JSON.stringify({ ...(handle ? { handle } : {}), ...(name ? { name } : {}) }),
    }),
  checkHandle: (agentId: number, handle: string) =>
    apiRequest<HandleAvailability>(
      `/api/fleet/emails/${agentId}/handle-availability?handle=${encodeURIComponent(handle)}`,
    ),
}

export async function downloadSpaceHtml(agentId: number, slug: string): Promise<Blob> {
  const res = await fetch(`/api/agents/${agentId}/spaces/${encodeURIComponent(slug)}/export`, {
    headers: { Authorization: `Bearer ${getStoredToken()}` },
  })
  if (!res.ok) {
    let detail = i18nText("settings.0065", { "0": res.status })
    try {
      const payload = (await res.json()) as { detail?: string }
      if (payload.detail) detail = payload.detail
    } catch {
      // keep fallback message
    }
    throw new ApiError(detail, res.status)
  }
  return res.blob()
}
