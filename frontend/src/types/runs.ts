export interface AgentRunStepOut {
  id: number
  run_id: number
  step_no: number
  kind: string
  detail: Record<string, unknown>
  created_at: string
}
export interface AgentRunOut {
  id: number
  channel_id: number
  trigger_message_id: number
  task_id: number | null
  agent_id: number
  trigger_type: string
  status: string
  hop_count: number
  error_detail: string | null
  started_at: string | null
  finished_at: string | null
  created_at: string
  steps: AgentRunStepOut[]
}
export interface LiveRunStepOut {
  id: number
  step_no: number
  kind: string
  detail: Record<string, unknown>
  created_at: string | null
}
export interface LiveRunItemOut {
  run_id: number
  agent_id: number
  handle: string
  status: string
  queue_position?: number
  current_step: string
  started_at: string | null
  elapsed_seconds: number
  stalled: boolean
  browser_url: string | null
  browser_title: string | null
  recent_steps: LiveRunStepOut[]
}
