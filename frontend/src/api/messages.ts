import { apiRequest } from './client'
import type {
  MessageOut,
} from '@/types/muse'

export const messageApi = {
  choose: (messageId: number, option: string, widgetId?: string | null) =>
    apiRequest<MessageOut>(`/api/messages/${messageId}/choose`, {
      method: 'POST',
      body: JSON.stringify({ option, widget_id: widgetId ?? null }),
    }),
  remove: (messageId: number) =>
    apiRequest<{ id: number; deleted: boolean }>(`/api/messages/${messageId}`, { method: 'DELETE' }),
}
