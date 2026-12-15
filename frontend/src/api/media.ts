import { apiRequest } from './client'
import type {
  MessageAttachment,
} from '@/types/muse'

export const mediaApi = {
  upload: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return apiRequest<MessageAttachment>('/api/media/upload', { method: 'POST', body: form })
  },
}
