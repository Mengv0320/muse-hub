<!-- 挂载点：ChatComposer 语音按钮区；props: agentId/disabled/maxSeconds；emits: transcribed(text), error(message) -->
<template>
  <div class="relative flex shrink-0 items-center">
    <button
      type="button"
      class="flex h-10 min-w-10 sm:h-8 sm:min-w-8 sm:px-2 items-center justify-center gap-1 rounded-xl text-xs transition-colors disabled:opacity-50"
      :class="buttonClass"
      :disabled="disabled || state === 'requesting' || state === 'uploading'"
      :aria-label="label"
      @click="toggle"
    >
      <Loader2
        v-if="state === 'uploading' || state === 'requesting'"
        class="h-4 w-4 animate-spin"
        aria-hidden="true"
      />
      <Square v-else-if="state === 'recording'" class="h-4 w-4" aria-hidden="true" />
      <MicOff v-else-if="disabled" class="h-4 w-4" aria-hidden="true" />
      <Mic v-else class="h-4 w-4" aria-hidden="true" />
      <span class="hidden sm:inline">{{ state === 'idle' ? $t('chat.0239') : label }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Loader2, Mic, MicOff, Square } from 'lucide-vue-next'
import { MAX_AUDIO_BYTES, pickSampleRate, transcribeAudio } from '@/api/voiceAvatarDiag'

const props = withDefaults(
  defineProps<{ agentId: number; channelId?: number; disabled?: boolean; maxSeconds?: number }>(),
  { channelId: 0, disabled: false, maxSeconds: 120 },
)
const emit = defineEmits<{
  (e: 'transcribed', text: string, meta: { agentId: number; channelId: number; requestId: number }): void
  (e: 'error', message: string): void
  (e: 'state-change', payload: { state: RecState; seconds: number }): void
}>()

type RecState = 'idle' | 'requesting' | 'recording' | 'uploading'

const state = ref<RecState>('idle')
const seconds = ref(0)
let recorder: MediaRecorder | null = null
let stream: MediaStream | null = null
let audioContext: AudioContext | null = null
let timer: number | null = null
let activeRate = 16000
type DictationSession = { seq: number; agentId: number; channelId: number }
const session = ref<DictationSession | null>(null)
let sessionSeq = 0

const clock = computed(() => {
  const minutes = String(Math.floor(seconds.value / 60)).padStart(2, '0')
  const rest = String(seconds.value % 60).padStart(2, '0')
  return `${minutes}:${rest}`
})

const label = computed(() => {
  if (state.value === 'recording') return i18nText("chat.0225")
  if (state.value === 'requesting') return i18nText("chat.0226")
  if (state.value === 'uploading') return i18nText("chat.0227")
  return i18nText("chat.0228")
})

const buttonClass = computed(() =>
  state.value === 'recording'
    ? 'bg-[#EF4444] text-white'
    : 'text-[#6E6E77] hover:bg-black/[0.06] hover:text-[#111113] dark:text-[#9A9AA4] dark:hover:bg-white/10 dark:hover:text-white',
)

function clearTimer(): void {
  if (timer !== null) {
    window.clearInterval(timer)
    timer = null
  }
}

function release(): void {
  clearTimer()
  if (recorder && recorder.state !== 'inactive') {
    recorder.ondataavailable = null
    recorder.onstop = null
    recorder.stop()
  }
  recorder = null
  stream?.getTracks().forEach((track) => track.stop())
  stream = null
  if (audioContext) {
    void audioContext.close().catch(() => undefined)
    audioContext = null
  }
}

function describeMicError(error: unknown): string {
  const name = error instanceof DOMException ? error.name : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return i18nText("chat.0229")
  }
  if (name === 'NotFoundError' || name === 'OverconstrainedError') {
    return i18nText("chat.0230")
  }
  if (name === 'NotReadableError' || name === 'AbortError') {
    return i18nText("chat.0231")
  }
  return i18nText("chat.0232")
}

async function finish(blob: Blob): Promise<void> {
  const origin = session.value
  release()
  if (!origin) {
    state.value = 'idle'
    return
  }
  if (!blob.size) {
    state.value = 'idle'
    session.value = null
    emit('error', i18nText("chat.0233"))
    return
  }
  if (blob.size > MAX_AUDIO_BYTES) {
    state.value = 'idle'
    session.value = null
    emit('error', i18nText("chat.0234"))
    return
  }
  state.value = 'uploading'
  try {
    const result = await transcribeAudio(origin.agentId, blob, activeRate)
    if (session.value?.seq !== origin.seq) return
    const text = (result.text || '').trim()
    if (text) {
      emit('transcribed', text, {
        agentId: origin.agentId,
        channelId: origin.channelId,
        requestId: origin.seq,
      })
    }
    else emit('error', i18nText("chat.0235"))
  } catch (error) {
    if (session.value?.seq !== origin.seq) return
    emit('error', error instanceof Error ? error.message : i18nText("chat.0236"))
  } finally {
    if (session.value?.seq === origin.seq) {
      state.value = 'idle'
      seconds.value = 0
      session.value = null
    }
  }
}

function stop(): void {
  const current = recorder
  if (!current || current.state === 'inactive') return
  clearTimer()
  try {
    current.stop()
  } catch {
    release()
    state.value = 'idle'
  }
}

function pickMime(): string | undefined {
  return ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((type) =>
    MediaRecorder.isTypeSupported(type),
  )
}

function openAudioContext(): void {
  try {
    const Context =
      window.AudioContext ??
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (Context) {
      audioContext = new Context()
      activeRate = pickSampleRate(audioContext.sampleRate)
    }
  } catch {
    activeRate = 16000
  }
}

/** Bind the data callback before calling start() so stop() receives dataavailable exactly once. */
function beginRecording(origin: DictationSession): boolean {
  const mime = pickMime()
  try {
    recorder = mime ? new MediaRecorder(stream as MediaStream, { mimeType: mime }) : new MediaRecorder(stream as MediaStream)
  } catch {
    return false
  }
  const chunks: BlobPart[] = []
  const type = recorder.mimeType || mime || 'audio/webm'
  recorder.ondataavailable = (event) => {
    if (event.data.size) chunks.push(event.data)
  }
  recorder.onstop = () => {
    if (session.value?.seq === origin.seq) void finish(new Blob(chunks, { type }))
  }
  try {
    recorder.start()
  } catch {
    return false
  }
  return recorder.state !== 'inactive'
}

async function start(): Promise<void> {
  if (typeof MediaRecorder === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
    emit('error', i18nText("chat.0237"))
    return
  }
  const origin: DictationSession = {
    seq: ++sessionSeq,
    agentId: props.agentId,
    channelId: props.channelId,
  }
  session.value = origin
  state.value = 'requesting'
  let granted: MediaStream
  try {
    granted = await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch (error) {
    if (session.value?.seq !== origin.seq) return
    state.value = 'idle'
    session.value = null
    emit('error', describeMicError(error))
    return
  }
  if (session.value?.seq !== origin.seq) {
    granted.getTracks().forEach((track) => track.stop())
    return
  }
  stream = granted
  openAudioContext()
  if (!beginRecording(origin)) {
    release()
    state.value = 'idle'
    session.value = null
    emit('error', i18nText("chat.0238"))
    return
  }
  state.value = 'recording'
  seconds.value = 0
  timer = window.setInterval(() => {
    seconds.value += 1
    if (seconds.value >= props.maxSeconds) stop()
  }, 1000)
}

function toggle(): void {
  if (state.value === 'recording') stop()
  else if (state.value === 'idle') void start()
}

function resetSession(): void {
  sessionSeq += 1
  session.value = null
  release()
  state.value = 'idle'
  seconds.value = 0
}

watch(
  () => props.disabled,
  (value) => {
    if (value) resetSession()
  },
)

watch(() => [props.agentId, props.channelId] as const, () => {
  // Once submitted, the result belongs to the original draft, not the visible channel.
  if (state.value !== 'uploading') resetSession()
})

watch([state, seconds], ([current, elapsed]) => emit('state-change', { state: current, seconds: elapsed }), { immediate: true })

onBeforeUnmount(() => resetSession())
defineExpose({ start, stop, finish, resetSession, session, state })
</script>
