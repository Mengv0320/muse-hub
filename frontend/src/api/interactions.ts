import { apiRequest } from './client'
import type {
  InteractionOut,
  PageData,
} from '@/types/muse'

export const interactionApi = {
  list: (status?: string, channelId?: number, page = 1, pageSize = 50) => {
    const q = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
    if (status) q.set('status', status)
    if (channelId) q.set('channel_id', String(channelId))
    return apiRequest<PageData<InteractionOut>>(`/api/interactions?${q.toString()}`)
  },
  respond: (
    id: number,
    body: { action: 'approve' | 'reject' | 'continue' | 'decide'; choice_id?: string; note?: string; pin?: string },
  ) => apiRequest<InteractionOut>(`/api/interactions/${id}/respond`, { method: 'POST', body: JSON.stringify(body) }),
}
