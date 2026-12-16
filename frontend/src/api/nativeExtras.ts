import { t as i18nText } from '@/i18n'
import { ApiError, apiRequest, getStoredToken } from '@/api/client'

export interface EmailSettings {
  include_signature: boolean
  background_sync: boolean
  signature: string
  notify_on_new_message?: boolean
  updated_at?: string | null
  [key: string]: unknown
}

export interface EmailOwner {
  id: string
  email_address: string
  confirmed_at?: string | null
  created_at?: string | null
}

export interface EmailSettingsBundle {
  settings: EmailSettings
  owners: EmailOwner[]
}

export interface PairedNode {
  id: string
  name: string
  platform: string
  model: string
  state: string
  online: boolean
  last_seen_at?: string | null
  capabilities: string[]
  commands: string[]
}

export interface VoiceOption {
  id: string
  name: string
  sample_line: string
  description: string
  gender: string
  accent: string
  tone: string
  selected: boolean
}

export interface VoiceProfile {
  voice_id: string
  voice_name: string
  sample_line: string
  available: VoiceOption[]
  errors: Record<string, string>
}

export interface DeviceVoiceBundle {
  nodes: PairedNode[]
  voice: VoiceProfile
}

export interface VoiceSaveResult {
  voice_id: string
  voice_name: string
  saved: boolean
}

export interface BrowserAction {
  cleared?: boolean
  refreshed?: boolean
  task_id?: string
  detail?: string
}

export const nativeExtrasApi = {
  emailSettings: (agentId: number) =>
    apiRequest<EmailSettingsBundle>(`/api/agents/${agentId}/email-settings`),
  updateEmailSettings: (agentId: number, changes: Partial<Pick<EmailSettings, 'include_signature' | 'background_sync' | 'signature'>>) =>
    apiRequest<{ settings: EmailSettings; saved: boolean }>(`/api/agents/${agentId}/email-settings`, {
      method: 'PATCH',
      body: JSON.stringify(changes),
    }),
  revokeEmailOwner: (agentId: number, ownerId: string) =>
    apiRequest<Record<string, unknown>>(
      `/api/agents/${agentId}/email-owners/${encodeURIComponent(ownerId)}`,
      { method: 'DELETE' },
    ),
  deleteEmailMessage: (agentId: number, messageId: string) =>
    apiRequest<Record<string, unknown>>(
      `/api/agents/${agentId}/email-messages/${encodeURIComponent(messageId)}`,
      { method: 'DELETE' },
    ),
  attachmentUrl: (agentId: number, messageId: string, index: number) =>
    `/api/agents/${agentId}/email-messages/${encodeURIComponent(messageId)}/attachments/${index}`,
  deviceVoice: (agentId: number) =>
    apiRequest<DeviceVoiceBundle>(`/api/agents/${agentId}/device-voice`),
  setVoice: (agentId: number, voiceId: string) =>
    apiRequest<VoiceSaveResult>(`/api/agents/${agentId}/voice`, {
      method: 'POST',
      body: JSON.stringify({ voice_id: voiceId }),
    }),
  clearBrowserCookies: (agentId: number) =>
    apiRequest<BrowserAction>(`/api/agents/${agentId}/browser/clear-cookies`, {
      method: 'POST',
    }),
  refreshBrowserEnvironment: (agentId: number, taskId: string) =>
    apiRequest<BrowserAction>(
      `/api/agents/${agentId}/browser-tasks/${encodeURIComponent(taskId)}/refresh-env`,
      { method: 'POST' },
    ),
}

function filenameFromDisposition(header: string | null): string {
  if (!header) return ''
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(header)
  if (utf8) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      return utf8[1]
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(header)
  return plain ? plain[1] : ''
}

export async function downloadEmailAttachment(
  agentId: number,
  messageId: string,
  index: number,
  filename?: string,
): Promise<string> {
  const res = await fetch(nativeExtrasApi.attachmentUrl(agentId, messageId, index), {
    headers: { Authorization: `Bearer ${getStoredToken()}` },
  })
  if (!res.ok) {
    let detail = i18nText("settings.0066", { "0": res.status })
    try {
      const payload = (await res.json()) as { detail?: string }
      if (payload.detail) detail = payload.detail
    } catch {
      // keep fallback message
    }
    throw new ApiError(detail, res.status)
  }
  const blob = await res.blob()
  const name = filename || filenameFromDisposition(res.headers.get('content-disposition')) || `attachment-${index}`
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = name
  anchor.click()
  URL.revokeObjectURL(url)
  return name
}
