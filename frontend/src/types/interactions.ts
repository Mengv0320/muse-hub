export interface InteractionChoice {
  choice_id: string
  label: string
  kind?: string | null
  scope?: string | Record<string, unknown> | null
}
export interface InteractionOut {
  id: number
  channel_id: number
  message_id: number
  task_id: number | null
  agent_id: number
  kind: 'approval' | 'external_action' | 'muse_native_approval'
  external_approval_id: string | null
  choices: InteractionChoice[]
  title: string
  description: string
  action_url: string | null
  status: 'pending' | 'approved' | 'rejected' | 'continued' | 'expired'
  decision_choice: string | null
  decision_note: string | null
  expires_at: string
  resolved_by: string | null
  resolved_at: string | null
  created_at: string
}
