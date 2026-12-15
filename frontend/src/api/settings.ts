import { apiRequest } from './client'
import type {
  NotificationSettingsOut,
} from '@/types/muse'

export const settingsApi = {
  get: () => apiRequest<NotificationSettingsOut>('/api/settings'),
  update: (patch: Partial<NotificationSettingsOut>) =>
    apiRequest<NotificationSettingsOut>('/api/settings', { method: 'PUT', body: JSON.stringify(patch) }),
  updateQuotaYieldThreshold: (threshold: number) =>
    apiRequest<NotificationSettingsOut>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify({ quota_yield_threshold: threshold }),
    }),
  rotateApiKey: () =>
    apiRequest<{ openai_api_key: string; token_type: string }>('/api/settings/rotate-api-key', { method: 'POST' }),
  testWebhook: () =>
    apiRequest<{ delivered: boolean; event_type: string }>('/api/settings/test-webhook', { method: 'POST' }),
  checkNetwork: (proxyUrl?: string) =>
    apiRequest<{
      proxy_used: boolean
      ok: boolean
      targets: Array<{ name: string; ok: boolean; status_code: number | null; latency_ms: number; error: string }>
    }>('/api/settings/check-network', {
      method: 'POST',
      body: JSON.stringify(proxyUrl !== undefined ? { proxy_url: proxyUrl } : {}),
    }),
}
