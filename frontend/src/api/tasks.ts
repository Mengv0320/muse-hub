import { apiRequest } from './client'
import type {
  DispatchPreviewOut,
  MuseNativeTaskOut,
  PageData,
  SchedulerPlanOut,
  SchedulerOverviewOut,
  TaskOut,
  TaskReviewInput,
} from '@/types/muse'

export const taskApi = {
  list: (channelId?: number, page = 1, pageSize = 50) => {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
    if (channelId) q.set('channel_id', String(channelId))
    return apiRequest<PageData<TaskOut>>(`/api/tasks?${q.toString()}`)
  },
  detail: (taskId: number) => apiRequest<TaskOut>(`/api/tasks/${taskId}`),
  create: (body: Record<string, unknown>) =>
    apiRequest<TaskOut>('/api/tasks', { method: 'POST', body: JSON.stringify(body) }),
  dispatchPreview: (body: { channel_id: number; required_tags: string[] }) =>
    apiRequest<DispatchPreviewOut>('/api/tasks/dispatch-preview', { method: 'POST', body: JSON.stringify(body) }),
  schedulerPlan: (channelId: number) =>
    apiRequest<SchedulerPlanOut>(`/api/tasks/scheduler-plan?channel_id=${channelId}`),
  schedulerOverview: () => apiRequest<SchedulerOverviewOut>('/api/tasks/scheduler-overview'),
  assign: (taskId: number, assigneeAgentId: number) =>
    apiRequest<TaskOut>(`/api/tasks/${taskId}/assign`, {
      method: 'POST',
      body: JSON.stringify({ assignee_agent_id: assigneeAgentId }),
    }),
  update: (taskId: number, body: Record<string, unknown>) =>
    apiRequest<TaskOut>(`/api/tasks/${taskId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  requeue: (taskId: number, body: { assignee_agent_id?: number | null } = {}) =>
    apiRequest<TaskOut>(`/api/tasks/${taskId}/requeue`, { method: 'POST', body: JSON.stringify(body) }),
  saveCheckpoint: (taskId: number, body: { summary: string; progress?: number; current_step?: string }) =>
    apiRequest<TaskOut>(`/api/tasks/${taskId}/checkpoint`, { method: 'POST', body: JSON.stringify(body) }),
  review: (taskId: number, body: TaskReviewInput) =>
    apiRequest<TaskOut>(`/api/tasks/${taskId}/review`, { method: 'POST', body: JSON.stringify(body) }),
  listMuseNative: (channelId?: number) => {
    const q = channelId ? `?channel_id=${channelId}` : ''
    return apiRequest<{ items: MuseNativeTaskOut[] }>(`/api/tasks/muse-native${q}`)
  },
  controlMuseNative: (agentId: number, jobId: string, action: 'pause' | 'resume' | 'run' | 'delete') =>
    apiRequest<{ ok: boolean }>(`/api/tasks/muse-native/${agentId}/${encodeURIComponent(jobId)}/${action}`, {
      method: 'POST',
    }),
}
