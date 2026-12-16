<!-- 子代理实时状态面板（只读）。建议挂载：FleetControlDrawer 的 agent 详情副栏，props: agentId -->
<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-white p-4">
    <header class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <h3 class="text-[13px] font-semibold text-[#111113]">{{ $t('agents.0834') }}</h3>
        <p class="mt-1 text-[12px] text-[#52525B]">{{ summary }}</p>
      </div>
      <button
        type="button"
        class="flex h-10 min-w-10 items-center justify-center rounded-lg border border-[#EAEAEF] text-[#52525B] transition-colors hover:border-[#18181B] hover:text-[#111113] disabled:opacity-40"
        :aria-label="$t('common.0709')"
        :disabled="loading"
        @click="load"
       :title="$t('common.0709')">
        <RefreshCw :size="15" :class="loading ? 'animate-spin' : ''" />
      </button>
    </header>

    <p v-if="error" class="mt-3 rounded-lg bg-[#EAEAEF] px-3 py-2 text-[12px] text-[#111113]">{{ error }}</p>
    <p v-else-if="loading && !data" class="mt-3 text-[12px] text-[#8A8A93]">{{ $t('agents.0835') }}</p>
    <p v-else-if="data?.unsupported" class="mt-3 text-[12px] text-[#8A8A93]">{{ $t('agents.0836') }}</p>
    <p v-else-if="!rows.length" class="mt-3 text-[12px] text-[#8A8A93]">{{ $t('agents.0837') }}</p>

    <ul v-else class="mt-3 space-y-2">
      <li
        v-for="row in rows"
        :key="row.agent_id"
        class="flex items-start gap-2 rounded-lg border border-[#EAEAEF] px-3 py-2"
      >
        <span class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full" :class="dotClass(row.status)"></span>
        <div class="min-w-0 flex-1">
          <p class="truncate text-[12px] font-medium text-[#111113]">
            {{ shortId(row.agent_id) }}
            <span class="font-normal text-[#52525B]">· {{ statusLabel(row.status) }}</span>
          </p>
          <p class="truncate text-[11px] text-[#8A8A93]">{{ rowDetail(row) }}</p>
        </div>
        <span v-if="row.depth" class="shrink-0 text-[11px] text-[#8A8A93]">L{{ row.depth }}</span>
      </li>
    </ul>

    <footer v-if="data && !data.unsupported" class="mt-3 text-[11px] text-[#8A8A93]">{{ $t('agents.0838') }}{{ data.scope || 'descendants' }}
    </footer>
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import { fetchSubagents, type SubagentPayload, type SubagentRow } from '@/api/subagentsBrowser'

const props = defineProps<{ agentId: number }>()

const data = ref<SubagentPayload | null>(null)
const loading = ref(false)
const error = ref('')
let requestSeq = 0

const rows = computed<SubagentRow[]>(() => {
  if (!data.value) return []
  const seen = new Set<string>()
  const merged: SubagentRow[] = []
  for (const row of [...data.value.active, ...data.value.recent]) {
    if (!row?.agent_id || seen.has(row.agent_id)) continue
    seen.add(row.agent_id)
    merged.push(row)
    if (merged.length >= 6) break
  }
  return merged
})

const summary = computed(() => {
  if (error.value) return i18nText("agents.0127")
  if (!data.value) return loading.value ? i18nText("agents.0231") : i18nText("agents.0824")
  if (data.value.unsupported) return i18nText("agents.0825")
  return i18nText("agents.0826", { 0: data.value.active_count, "1": data.value.recent_count })
})

async function load(): Promise<void> {
  const current = ++requestSeq
  loading.value = true
  error.value = ''
  try {
    const payload = await fetchSubagents(props.agentId)
    if (current !== requestSeq) return
    data.value = payload
  } catch (err) {
    if (current !== requestSeq) return
    data.value = null
    error.value = err instanceof Error ? err.message : i18nText("agents.0827")
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

watch(() => props.agentId, () => {
  requestSeq += 1
  data.value = null
  error.value = ''
  loading.value = false
  void load()
})
onMounted(() => void load())

function shortId(id: string): string {
  if (id.length <= 12) return id
  return `${id.slice(0, 6)}…${id.slice(-4)}`
}

function statusLabel(status?: string | null): string {
  const labels: Record<string, string> = {
    completed: i18nText("agents.0701"),
    errored: i18nText("agents.0180"),
    running: i18nText("agents.0293"),
    queued: i18nText("agents.0828"),
    pending: i18nText("agents.0829"),
    active: i18nText("agents.0830"),
  }
  return labels[status || ''] || status || i18nText("agents.0831")
}

function dotClass(status?: string | null): string {
  if (status === 'errored') return 'bg-[#111113]'
  if (status === 'completed') return 'bg-[#52525B]'
  return 'bg-[#8A8A93]'
}

function formatTime(value?: string | number | null): string {
  if (value === null || value === undefined || value === '') return ''
  const numeric = Number(value)
  const date = Number.isFinite(numeric)
    ? new Date(numeric > 1e12 ? numeric : numeric * 1000)
    : new Date(String(value))
  if (Number.isNaN(date.getTime())) return ''
  const hh = String(date.getHours()).padStart(2, '0')
  const mm = String(date.getMinutes()).padStart(2, '0')
  return `${date.getMonth() + 1}/${date.getDate()} ${hh}:${mm}`
}

function rowDetail(row: SubagentRow): string {
  const from = row.parent_agent_id ? i18nText("agents.0832", { 0: shortId(row.parent_agent_id) }) : ''
  const when = formatTime(row.created_at)
  const text = (row.final_response || row.prompt || '').replace(/\s+/g, ' ').trim()
  return [from, when, text].filter(Boolean).join(' · ') || i18nText("agents.0833")
}
</script>
