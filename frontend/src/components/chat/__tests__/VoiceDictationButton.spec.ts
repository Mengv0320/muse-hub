import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import VoiceDictationButton from '@/components/chat/VoiceDictationButton.vue'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import type { AgentOut, ChannelOut } from '@/types/muse'

const transcribeAudio = vi.fn()

vi.mock('@/api/voiceAvatarDiag', () => ({
  MAX_AUDIO_BYTES: 8 * 1024 * 1024,
  pickSampleRate: () => 16000,
  transcribeAudio: (...args: unknown[]) => transcribeAudio(...args),
}))

class FakeRecorder {
  static instances: FakeRecorder[] = []
  static isTypeSupported = () => true
  state: 'inactive' | 'recording' = 'inactive'
  mimeType = 'audio/webm'
  ondataavailable: ((event: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  starts = 0
  stops = 0
  constructor() {
    FakeRecorder.instances.push(this)
  }
  start(): void {
    this.starts += 1
    this.state = 'recording'
  }
  stop(): void {
    this.stops += 1
    this.state = 'inactive'
    this.ondataavailable?.({ data: new Blob([new Uint8Array([1, 2, 3])], { type: this.mimeType }) })
    this.onstop?.()
  }
}

function fakeStream() {
  const track = { stop: vi.fn() }
  return { track, stream: { getTracks: () => [track] } as unknown as MediaStream }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

const originalStart = FakeRecorder.prototype.start

describe('VoiceDictationButton 录音链路', () => {
  let getUserMedia: ReturnType<typeof vi.fn>

  beforeEach(() => {
    FakeRecorder.instances = []
    transcribeAudio.mockReset()
    transcribeAudio.mockResolvedValue({ text: '你好' })
    getUserMedia = vi.fn()
    vi.stubGlobal('MediaRecorder', FakeRecorder)
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia },
    })
  })

  afterEach(() => {
    FakeRecorder.prototype.start = originalStart
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('点击按钮真正启动录音，停止后上传并释放麦克风', async () => {
    const { stream, track } = fakeStream()
    getUserMedia.mockResolvedValue(stream)
    const wrapper = mount(VoiceDictationButton, { props: { agentId: 3, channelId: 9 } })

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(getUserMedia).toHaveBeenCalledTimes(1)
    expect(FakeRecorder.instances).toHaveLength(1)
    expect(FakeRecorder.instances[0].starts).toBe(1)
    expect(FakeRecorder.instances[0].state).toBe('recording')
    expect(track.stop).not.toHaveBeenCalled()

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(FakeRecorder.instances[0].stops).toBe(1)
    expect(transcribeAudio).toHaveBeenCalledTimes(1)
    expect(transcribeAudio.mock.calls[0][0]).toBe(3)
    expect((transcribeAudio.mock.calls[0][1] as Blob).size).toBeGreaterThan(0)
    expect(track.stop).toHaveBeenCalledTimes(1)
    const events = wrapper.emitted('transcribed') as unknown[][]
    expect(events[0][1]).toEqual({ agentId: 3, channelId: 9, requestId: 1 })
  })

  it('上传期间换频道，转写只追加到原草稿且不自动发送', async () => {
    const pending = deferred<{ text: string }>()
    transcribeAudio.mockReturnValue(pending.promise)
    getUserMedia.mockResolvedValue(fakeStream().stream)
    const channel = (id: number) => ({ id, name: String(id), channel_type: 'group' } as ChannelOut)
    const wrapper = mount(ChatComposer, { props: {
      channel: channel(1), channelMembers: [{ id: 7, transport: 'muse_direct' } as AgentOut],
    } })
    const mic = wrapper.getComponent(VoiceDictationButton).get('button')
    await mic.trigger('click')
    await flushPromises()
    await mic.trigger('click')
    await wrapper.get('textarea').setValue('原稿')
    await wrapper.setProps({ channel: channel(2), channelMembers: [] })
    await wrapper.get('textarea').setValue('另一条')
    pending.resolve({ text: '补充' })
    await flushPromises()
    expect(wrapper.get('textarea').element.value).toBe('另一条')
    await wrapper.setProps({ channel: channel(1) })
    expect(wrapper.get('textarea').element.value).toBe('原稿补充')
    expect(wrapper.emitted('send')).toBeUndefined()
    wrapper.unmount()
  })

  it('权限被拒绝时不创建录音器且不进入录音状态', async () => {
    getUserMedia.mockRejectedValue(new DOMException('denied', 'NotAllowedError'))
    const wrapper = mount(VoiceDictationButton, { props: { agentId: 1, channelId: 1 } })

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(FakeRecorder.instances).toHaveLength(0)
    expect((wrapper.vm as unknown as { state: string }).state).toBe('idle')
    expect(String((wrapper.emitted('error') as unknown[][])[0][0])).toContain('麦克风权限被拒绝')
    expect(transcribeAudio).not.toHaveBeenCalled()
  })

  it('recorder.start 抛错时释放轨道并报错', async () => {
    const { stream, track } = fakeStream()
    getUserMedia.mockResolvedValue(stream)
    FakeRecorder.prototype.start = function start(this: FakeRecorder) {
      throw new DOMException('bad', 'InvalidStateError')
    }
    const wrapper = mount(VoiceDictationButton, { props: { agentId: 1, channelId: 2 } })

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(track.stop).toHaveBeenCalledTimes(1)
    expect((wrapper.vm as unknown as { state: string }).state).toBe('idle')
    expect((wrapper.emitted('error') as unknown[][]).length).toBe(1)
  })

  it('授权等待期间切换频道，迟到的授权不启动旧录音', async () => {
    const pending = deferred<MediaStream>()
    getUserMedia.mockReturnValue(pending.promise)
    const { stream, track } = fakeStream()
    const wrapper = mount(VoiceDictationButton, { props: { agentId: 1, channelId: 4 } })

    await wrapper.find('button').trigger('click')
    await flushPromises()
    await wrapper.setProps({ channelId: 5 })
    pending.resolve(stream)
    await flushPromises()

    expect(FakeRecorder.instances).toHaveLength(0)
    expect(track.stop).toHaveBeenCalledTimes(1)
    expect((wrapper.vm as unknown as { state: string }).state).toBe('idle')
  })

  it('录音期间切换频道立即释放麦克风且不回写草稿', async () => {
    const { stream, track } = fakeStream()
    getUserMedia.mockResolvedValue(stream)
    const wrapper = mount(VoiceDictationButton, { props: { agentId: 1, channelId: 6 } })

    await wrapper.find('button').trigger('click')
    await flushPromises()
    await wrapper.setProps({ channelId: 7 })
    await flushPromises()

    expect(track.stop).toHaveBeenCalledTimes(1)
    expect(wrapper.emitted('transcribed')).toBeFalsy()
    expect((wrapper.vm as unknown as { state: string }).state).toBe('idle')
  })
})
