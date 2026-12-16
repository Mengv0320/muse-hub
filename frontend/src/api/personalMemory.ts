import { apiRequest } from './client'

export type PersonalMemoryCategory = 'profile' | 'preference' | 'rule' | 'fact'

export interface PersonalMemoryRow {
  id: number
  category: PersonalMemoryCategory
  content: string
  pinned: boolean
  source: string | null
  created_at: string
  updated_at: string
}

export const personalMemoryApi = {
  list: () => apiRequest<{ items: PersonalMemoryRow[]; total: number }>('/api/personal-memories'),
  create: (payload: { category: PersonalMemoryCategory; content: string; pinned?: boolean }) =>
    apiRequest<PersonalMemoryRow>('/api/personal-memories', { method: 'POST', body: JSON.stringify(payload) }),
  update: (id: number, payload: Partial<Pick<PersonalMemoryRow, 'category' | 'content' | 'pinned'>>) =>
    apiRequest<PersonalMemoryRow>(`/api/personal-memories/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  remove: (id: number) =>
    apiRequest<{ id: number }>(`/api/personal-memories/${id}`, { method: 'DELETE' }),
}
