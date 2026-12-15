import { apiRequest } from '@/api/client'

export interface FleetReasoningConfig {
  root_effort: string
  subagent_effort: string
  efforts: string[]
  available: boolean
  updated?: string[]
}

export interface FleetPermissionDefaults {
  connector_default: string
  network_default: string
  hitl_mode: string
  hitl_modes: string[]
  policies: string[]
  available_keys: string[]
}

export interface FleetPermissionGrant {
  permission_id: string
  kind: string
  lifetime: string
  label: string
  scope: string
}

export interface FleetCredential {
  name: string
  domains: string[]
  source: string
  has_auth_file: boolean
}

export interface FleetSection<T> {
  data: T | null
  error: string | null
}

export interface FleetSecurityAdvanced {
  agent_id: number
  handle: string
  display_name: string
  ok: boolean
  permissions: FleetSection<FleetPermissionDefaults>
  active_permissions: FleetSection<FleetPermissionGrant[]>
  credentials: FleetSection<FleetCredential[]>
}

export interface FleetCustomConnector {
  id: string
  name: string
  endpoint: string
  description: string
  status: string
}

export interface FleetCustomConnectorInput {
  name: string
  endpoint: string
  description?: string
}

export interface FleetReasoningPatch {
  root_effort?: string
  subagent_effort?: string
}

export interface FleetPolicyPatch {
  connector_default?: string
  network_default?: string
}

const base = (agentId: number) => `/api/agents/${agentId}`

export const fleetControlExtApi = {
  reasoningConfig: (agentId: number) =>
    apiRequest<FleetReasoningConfig>(`${base(agentId)}/reasoning-config`),
  updateReasoning: (agentId: number, patch: FleetReasoningPatch) =>
    apiRequest<FleetReasoningConfig>(`${base(agentId)}/reasoning-config`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
  securityAdvanced: (agentId: number) =>
    apiRequest<FleetSecurityAdvanced>(`${base(agentId)}/security-advanced`),
  updatePermissionDefaults: (agentId: number, patch: FleetPolicyPatch) =>
    apiRequest<{ applied: Record<string, string>; result: Record<string, unknown> }>(
      `${base(agentId)}/permission-defaults`,
      { method: 'PATCH', body: JSON.stringify(patch) },
    ),
  revokePermission: (agentId: number, permissionId: string) =>
    apiRequest<Record<string, unknown>>(`${base(agentId)}/permissions/revoke`, {
      method: 'POST',
      body: JSON.stringify({ permission_id: permissionId }),
    }),
  updateHitlMode: (agentId: number, hitlMode: string) =>
    apiRequest<Record<string, unknown>>(`${base(agentId)}/egress-hitl-v2`, {
      method: 'PATCH',
      body: JSON.stringify({ hitl_mode: hitlMode }),
    }),
  customConnectors: (agentId: number) =>
    apiRequest<FleetCustomConnector[]>(`${base(agentId)}/custom-connectors`),
  createCustomConnector: (agentId: number, input: FleetCustomConnectorInput) =>
    apiRequest<{ name: string; endpoint: string; ok: boolean }>(`${base(agentId)}/custom-connectors`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  deleteCustomConnector: (agentId: number, connectorId: string) =>
    apiRequest<Record<string, unknown>>(
      `${base(agentId)}/custom-connectors/${encodeURIComponent(connectorId)}`,
      { method: 'DELETE' },
    ),
  deleteCredential: (agentId: number, name: string) =>
    apiRequest<Record<string, unknown>>(`${base(agentId)}/credentials/${encodeURIComponent(name)}`, {
      method: 'DELETE',
    }),
  connectInfo: (agentId: number, connectorId: string) =>
    apiRequest<Record<string, unknown>>(
      `${base(agentId)}/connectors/${encodeURIComponent(connectorId)}/connect-info`,
    ),
  disconnectConnector: (agentId: number, connectorId: string) =>
    apiRequest<Record<string, unknown>>(
      `${base(agentId)}/connectors/${encodeURIComponent(connectorId)}/disconnect`,
      { method: 'POST' },
    ),
}
