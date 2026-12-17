import { apiRequest } from './client'
import type {
  AgentCreated,
  AgentHealthResultOut,
  AgentMuseInviteOut,
  AgentMuseInviteRowOut,
  AgentMuseQuotaOut,
  AgentMuseQuotaRowOut,
  AgentOut,
  AgentTokenOut,
  LlmTestOut,
  LlmTestRequest,
  MetaSessionItem,
  PageData,
} from '@/types/muse'

export interface FailoverTasksOut {
  reassigned_count: number
  skipped_count: number
  task_ids: number[]
}

export const agentApi = {
  list: (page = 1, pageSize = 100) =>
    apiRequest<PageData<AgentOut>>(`/api/agents?page=${page}&page_size=${pageSize}`),
  create: (body: Record<string, unknown>) =>
    apiRequest<AgentCreated>('/api/agents', { method: 'POST', body: JSON.stringify(body) }),
  update: (id: number, body: Record<string, unknown>) =>
    apiRequest<AgentOut>(`/api/agents/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  testLlm: (body: LlmTestRequest) =>
    apiRequest<LlmTestOut>('/api/agents/test-llm', { method: 'POST', body: JSON.stringify(body) }),
  updateMuseCredentials: (id: number, body: Record<string, unknown>) =>
    apiRequest<AgentOut>(`/api/agents/${id}/muse-credentials`, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),
  rotateToken: (id: number) =>
    apiRequest<AgentTokenOut>(`/api/agents/${id}/rotate-token`, { method: 'POST' }),
  promptPreview: (id: number, channelId?: number) =>
    apiRequest<{ agent_id: number; prompt: string }>(
      `/api/agents/${id}/prompt-preview${channelId ? `?channel_id=${channelId}` : ''}`,
    ),
  remove: (id: number) => apiRequest<{ id: number; deleted: boolean }>(`/api/agents/${id}`, { method: 'DELETE' }),
  healthCheck: (autoRefresh = true) =>
    apiRequest<{ results: AgentHealthResultOut[]; checked: number }>('/api/agents/health-check', {
      method: 'POST',
      body: JSON.stringify({ auto_refresh: autoRefresh }),
    }),
  getMuseQuota: (id: number) =>
    apiRequest<AgentMuseQuotaOut>(`/api/agents/${id}/muse-quota`),
  listMuseQuotas: () =>
    apiRequest<AgentMuseQuotaRowOut[]>('/api/agents/muse-quotas'),
  getMuseInvite: (id: number) =>
    apiRequest<AgentMuseInviteOut>(`/api/agents/${id}/muse-invite`),
  generateMuseInvite: (id: number) =>
    apiRequest<AgentMuseInviteOut>(`/api/agents/${id}/muse-invite/generate`, { method: 'POST' }),
  listMuseInvites: () =>
    apiRequest<AgentMuseInviteRowOut[]>('/api/agents/muse-invites'),
  listMetaSessions: (id: number) =>
    apiRequest<{ agent_id: number; sessions: MetaSessionItem[] }>(`/api/agents/${id}/meta-sessions`),
  failoverTasks: (id: number) =>
    apiRequest<FailoverTasksOut>(`/api/agents/${id}/failover-tasks`, { method: 'POST' }),
}
