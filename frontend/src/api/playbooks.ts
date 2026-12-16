import { apiRequest } from './client'
import type { PlaybookCreateInput, PlaybookLaunchInput, PlaybookOut, TaskOut } from '@/types/muse'

export const playbookApi = {
  list: () => apiRequest<PlaybookOut[]>('/api/playbooks'),
  create: (body: PlaybookCreateInput) =>
    apiRequest<PlaybookOut>('/api/playbooks', { method: 'POST', body: JSON.stringify(body) }),
  remove: (id: number) =>
    apiRequest<{ id: number; deleted: boolean }>(`/api/playbooks/${id}`, { method: 'DELETE' }),
  launch: (id: number, body: PlaybookLaunchInput) =>
    apiRequest<TaskOut[]>(`/api/playbooks/${id}/launch`, { method: 'POST', body: JSON.stringify(body) }),
}
