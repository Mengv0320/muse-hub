import { apiRequest } from './client'

export type NativeSessionAction = 'archive' | 'unarchive' | 'delete'

export interface NativeActivityItem {
  id: string
  title: string
  summary: string
  status: string
  timestamp: string | number | null
  goal_id: string | null
}

export interface NativeSubagentItem {
  id: string
  name: string
  status: string
  role: string
  updated_at: string | number | null
}

export interface NativeSubagentSnapshot {
  items: NativeSubagentItem[]
  status: Record<string, unknown>
}

export interface NativeActivityPayload {
  activity: NativeActivityItem[]
  subagents: NativeSubagentSnapshot
}

export interface NativeGoalOut {
  id: string
  title: string
  subtitle: string
  status: string
  schedule: string
  updated_at: string | number | null
}

export interface NativeSessionResult {
  session_id: string
  action?: NativeSessionAction
  title?: string
  result?: unknown
}

export interface NativeResetResult {
  channel_id: number
  agent_id: number
  archived_session_id: string | null
  reset: boolean
}

export interface NativeGoalDeleteResult {
  id: string
  deleted: boolean
  result?: unknown
}

export const nativeOpsApi = {
  archiveSession: (agentId: number, sessionId: string, action: NativeSessionAction = 'archive') =>
    apiRequest<NativeSessionResult>(
      `/api/agents/${agentId}/meta-sessions/${encodeURIComponent(sessionId)}/archive?action=${action}`,
      { method: 'POST', body: JSON.stringify({ action }) },
    ),
  renameSession: (agentId: number, sessionId: string, title: string) =>
    apiRequest<NativeSessionResult>(
      `/api/agents/${agentId}/meta-sessions/${encodeURIComponent(sessionId)}`,
      { method: 'PATCH', body: JSON.stringify({ title }) },
    ),
  deleteTurn: (agentId: number, body: { message_id: string; session_id?: string | null }) =>
    apiRequest<{ message_id: string; session_id: string | null; result?: unknown }>(
      `/api/agents/${agentId}/meta-sessions/delete-turn`,
      { method: 'POST', body: JSON.stringify(body) },
    ),
  resetSideChat: (channelId: number, agentId: number) =>
    apiRequest<NativeResetResult>(
      `/api/channels/${channelId}/agents/${agentId}/reset-side-chat`,
      { method: 'POST' },
    ),
  activity: (agentId: number, limit = 30) =>
    apiRequest<NativeActivityPayload>(`/api/agents/${agentId}/native-activity?limit=${limit}`),
  goals: (agentId: number) =>
    apiRequest<NativeGoalOut[]>(`/api/agents/${agentId}/native-goals`),
  deleteGoal: (agentId: number, goalId: string) =>
    apiRequest<NativeGoalDeleteResult>(
      `/api/agents/${agentId}/native-goals/${encodeURIComponent(goalId)}`,
      { method: 'DELETE' },
    ),
}
