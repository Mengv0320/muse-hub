<!-- 挂载点：OverviewView 主面板「灵感卡片」区（建议放在动态/目标卡片下方）；props: { agents?: AgentOut[] }；emits: (toast: { text, tone }) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { AlertCircle, ChevronRight, Loader2, Play, RefreshCw, Sparkles } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import {
  spacesIdeasApi,
  type FleetIdeaCards,
  type IdeaCard,
  type IdeaCardDetail,
} from '@/api/spacesIdeas'
import type { AgentOut } from '@/types/agents'

const props = defineProps<{ agents?: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const items = ref<IdeaCard[]>([])
const failed = ref<FleetIdeaCards['failed']>([])
const loading = ref(false)
const error = ref('')
const agentFilter = ref(0)
const selected = ref<IdeaCard | null>(null)
const detail = ref<IdeaCardDetail | null>(null)
const detailLoading = ref(false)
const executing = ref('')

const agentOptions = computed(() => {
  const seen = new Map<number, string>()
  for (const agent of props.agents ?? []) seen.set(agent.id, agent.display_name || agent.handle)
  for (const card of items.value) {
    if (card.agent_id && !seen.has(card.agent_id)) seen.set(card.agent_id, card.handle || `#${card.agent_id}`)
  }
  return [...seen].map(([id, label]) => ({ id, label }))
})

const selectedPrompt = computed(() => {
  const raw = detail.value?.card?.prompt
  return typeof raw === 'string' && raw.trim() ? raw : selected.value?.prompt || ''
})

function fail(message: string): void {
  error.value = message
  emit('toast', { text: message, tone: 'error' })
}

async function load(): Promise<void> {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const payload = await spacesIdeasApi.listFleetIdeaCards(agentFilter.value || undefined)
    items.value = payload.items
    failed.value = payload.failed
  } catch (err) {
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0001"))
  } finally {
    loading.value = false
  }
}

async function openCard(card: IdeaCard): Promise<void> {
  selected.value = card
  detail.value = null
  if (!card.agent_id) return
  detailLoading.value = true
  try {
    detail.value = await spacesIdeasApi.ideaCard(card.agent_id, card.id)
  } catch (err) {
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0002"))
  } finally {
    detailLoading.value = false
  }
}

async function execute(card: IdeaCard): Promise<void> {
  if (!card.agent_id || executing.value) return
  executing.value = card.id
  try {
    await spacesIdeasApi.executeIdeaCard(card.agent_id, card.id)
    emit('toast', { text: i18nText("tasks.0003", { 0: card.title }), tone: 'success' })
  } catch (err) {
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0004"))
  } finally {
    executing.value = ''
  }
}

watch(agentFilter, () => {
  selected.value = null
  detail.value = null
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="rounded-2xl border border-[#EAEAEF] bg-white p-4">
    <header class="mb-3 flex flex-wrap items-center gap-2">
      <Sparkles class="h-4 w-4 text-[#6E6E77]" />
      <h3 class="text-[13px] font-semibold text-[#111113]">{{ $t('tasks.0005') }}</h3>
      <span class="text-[11px] text-[#8A8A93]">
        {{ loading ? $t('tasks.0006') : $t('tasks.0007', { 0: items.length }) }}
        <template v-if="failed.length"> · {{ failed.length }}{{ $t('tasks.0008') }}</template>
      </span>
      <div class="ml-auto flex items-center gap-1.5">
        <select
          v-model.number="agentFilter"
          class="h-8 rounded-xl border border-[#E4E4E8] bg-white px-2.5 text-xs text-[#111113] outline-none"
        >
          <option :value="0">{{ $t('tasks.0009') }}</option>
          <option v-for="agent in agentOptions" :key="agent.id" :value="agent.id">{{ agent.label }}</option>
        </select>
        <button
          :title="$t('agents.0162')"
          class="pressable flex h-8 w-8 items-center justify-center rounded-xl bg-[#F4F4F5] text-[#6E6E77] hover:bg-[#EAEAEF] hover:text-[#111113]"
          :disabled="loading"
          @click="load"
         :aria-label="$t('agents.0162')">
          <Loader2 v-if="loading" class="h-3.5 w-3.5 animate-spin" />
          <RefreshCw v-else class="h-3.5 w-3.5" />
        </button>
      </div>
    </header>

    <p v-if="error" class="mb-2 flex items-center gap-1 text-[11px] text-[#DC2626]">
      <AlertCircle class="h-3.5 w-3.5" />{{ error }}
    </p>

    <div v-if="!items.length && !loading" class="rounded-xl bg-[#F7F7F8] p-4 text-center text-[11.5px] text-[#8A8A93]">{{ $t('tasks.0010') }}</div>

    <div v-else class="feishu-scroll flex gap-2.5 overflow-x-auto pb-1">
      <button
        v-for="card in items"
        :key="`${card.agent_id}-${card.id}`"
        class="pressable w-[232px] shrink-0 rounded-xl border p-3 text-left transition-colors"
        :class="selected?.id === card.id && selected?.agent_id === card.agent_id
          ? 'border-[#18181B] bg-[#F7F7F8]'
          : 'border-[#EAEAEF] bg-white hover:border-[#D0D0D8]'"
        @click="openCard(card)"
      >
        <span class="mb-1 inline-block text-[10px] font-medium text-[#8A8A93]">
          {{ card.section_title || $t('tasks.0011') }}
        </span>
        <p class="line-clamp-2 text-[12.5px] font-medium text-[#111113]">{{ card.title }}</p>
        <p class="mt-1 line-clamp-2 text-[11px] text-[#6E6E77]">{{ card.summary || card.prompt }}</p>
        <span class="mt-2 flex items-center justify-between text-[10px] text-[#8A8A93]">
          <span class="truncate">{{ card.display_name || card.handle || 'Muse' }}</span>
          <ChevronRight class="h-3 w-3" />
        </span>
      </button>
    </div>

    <div v-if="selected" class="mt-3 rounded-xl bg-[#F7F7F8] p-3">
      <div class="flex items-center gap-2">
        <p class="min-w-0 flex-1 truncate text-[12.5px] font-medium text-[#111113]">{{ selected.title }}</p>
        <button
          class="pressable flex h-8 items-center gap-1.5 rounded-xl bg-[#18181B] px-3 text-xs font-medium text-white hover:bg-[#27272A] disabled:opacity-50"
          :disabled="executing === selected.id"
          @click="execute(selected)"
        >
          <Loader2 v-if="executing === selected.id" class="h-3.5 w-3.5 animate-spin" />
          <Play v-else class="h-3.5 w-3.5" />{{ $t('tasks.0012') }}</button>
      </div>
      <p v-if="detailLoading" class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('tasks.0013') }}</p>
      <p v-else class="mt-2 whitespace-pre-wrap break-words text-[11.5px] leading-relaxed text-[#52525B]">
        {{ selectedPrompt || selected.summary || $t('tasks.0014') }}
      </p>
    </div>
  </section>
</template>
