import { apiRequest } from '@/api/client'

export interface FirewallNetworkRule {
  host: string
  port?: number | null
  note?: string
  enabled?: boolean
}

export interface FirewallRuleInput {
  host: string
  port?: number
  note?: string
}

export interface FirewallProtocol {
  key: string
  title: string
  description: string
  ports: number[]
  mode: string
  mode_options: string[]
}

export interface FirewallInventoryEntry {
  id: string
  label: string
  description: string
  scope: string
  status: string
  kind: string
  granted_at: string
}

export interface FirewallInventorySection {
  category: string
  item_count: number
  permission_count: number
  entries: FirewallInventoryEntry[]
}

export interface FirewallInventory {
  sections: FirewallInventorySection[]
  section_count: number
  total_items: number
  total_permissions: number
}

export interface FirewallSection<T> {
  data: T | null
  error: string | null
}

export interface FirewallOverview {
  agent_id: number
  handle: string
  display_name: string
  ok: boolean
  inventory: FirewallSection<FirewallInventory>
  network_rules: FirewallNetworkRule[]
  protocols: FirewallProtocol[]
  tproxy_mode: string
  mitm_mode: string
  sni_rejection_mode: string
  errors: Record<string, string>
}

export interface FirewallRuleUpdateResult {
  agent_id: number
  rules: FirewallNetworkRule[]
  count: number
}

export interface FirewallHubAllowResult {
  agent_id: number
  rule: FirewallNetworkRule
  added: boolean
  rules: FirewallNetworkRule[]
  count: number
}

export interface FirewallProtocolResult {
  agent_id: number
  key: string
  title: string
  mode: string
  mode_options: string[]
}

export interface EditableApprovalMessage {
  approval_id: string
  subject: string
  body: string
  recipients: string[]
  editable: boolean
}

export interface EditableApprovalResult {
  approval_id: string
  edited: Record<string, unknown>
  saved: boolean
  approved: boolean
  decision: Record<string, unknown>
  decision_error: string
  already_resolved?: boolean
  detail?: string
}

export interface ApprovalEditInput {
  subject?: string
  body?: string
  recipients?: string[]
  approve?: boolean
}

const agentBase = (agentId: number): string => `/api/agents/${agentId}`

export const firewallNativeApi = {
  overview: (agentId: number) =>
    apiRequest<FirewallOverview>(`${agentBase(agentId)}/firewall/overview`),

  updateNetworkRules: (agentId: number, rules: FirewallRuleInput[]) =>
    apiRequest<FirewallRuleUpdateResult>(`${agentBase(agentId)}/firewall/network-rules`, {
      method: 'PATCH',
      body: JSON.stringify({ rules }),
    }),

  allowHub: (agentId: number) =>
    apiRequest<FirewallHubAllowResult>(`${agentBase(agentId)}/firewall/allow-hub`, { method: 'POST' }),

  updateProtocolMode: (agentId: number, protocolKey: string, mode: string) =>
    apiRequest<FirewallProtocolResult>(
      `${agentBase(agentId)}/firewall/protocols/${encodeURIComponent(protocolKey)}`,
      { method: 'PATCH', body: JSON.stringify({ mode }) },
    ),

  resetConnector: (agentId: number, connector: string) =>
    apiRequest<Record<string, unknown>>(
      `${agentBase(agentId)}/firewall/connectors/${encodeURIComponent(connector)}`,
      { method: 'DELETE' },
    ),

  editableApproval: (agentId: number, approvalId: string) =>
    apiRequest<EditableApprovalMessage>(
      `${agentBase(agentId)}/approvals/${encodeURIComponent(approvalId)}/editable`,
    ),

  editAndDecide: (agentId: number, approvalId: string, input: ApprovalEditInput) =>
    apiRequest<EditableApprovalResult>(
      `${agentBase(agentId)}/approvals/${encodeURIComponent(approvalId)}/edit-decide`,
      { method: 'POST', body: JSON.stringify(input) },
    ),
}
