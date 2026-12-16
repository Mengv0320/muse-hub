import type { MessageOut } from './messages'

export interface ContextItemOut {
  id: number
  channel_id: number
  thread_id: number | null
  agent_id: number | null
  kind: string
  content: string
  trust: string
  source_message_ids: number[]
  superseded_by: number | null
  pinned: boolean
  created_at: string
}
export interface ContextBundleOut {
  channel_id: number
  channel_type: string
  thread_id: number | null
  summary: ContextItemOut | null
  tier1: ContextItemOut[]
  tier2: Record<string, unknown>[]
  tier3: MessageOut[]
}
