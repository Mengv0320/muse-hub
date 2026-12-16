import { t as i18nText } from '@/i18n'

export type PriorityMeta = { label: string; badgeClass: string }

export function priorityMeta(priority?: string | null): PriorityMeta {
  switch (priority) {
    case 'urgent':
      return { label: i18nText('common.0009'), badgeClass: 'bg-[#FEF3F2] text-[#B42318]' }
    case 'high':
      return { label: i18nText('agents.0614'), badgeClass: 'bg-[#FEF3C7] text-[#92400E]' }
    case 'low':
      return { label: i18nText('agents.0610'), badgeClass: 'bg-[#F4F4F5] text-[#8A8A93]' }
    default:
      return { label: i18nText('tasks.0154'), badgeClass: 'bg-[#F4F4F5] text-[#52525B]' }
  }
}

export function runStatusLabel(status?: string | null): string {
  switch (status) {
    case 'queued':
      return i18nText('tasks.0058')
    case 'running':
      return i18nText('agents.0053')
    case 'waiting_approval':
      return i18nText('agents.0054')
    case 'done':
      return i18nText('tasks.0236')
    case 'failed':
      return i18nText('tasks.0339')
    case 'cancelled':
      return i18nText('common.0005')
    default:
      return status || ''
  }
}

export function stepKindLabel(kind?: string | null): string {
  switch (kind) {
    case 'claim':
      return i18nText('common.0099')
    case 'progress':
      return i18nText('common.0100')
    case 'tool':
      return i18nText('common.0101')
    case 'reply':
      return i18nText('common.0102')
    case 'error':
      return i18nText('agents.0105')
    default:
      return kind || ''
  }
}
