import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SPEECH_MESSAGES, SpeakError, playAudioBlob, speakText } from '@/api/voiceAvatarDiag'

function responseOf(status: number, contentType: string, body: Blob | object): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => contentType },
    json: async () => body,
    blob: async () => (body instanceof Blob ? body : new Blob([JSON.stringify(body)], { type: contentType })),
  } as unknown as Response
}

const AUDIO_BYTES = new Uint8Array([0x52, 0x49, 0x46, 0x46, 0, 0, 0, 0, 0x57, 0x41, 0x56, 0x45])

class FakeAudio {
  static instances: FakeAudio[] = []
  src: string
  paused = false
  playResult: Promise<void> = Promise.resolve()
  private listeners = new Map<string, Array<() => void>>()

  constructor(src: string) {
    this.src = src
    FakeAudio.instances.push(this)
  }

  addEventListener(type: string, fn: () => void): void {
    this.listeners.set(type, [...(this.listeners.get(type) || []), fn])
  }

  removeEventListener(type: string, fn: () => void): void {
    this.listeners.set(type, (this.listeners.get(type) || []).filter((item) => item !== fn))
  }

  pause(): void {
    this.paused = true
  }

  removeAttribute(): void {
    this.src = ''
  }

  play(): Promise<void> {
    return this.playResult
  }

  emit(type: string): void {
    for (const fn of [...(this.listeners.get(type) || [])]) fn()
  }

  listenerCount(): number {
    return [...this.listeners.values()].reduce((total, list) => total + list.length, 0)
  }
}

describe('原生朗读客户端契约', () => {
  const fetchMock = vi.fn()
  const createObjectURL = vi.fn(() => 'blob:speech')
  const revokeObjectURL = vi.fn()

  beforeEach(() => {
    fetchMock.mockReset()
    createObjectURL.mockClear()
    revokeObjectURL.mockClear()
    FakeAudio.instances = []
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('Audio', FakeAudio)
    URL.createObjectURL = createObjectURL as unknown as typeof URL.createObjectURL
    URL.revokeObjectURL = revokeObjectURL as unknown as typeof URL.revokeObjectURL
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('400 带 JSON 错误体时抛出带 code 的 SpeakError 而不是通用文案', async () => {
    fetchMock.mockResolvedValue(
      responseOf(502, 'application/json', { detail: '上游 Muse 拒绝了这次朗读请求', code: 'upstream_rejected' }),
    )
    const failure = await speakText(3, '你好，测试朗读').catch((err: unknown) => err)
    expect(failure).toBeInstanceOf(SpeakError)
    const error = failure as SpeakError
    expect(error.status).toBe(502)
    expect(error.code).toBe('upstream_rejected')
    expect(error.message).toBe(SPEECH_MESSAGES.upstream_rejected)
    expect(error.message).not.toBe(SPEECH_MESSAGES.unknown)
  })

  it('200 空包按空音频失败处理，不返回可播放 Blob', async () => {
    fetchMock.mockResolvedValue(responseOf(200, 'audio/wav', new Blob([], { type: 'audio/wav' })))
    const failure = await speakText(3, '你好，测试朗读').catch((err: unknown) => err)
    expect(failure).toBeInstanceOf(SpeakError)
    expect((failure as SpeakError).code).toBe('empty_audio')
  })

  it('200 非音频内容不被当成音频', async () => {
    fetchMock.mockResolvedValue(
      responseOf(200, 'application/json', new Blob(['{"ok":false}'], { type: 'application/json' })),
    )
    const failure = await speakText(3, '你好，测试朗读').catch((err: unknown) => err)
    expect((failure as SpeakError).code).toBe('not_audio')
    expect((failure as SpeakError).status).toBe(200)
  })

  it('200 音频正常返回且请求带上 text 与中止信号', async () => {
    const blob = new Blob([AUDIO_BYTES], { type: 'audio/wav' })
    fetchMock.mockResolvedValue(responseOf(200, 'audio/wav', blob))
    const controller = new AbortController()
    const result = await speakText(3, '你好，测试朗读', 'voice-01', controller.signal)
    expect(result.size).toBe(AUDIO_BYTES.length)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/agents/3/voice/speak')
    expect(init.signal).toBe(controller.signal)
    expect(JSON.parse(String(init.body))).toEqual({ text: '你好，测试朗读', voice_id: 'voice-01' })
  })

  it('请求被中止时归为 cancelled 而不是网络失败', async () => {
    const controller = new AbortController()
    controller.abort()
    fetchMock.mockRejectedValue(new DOMException('aborted', 'AbortError'))
    const failure = await speakText(3, '你好', undefined, controller.signal).catch((err: unknown) => err)
    expect((failure as SpeakError).code).toBe('cancelled')
  })

  it('audio.play() 拒绝单独归为 playback_blocked 并释放对象 URL', async () => {
    const originalPlay = FakeAudio.prototype.play
    FakeAudio.prototype.play = () => Promise.reject(new DOMException('blocked', 'NotAllowedError'))
    const playback = playAudioBlob(new Blob([AUDIO_BYTES], { type: 'audio/wav' }))
    FakeAudio.prototype.play = originalPlay
    const failure = await playback.finished.catch((err: unknown) => err)
    const audio = FakeAudio.instances[0]
    expect(failure).toBeInstanceOf(SpeakError)
    expect((failure as SpeakError).code).toBe('playback_blocked')
    expect(audio.paused).toBe(true)
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:speech')
  })

  it('停止播放会 pause、移除监听器并 revoke 对象 URL', async () => {
    const playback = playAudioBlob(new Blob([AUDIO_BYTES], { type: 'audio/wav' }))
    const audio = FakeAudio.instances[0]
    expect(audio.listenerCount()).toBe(2)
    playback.stop()
    expect(audio.paused).toBe(true)
    expect(audio.listenerCount()).toBe(0)
    expect(revokeObjectURL).toHaveBeenCalledTimes(1)
    await expect(playback.finished).rejects.toMatchObject({ code: 'cancelled' })
  })

  it('自然播放结束会释放资源并 resolve', async () => {
    const playback = playAudioBlob(new Blob([AUDIO_BYTES], { type: 'audio/wav' }))
    FakeAudio.instances[0].emit('ended')
    await expect(playback.finished).resolves.toBeUndefined()
    expect(revokeObjectURL).toHaveBeenCalledTimes(1)
  })
})
