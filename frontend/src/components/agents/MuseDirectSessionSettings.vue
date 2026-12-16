<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import type { ChannelOut, MetaSessionItem } from '@/types/muse'

const props = defineProps<{
  agentId: number | null
  sessionMode: 'side_chat' | 'main' | 'custom'
  proactiveTarget: 'dm' | 'general' | 'selected' | 'off'
  proactiveChannelId: number | null
  museSessionId: string
  channels: ChannelOut[]
}>()

const emit = defineEmits<{
  (e: 'update:sessionMode', val: 'side_chat' | 'main' | 'custom'): void
  (e: 'update:proactiveTarget', val: 'dm' | 'general' | 'selected' | 'off'): void
  (e: 'update:proactiveChannelId', val: number | null): void
  (e: 'update:museSessionId', val: string): void
}>()

const sessions = ref<MetaSessionItem[]>([])
const loading = ref(false)
const err = ref('')
let pullSeq = 0
const groupChannels = computed(() => props.agentId
  ? props.channels.filter((c) => c.channel_type === 'group' && c.members.some((m) => m.agent_id === props.agentId))
  : [])

async function pullOfficialSessions() {
  if (!props.agentId || loading.value) return
  const seq = ++pullSeq
  loading.value = true
  err.value = ''
  try {
    const res = await agentApi.listMetaSessions(props.agentId)
    if (seq !== pullSeq) return
    sessions.value = res.sessions || []
    if (sessions.value.length && !props.museSessionId) {
      emit('update:museSessionId', sessions.value[0].session_id)
    }
  } catch (e) {
    if (seq !== pullSeq) return
    err.value = e instanceof ApiError ? e.message : i18nText("agents.0702")
  } finally {
    if (seq === pullSeq) loading.value = false
  }
}

watch(
  () => props.agentId,
  () => {
    pullSeq += 1
    sessions.value = []
    err.value = ''
    loading.value = false
  },
)
</script>

<template>
  <div class="p-2.5 rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] space-y-2">
    <div class="grid grid-cols-2 gap-2.5">
      <div class="space-y-1">
        <label class="text-[#52525B] font-medium">{{ $t('agents.0703') }}</label>
        <select
          :value="sessionMode"
          class="min-h-10 w-full px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white"
          @change="emit('update:sessionMode', ($event.target as HTMLSelectElement).value as 'side_chat' | 'main' | 'custom')"
        >
          <option value="side_chat">{{ $t('agents.0704') }}</option>
          <option value="main">{{ $t('agents.0705') }}</option>
          <option value="custom">{{ $t('agents.0706') }}</option>
        </select>
      </div>
      <div class="space-y-1">
        <label class="text-[#52525B] font-medium">{{ $t('agents.0707') }}</label>
        <select
          :value="proactiveTarget"
          class="min-h-10 w-full px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white"
          @change="emit('update:proactiveTarget', ($event.target as HTMLSelectElement).value as 'dm' | 'general' | 'selected' | 'off')"
        >
          <option value="dm">{{ $t('agents.0708') }}</option>
          <option value="general">{{ $t('agents.0709') }}</option>
          <option value="selected">{{ $t('agents.0710') }}</option>
          <option value="off">{{ $t('agents.0711') }}</option>
        </select>
      </div>
    </div>

    <div v-if="proactiveTarget === 'selected'" class="space-y-1 pt-1 border-t border-[#F1F1F3]">
      <label class="text-[#52525B] font-medium">{{ $t('agents.0712') }}</label>
      <select
        :value="proactiveChannelId ?? ''"
        class="min-h-10 w-full px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white text-[11px]"
        @change="emit('update:proactiveChannelId', Number(($event.target as HTMLSelectElement).value) || null)"
      >
        <option value="">{{ $t('agents.0713') }}</option>
        <option v-for="c in groupChannels" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
      <p v-if="!groupChannels.length" class="text-[11px] text-[#B45309]">{{ $t('agents.0714') }}</p>
    </div>

    <div v-if="sessionMode === 'custom'" class="space-y-1.5 pt-1 border-t border-[#F1F1F3]">
      <div class="flex items-center justify-between gap-2">
        <span class="text-[11px] text-[#52525B]">{{ $t('agents.0715') }}</span>
        <button v-if="agentId" type="button" :disabled="loading" class="inline-flex min-h-10 items-center gap-1 text-[11px] text-[#2563EB] hover:underline disabled:opacity-40" @click="pullOfficialSessions">
          <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loading }" />{{ loading ? $t('agents.0716') : $t('agents.0717') }}
        </button>
      </div>
      <select
        v-if="sessions.length"
        :value="museSessionId"
        class="min-h-10 w-full px-2.5 py-1.5 rounded-md border border-[#D4D4D8] bg-white text-[11px]"
        @change="emit('update:museSessionId', ($event.target as HTMLSelectElement).value)"
      >
        <option v-for="s in sessions" :key="s.session_id" :value="s.session_id">
          {{ s.is_primary ? $t('agents.0718') : $t('agents.0719') }}{{ s.title }}{{ s.snippet ? ` — ${s.snippet.slice(0, 32)}` : '' }}
        </option>
      </select>
      <input
        :value="museSessionId"
        :placeholder="$t('agents.0887')"
        class="min-h-10 w-full px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white font-mono text-[11px]"
        @input="emit('update:museSessionId', ($event.target as HTMLInputElement).value)"
      />
      <p v-if="err" class="text-[11px] text-[#EF4444]">{{ err }}</p>
    </div>
  </div>
</template>
