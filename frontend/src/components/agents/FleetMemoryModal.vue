<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { BrainCircuit, Layers, Loader2, RefreshCw, Search, Sparkles, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetMemoryApi, type FleetMemoryAgentResult, type FleetMemoryHit } from '@/api/fleetMemory'
import type { AgentOut } from '@/types/muse'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; agents: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const query = ref('')
const loading = ref(false)
const searched = ref(false)
const groups = ref<FleetMemoryAgentResult[]>([])
const busyKey = ref('')
const filterAgentId = ref<number | null>(null)
const selectedHit = ref<{ group: FleetMemoryAgentResult; hit: FleetMemoryHit } | null>(null)

const directCount = computed(
  () => props.agents.filter((a) => a.transport === 'muse_direct' && a.has_muse_cookie).length,
)
const filterAgents = computed(() => props.agents.filter((a) => a.transport === 'muse_direct' && a.has_muse_cookie))
const totalHits = computed(() => groups.value.reduce((sum, group) => sum + group.hits.length, 0))

interface HighlightPart { text: string; hit: boolean }

function highlight(text: string): HighlightPart[] {
  const needle = query.value.trim().toLowerCase()
  if (!needle) return [{ text, hit: false }]
  const out: HighlightPart[] = []
  const lower = text.toLowerCase()
  let cursor = 0
  while (cursor < text.length) {
    const found = lower.indexOf(needle, cursor)
    if (found < 0) break
    if (found > cursor) out.push({ text: text.slice(cursor, found), hit: false })
    out.push({ text: text.slice(found, found + needle.length), hit: true })
    cursor = found + needle.length
  }
  if (cursor < text.length) out.push({ text: text.slice(cursor), hit: false })
  return out.length ? out : [{ text, hit: false }]
}

function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}

async function runSearch() {
  const q = query.value.trim()
  if (!q || loading.value) return
  loading.value = true
  try {
    const result = await fleetMemoryApi.search(q, filterAgentId.value ? [filterAgentId.value] : undefined, 6)
    groups.value = result.agents
    searched.value = true
    selectedHit.value = null
  } catch (err) {
    toast(err instanceof ApiError ? err.message : i18nText("agents.0546"), 'error')
  } finally {
    loading.value = false
  }
}

async function runMaintenance(agentId: number, action: 'reindex' | 'consolidate') {
  if (busyKey.value) return
  busyKey.value = `${agentId}:${action}`
  try {
    const res = action === 'reindex'
      ? await fleetMemoryApi.reindex(agentId)
      : await fleetMemoryApi.consolidate(agentId)
    toast(`@${res.handle} ${action === 'reindex' ? i18nText("agents.0547") : i18nText("agents.0548")}`, 'success')
    if (searched.value) await runSearch()
  } catch (err) {
    toast(err instanceof ApiError ? err.message : i18nText("agents.0549"), 'error')
  } finally {
    busyKey.value = ''
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen && !searched.value && query.value.trim()) void runSearch()
  },
)

watch(filterAgentId, () => {
  if (searched.value && query.value.trim()) void runSearch()
})
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-0 backdrop-blur-[2px] sm:p-4 animate-fade" @click.self="emit('close')">
    <div class="flex h-[100dvh] w-full max-w-[820px] flex-col overflow-hidden rounded-none border-0 bg-white shadow-2xl dark:bg-[#111113] sm:h-[84vh] sm:rounded-2xl sm:border sm:border-[#EAEAEF] sm:dark:border-[#2A2A31] animate-popover">
      <div class="flex shrink-0 items-center justify-between gap-3 border-b border-[#F1F1F3] px-4 py-3 dark:border-[#2A2A31]">
        <div class="flex min-w-0 items-center gap-2.5">
          <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">
            <BrainCircuit class="h-4 w-4" />
          </div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0550') }}</h2>
            <p class="truncate text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0551') }}{{ directCount }}{{ $t('agents.0552') }}</p>
          </div>
        </div>
        <button :title="$t('vm.0037')" class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] hover:bg-[#E5E6EB] dark:bg-[#1E1F24] dark:text-[#C9CDD4] pressable" @click="emit('close')" :aria-label="$t('vm.0037')">
          <X class="h-4 w-4" />
        </button>
      </div>

      <form class="flex shrink-0 items-center gap-2 border-b border-[#F1F1F3] bg-[#F7F7F8] px-4 py-3 dark:border-[#2A2A31] dark:bg-[#17181C]" @submit.prevent="runSearch">
        <Search class="h-4 w-4 shrink-0 text-[#8A8A93]" />
        <input
          v-model="query"
          type="text"
          maxlength="200"
          :placeholder="$t('agents.0884')"
          class="min-w-0 flex-1 rounded-md border border-[#EAEAEF] bg-white px-3 py-2 text-[13px] text-[#111113] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#E5E6EB]"
          @keydown.enter.prevent="runSearch"
        />
        <select v-model="filterAgentId" :aria-label="$t('agents.0885')" class="min-h-10 shrink-0 rounded-md border border-[#EAEAEF] bg-white px-2 text-[12px] text-[#52525B] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#E5E6EB] sm:min-h-8">
          <option :value="null">{{ $t('agents.0523') }}</option>
          <option v-for="a in filterAgents" :key="a.id" :value="a.id">{{ a.display_name }}</option>
        </select>
        <button
          type="submit"
          :disabled="loading || !query.trim()"
          class="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-[#18181B] px-4 py-2 text-[13px] font-medium text-white shadow-sm hover:bg-[#27272A] disabled:opacity-50"
        >
          <Loader2 v-if="loading" class="h-3.5 w-3.5 animate-spin" />
          <Search v-else class="h-3.5 w-3.5" />
          {{ loading ? $t('agents.0553') : $t('agents.0387') }}
        </button>
      </form>

      <div class="min-h-0 flex-1 overflow-y-auto px-4 py-3 feishu-scroll">
        <div v-if="selectedHit" class="flex h-full flex-col gap-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="min-w-0 text-[12px] text-[#52525B] dark:text-[#C9CDD4]">
              <span class="font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ selectedHit.group.display_name }}</span>
              · @{{ selectedHit.group.handle }} · {{ selectedHit.hit.path || 'memory' }}
            </div>
            <button type="button" class="min-h-10 shrink-0 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] dark:border-[#34343C] dark:text-[#C9CDD4]" @click="selectedHit = null">{{ $t('agents.0554') }}</button>
          </div>
          <div class="min-h-0 flex-1 overflow-y-auto rounded-xl border border-[#EAEAEF] bg-white p-3.5 dark:border-[#2A2A31] dark:bg-[#17181C]">
            <p class="whitespace-pre-wrap break-words text-[13px] leading-relaxed text-[#111113] dark:text-[#E5E6EB]"><template v-for="(part, i) in highlight(selectedHit.hit.snippet)" :key="i"><mark v-if="part.hit" class="rounded bg-[#FEF3C7] px-0.5 text-[#111113]">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></p>
          </div>
          <p class="text-[11px] text-[#8A8A93]">{{ $t('agents.0555') }}{{ selectedHit.hit.score.toFixed(2) }}<span v-if="selectedHit.hit.updated_at">{{ $t('agents.0556') }}{{ selectedHit.hit.updated_at }}</span>{{ $t('agents.0557') }}{{ query.trim() }}{{ $t('agents.0558') }}</p>
        </div>
        <template v-else>
        <div v-if="!searched && !loading" class="flex h-full flex-col items-center justify-center gap-2 text-center text-[#8A8A93] dark:text-[#A9AEB8]">
          <Layers class="h-8 w-8 opacity-60" />
          <p class="text-[13px]">{{ $t('agents.0559') }}</p>
        </div>

        <div v-else class="space-y-3">
          <div
            v-for="group in groups"
            :key="group.agent_id"
            class="overflow-hidden rounded-xl border border-[#F1F1F3] bg-white dark:border-[#2A2A31] dark:bg-[#17181C]"
          >
            <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#F4F4F5] px-3 py-2 dark:border-[#2A2A31]">
              <div class="flex min-w-0 items-center gap-2">
                <span class="truncate text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ group.display_name }}</span>
                <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4]">@{{ group.handle }}</span>
                <span class="shrink-0 text-[10px] text-[#8A8A93]">{{ group.hits.length }}{{ $t('agents.0560') }}</span>
              </div>
              <div class="flex items-center gap-1.5">
                <button
                  :disabled="!!busyKey"
                  class="inline-flex items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] hover:border-[#2563EB] hover:text-[#2563EB] disabled:opacity-40 dark:border-[#34343C] dark:text-[#C9CDD4]"
                  @click="runMaintenance(group.agent_id, 'reindex')"
                >
                  <RefreshCw class="h-3 w-3" :class="{ 'animate-spin': busyKey === `${group.agent_id}:reindex` }" />{{ $t('agents.0561') }}</button>
                <button
                  :disabled="!!busyKey"
                  class="inline-flex items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] hover:border-[#2563EB] hover:text-[#2563EB] disabled:opacity-40 dark:border-[#34343C] dark:text-[#C9CDD4]"
                  @click="runMaintenance(group.agent_id, 'consolidate')"
                >
                  <Sparkles class="h-3 w-3" :class="{ 'animate-pulse': busyKey === `${group.agent_id}:consolidate` }" />{{ $t('agents.0562') }}</button>
              </div>
            </div>

            <div v-if="group.error" class="px-3 py-2 text-[11px] text-[#DC2626] dark:text-[#F87171]">{{ $t('agents.0563') }}{{ group.error }}
            </div>
            <div v-else-if="!group.hits.length" class="px-3 py-3 text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0564') }}</div>
            <ul v-else class="divide-y divide-[#F4F4F5] dark:divide-[#2A2A31]">
              <li v-for="hit in group.hits" :key="`${group.agent_id}-${hit.id || hit.path}-${hit.snippet.slice(0, 12)}`" class="cursor-pointer px-3 py-2 hover:bg-[#F7F7F8] dark:hover:bg-[#1E1F24]" @click="selectedHit = { group, hit }">
                <div class="mb-1 flex flex-wrap items-center gap-1.5">
                  <span class="rounded bg-[#F4F4F5] px-1.5 py-0.5 font-mono text-[10px] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">{{ hit.path || 'memory' }}</span>
                  <span class="text-[10px] text-[#8A8A93]">{{ $t('agents.0555') }}{{ hit.score.toFixed(2) }}</span>
                </div>
                <p class="whitespace-pre-wrap break-words text-[12px] leading-relaxed text-[#52525B] dark:text-[#C9CDD4]"><template v-for="(part, i) in highlight(hit.snippet)" :key="i"><mark v-if="part.hit" class="rounded bg-[#FEF3C7] px-0.5 text-[#111113]">{{ part.text }}</mark><template v-else>{{ part.text }}</template></template></p>
              </li>
            </ul>
          </div>
        </div>
        </template>
      </div>

      <div class="flex shrink-0 items-center justify-between border-t border-[#F1F1F3] bg-[#F7F7F8] px-4 py-2 text-[11px] text-[#8A8A93] dark:border-[#2A2A31] dark:bg-[#17181C] dark:text-[#A9AEB8]">
        <span>{{ $t('agents.0565') }}{{ groups.length }}{{ $t('agents.0566') }}{{ totalHits }}{{ $t('agents.0560') }}</span>
        <span>{{ $t('agents.0567') }}</span>
      </div>
    </div>
  </div>
</template>
