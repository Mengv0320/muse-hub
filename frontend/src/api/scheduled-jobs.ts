import { apiRequest } from './client'
import type {
  PageData,
  ScheduledJobOut,
} from '@/types/muse'

export const scheduledJobApi = {
  list: (channelId?: number) =>
    apiRequest<PageData<ScheduledJobOut>>(
      `/api/scheduled-jobs?page=1&page_size=50${channelId ? `&channel_id=${channelId}` : ''}`,
    ),
  create: (body: Record<string, unknown>) =>
    apiRequest<ScheduledJobOut>('/api/scheduled-jobs', { method: 'POST', body: JSON.stringify(body) }),
  update: (jobId: number, body: Record<string, unknown>) =>
    apiRequest<ScheduledJobOut>(`/api/scheduled-jobs/${jobId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  runNow: (jobId: number) =>
    apiRequest<ScheduledJobOut>(`/api/scheduled-jobs/${jobId}/run-now`, { method: 'POST' }),
  remove: (jobId: number) =>
    apiRequest<{ id: number; deleted: boolean }>(`/api/scheduled-jobs/${jobId}`, { method: 'DELETE' }),
}
