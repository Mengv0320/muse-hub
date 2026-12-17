import type { AgentTransport } from '@/types/muse'

export const AGENT_HANDLE_RE = /^[a-z0-9][a-z0-9_-]{1,31}$/

export function normalizeAgentHandle(raw: string): string {
  return raw.trim().replace(/^@+/, '').replace(/\s+/g, '-').toLowerCase()
}

export function randomMuseHandle(): string {
  return `muse-${Math.random().toString(36).slice(2, 6)}`
}

export function createAgentFormDefaults() {
  return {
    handle: '',
    displayName: '',
    role: 'worker',
    transport: 'muse_direct' as AgentTransport,
    modelId: 'gpt-4o-mini',
    llmBaseUrl: '',
    llmApiKey: '',
    systemPrompt: '',
    museCookie: '',
    museProxyUrl: '',
    museSessionId: '',
    sessionMode: 'side_chat' as 'side_chat' | 'main' | 'custom',
    proactiveTarget: 'dm' as 'dm' | 'general' | 'selected' | 'off',
    proactiveChannelId: null as number | null,
    approvalPolicy: 'manual' as 'manual' | 'yolo',
  }
}
