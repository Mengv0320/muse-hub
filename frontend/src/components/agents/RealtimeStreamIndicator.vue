<!-- 挂载点：CloudSessionsModal.vue 头部/底部状态条｜props: agentId/topic/active；emits: event(RealtimeEvent) / status(StreamStatus) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Radio, WifiOff } from 'lucide-vue-next'
import {
  openAgentRealtimeStream,
  type RealtimeEvent,
  type RealtimeTopic,
  type RealtimeStreamHandle,
  type StreamStatus,
} from '@/api/realtimeSessions'

const props = withDefaults(
  defineProps<{ agentId: number; topic?: RealtimeTopic; active?: boolean }>(),
  { topic: 'activity', active: true },
)
const emit = defineEmits<{
  (e: 'event', event: RealtimeEvent): void
  (e: 'status', status: StreamStatus): void
}>()

const status = ref<StreamStatus>('idle')
const events = ref(0)
const lastKind = ref('')
const lastError = ref('')
let handle: RealtimeStreamHandle | null = null

const tone = computed(() => {
  if (status.value === 'open') return { dot: 'bg-[#34C724]', text: 'text-[#2EA121] dark:text-[#6BD45F]', label: i18nText("agents.0795") }
  if (status.value === 'reconnecting') return { dot: 'bg-[#FF8800]', text: 'text-[#B25C00] dark:text-[#FFB65C]', label: i18nText("agents.0796") }
  if (status.value === 'closed') return { dot: 'bg-[#F54A45]', text: 'text-[#D83931] dark:text-[#FF7B72]', label: i18nText("agents.0797") }
  return { dot: 'bg-[#C9CDD4]', text: 'text-[#8F959E] dark:text-[#A9AEB8]', label: i18nText("agents.0798") }
})

function stop() {
  handle?.close()
  handle = null
}

function start() {
  stop()
  events.value = 0
  lastKind.value = ''
  lastError.value = ''
  if (!props.active || !props.agentId) {
    status.value = 'idle'
    return
  }
  handle = openAgentRealtimeStream(props.agentId, {
    topic: props.topic,
    onStatus: (value) => {
      status.value = value
      emit('status', value)
    },
    onEvent: (event) => {
      events.value += 1
      lastKind.value = event.kind
      emit('event', event)
    },
    onError: (message) => {
      lastError.value = message
    },
  })
}

watch(() => [props.agentId, props.topic, props.active] as const, start, { immediate: true })
onBeforeUnmount(stop)
</script>

<template>
  <div class="flex min-w-0 items-center gap-2 rounded-lg bg-[#F5F6F7] px-2.5 py-1.5 dark:bg-[#2A2F36]">
    <span class="relative flex h-2 w-2 shrink-0">
      <span v-if="status === 'open'" class="absolute inline-flex h-full w-full animate-ping rounded-full opacity-60" :class="tone.dot" />
      <span class="relative inline-flex h-2 w-2 rounded-full" :class="tone.dot" />
    </span>
    <WifiOff v-if="status === 'closed'" class="h-3.5 w-3.5 shrink-0 text-[#D83931] dark:text-[#FF7B72]" />
    <Radio v-else class="h-3.5 w-3.5 shrink-0 text-[#646A73] dark:text-[#C9CDD4]" />
    <span class="truncate text-[11px] font-medium" :class="tone.text">{{ tone.label }}</span>
    <span v-if="lastError && status !== 'open'" class="truncate text-[11px] text-[#8F959E] dark:text-[#A9AEB8]">{{ lastError }}</span>
    <span v-else class="truncate text-[11px] text-[#8F959E] dark:text-[#A9AEB8]">
      {{ events }}{{ $t('agents.0799') }}{{ lastKind ? ` · ${lastKind}` : '' }}
    </span>
  </div>
</template>
