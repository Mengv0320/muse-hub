import { apiRequest } from './client'
import type { OverviewOut } from '@/types/muse'

export const overviewApi = {
  get: () => apiRequest<OverviewOut>('/api/overview'),
}
