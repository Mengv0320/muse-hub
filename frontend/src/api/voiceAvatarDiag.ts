import { t as i18nText } from '@/i18n'
import { ApiError, apiRequest, getStoredToken } from '@/api/client'

export interface NativeIdentity {
  name: string
  tagline: string
  description: string
  updated_ms: number | null
}

export interface AvatarAsset {
  id: string
  name: string
  kind: string
  selected: boolean
  family?: string
  preview_path?: string
  video_path?: string
  video_loop?: boolean
}

export interface AvatarState {
  revision: number | string | null
  display_id: string
  active_id: string
  source?: string
  features: string[]
  asset_count?: number
  ready_asset_count?: number
  assets: AvatarAsset[]
  updated_ms: number | null
}

export interface ChannelStatusRow {
  provider: string
  label: string
  enabled: boolean
  linked: boolean
  running: boolean
  status: string
  detail: string
}

export interface ChannelsState {
  channels: ChannelStatusRow[]
  updated_ms: number | null
}

export interface ThemeOption {
  id: string
  name: string
  accent: string
  mode: string
}

export interface ThemesState {
  selected_theme_id: string
  order: string[]
  options: ThemeOption[]
}

export interface NativeProfileBundle {
  agent_id: number
  identity: NativeIdentity
  avatar: AvatarState
  channels: ChannelsState
  themes: ThemesState
  errors: Record<string, string>
}

export interface DictationResult {
  agent_id: number
  text: string
  raw: Record<string, unknown>
  sample_rate_hz: number
}

export interface ThemeSaveResult {
  agent_id: number
  theme_id: string
  selected_theme_id: string
  saved: boolean
}

export const MAX_AUDIO_BYTES = 8 * 1024 * 1024
export const SUPPORTED_SAMPLE_RATES = [8000, 16000, 24000, 44100, 48000]

/** Snap a device sample rate onto the closest rate the gateway accepts. */
export function pickSampleRate(deviceRate: number): number {
  if (!Number.isFinite(deviceRate) || deviceRate <= 0) return 16000
  return SUPPORTED_SAMPLE_RATES.reduce((best, rate) =>
    Math.abs(rate - deviceRate) < Math.abs(best - deviceRate) ? rate : best,
  )
}

async function readErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const payload = (await res.json()) as { detail?: string }
    return payload.detail || fallback
  } catch {
    return fallback
  }
}

/** One safe Chinese hint per speech failure code; never echoes upstream text. */
export const SPEECH_MESSAGES: Record<string, string> = {
  text_empty: i18nText("settings.0084"),
  text_too_long: i18nText("settings.0085"),
  voice_invalid: i18nText("settings.0086"),
  agent_missing: i18nText("settings.0087"),
  agent_unavailable: i18nText("settings.0088"),
  muse_auth: i18nText("settings.0089"),
  cancelled: i18nText("settings.0090"),
  upstream_rejected: i18nText("settings.0091"),
  upstream_unavailable: i18nText("settings.0092"),
  timeout: i18nText("settings.0093"),
  network: i18nText("settings.0094"),
  empty_audio: i18nText("settings.0095"),
  not_audio: i18nText("settings.0096"),
  invalid_request: i18nText("settings.0097"),
  forbidden: i18nText("settings.0098"),
  playback_blocked: i18nText("settings.0099"),
  unknown: i18nText("settings.0100"),
}

const SPEECH_STATUS_MESSAGES: Record<number, string> = {
  401: SPEECH_MESSAGES.muse_auth,
  403: SPEECH_MESSAGES.forbidden,
  404: SPEECH_MESSAGES.agent_missing,
  429: i18nText("settings.0101"),
  502: SPEECH_MESSAGES.upstream_unavailable,
  503: SPEECH_MESSAGES.network,
  504: SPEECH_MESSAGES.timeout,
}

/** A speech failure that keeps the Hub status and the reason code for the UI. */
export class SpeakError extends ApiError {
  readonly code: string

  constructor(message: string, status: number, code: string) {
    super(message, status)
    this.name = 'SpeakError'
    this.code = code
  }
}

/** Detect the browser cancellation raised when a request is aborted. */
export function isAbortError(err: unknown): boolean {
  return Boolean(err) && (err as { name?: string }).name === 'AbortError'
}

/** Turn a speech failure into one distinct, user-facing hint. */
export function speechErrorMessage(err: unknown): string {
  if (err instanceof SpeakError) {
    return SPEECH_MESSAGES[err.code] || err.message || SPEECH_MESSAGES.unknown
  }
  if (isAbortError(err)) return SPEECH_MESSAGES.cancelled
  return SPEECH_MESSAGES.unknown
}

async function readSpeakFailure(res: Response): Promise<SpeakError> {
  try {
    const payload = (await res.json()) as { detail?: string; code?: string }
    const code = payload.code || ''
    const message = SPEECH_MESSAGES[code] || SPEECH_STATUS_MESSAGES[res.status] || SPEECH_MESSAGES.unknown
    return new SpeakError(message, res.status, code || 'unknown')
  } catch {
    const message = SPEECH_STATUS_MESSAGES[res.status] || SPEECH_MESSAGES.unknown
    return new SpeakError(message, res.status, 'unknown')
  }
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

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

interface Deferred<T> {
  promise: Promise<T>
  resolve: (value: T) => void
  reject: (err: Error) => void
}

function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void
  let reject!: (err: Error) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

/** One playback handle: the settled promise plus a stop() that releases everything. */
export interface SpeechPlayback {
  /** Resolves when the clip ends; rejects when playback is refused or stopped. */
  finished: Promise<void>
  /** Stop playback and release the object URL, listeners and audio buffer. */
  stop(): void
}

/** Play synthesized speech and expose playback failure instead of swallowing it. */
export function playAudioBlob(blob: Blob, signal?: AbortSignal): SpeechPlayback {
  const url = URL.createObjectURL(blob)
  const audio = new Audio(url)
  const deferred = createDeferred<void>()
  let released = false

  function release(): void {
    if (released) return
    released = true
    audio.removeEventListener('ended', handleEnded)
    audio.removeEventListener('error', handleFailed)
    signal?.removeEventListener('abort', handleStopped)
    audio.pause()
    audio.removeAttribute('src')
    URL.revokeObjectURL(url)
  }
  function handleEnded(): void {
    release()
    deferred.resolve()
  }
  function handleFailed(): void {
    release()
    deferred.reject(new SpeakError(SPEECH_MESSAGES.not_audio, 0, 'not_audio'))
  }
  function handleStopped(): void {
    release()
    deferred.reject(new SpeakError(SPEECH_MESSAGES.cancelled, 0, 'cancelled'))
  }

  audio.addEventListener('ended', handleEnded, { once: true })
  audio.addEventListener('error', handleFailed, { once: true })
  signal?.addEventListener('abort', handleStopped, { once: true })
  try {
    // Browsers reject play() when autoplay is blocked: that is its own failure class.
    Promise.resolve(audio.play()).catch(() => {
      release()
      deferred.reject(new SpeakError(SPEECH_MESSAGES.playback_blocked, 0, 'playback_blocked'))
    })
  } catch {
    release()
    deferred.reject(new SpeakError(SPEECH_MESSAGES.playback_blocked, 0, 'playback_blocked'))
  }
  return { finished: deferred.promise, stop: handleStopped }
}

export async function speakText(
  agentId: number,
  text: string,
  voiceId?: string,
  signal?: AbortSignal,
): Promise<Blob> {
  const payload: Record<string, string> = { text }
  if (voiceId) payload.voice_id = voiceId
  let res: Response
  try {
    res = await fetch(`/api/agents/${agentId}/voice/speak`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${getStoredToken()}`,
      },
      body: JSON.stringify(payload),
      signal,
    })
  } catch (err) {
    if (signal?.aborted || isAbortError(err)) {
      throw new SpeakError(SPEECH_MESSAGES.cancelled, 0, 'cancelled')
    }
    throw new SpeakError(SPEECH_MESSAGES.network, 0, 'network')
  }
  if (!res.ok) throw await readSpeakFailure(res)
  const blob = await res.blob()
  if (!blob.size) throw new SpeakError(SPEECH_MESSAGES.empty_audio, res.status, 'empty_audio')
  const contentType = (res.headers.get('content-type') || blob.type || '').toLowerCase()
  if (!contentType.startsWith('audio/')) {
    throw new SpeakError(SPEECH_MESSAGES.not_audio, res.status, 'not_audio')
  }
  return blob
}

export function transcribeAudio(
  agentId: number,
  audio: Blob,
  sampleRate: number,
): Promise<DictationResult> {
  const form = new FormData()
  form.append('file', audio, 'dictation.webm')
  return apiRequest<DictationResult>(
    `/api/agents/${agentId}/voice/dictation?sample_rate_hz=${pickSampleRate(sampleRate)}`,
    { method: 'POST', body: form },
  )
}

export function nativeProfile(agentId: number): Promise<NativeProfileBundle> {
  return apiRequest<NativeProfileBundle>(`/api/agents/${agentId}/native-profile`)
}

export async function avatarThumbnail(agentId: number, path: string): Promise<Blob> {
  const res = await fetch(
    `/api/agents/${agentId}/avatar-thumbnail?path=${encodeURIComponent(path)}`,
    { headers: { Authorization: `Bearer ${getStoredToken()}` } },
  )
  if (!res.ok) throw new ApiError(await readErrorDetail(res, i18nText("settings.0102")), res.status)
  return res.blob()
}

export async function avatarVideo(agentId: number, path: string): Promise<Blob> {
  const res = await fetch(
    `/api/agents/${agentId}/avatar-video?path=${encodeURIComponent(path)}`,
    { headers: { Authorization: `Bearer ${getStoredToken()}` } },
  )
  if (!res.ok) throw new ApiError(await readErrorDetail(res, i18nText("settings.0103")), res.status)
  return res.blob()
}

export function saveChatTheme(agentId: number, themeId: string): Promise<ThemeSaveResult> {
  return apiRequest<ThemeSaveResult>(`/api/agents/${agentId}/chat-theme`, {
    method: 'POST',
    body: JSON.stringify({ theme_id: themeId }),
  })
}

async function downloadBundle(
  agentId: number,
  path: string,
  fallbackName: string,
  fallbackError: string,
): Promise<string> {
  const res = await fetch(`/api/agents/${agentId}${path}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${getStoredToken()}` },
  })
  if (!res.ok) throw new ApiError(await readErrorDetail(res, fallbackError), res.status)
  const blob = await res.blob()
  const name = filenameFromDisposition(res.headers.get('content-disposition')) || fallbackName
  saveBlob(blob, name)
  return name
}

export function downloadDyiExport(agentId: number): Promise<string> {
  return downloadBundle(agentId, '/diagnostics/dyi-export', 'muse-dyi-export.zip', i18nText("settings.0104"))
}

export function downloadBugReport(agentId: number): Promise<string> {
  return downloadBundle(
    agentId,
    '/diagnostics/bug-report',
    'muse-bug-report.zip',
    i18nText("settings.0105"),
  )
}
