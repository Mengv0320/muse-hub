<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { BadgeCheck, Clock3, Coins, Gauge, RefreshCw, Users, X, Zap } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import AgentQuotaDetail from '@/components/agents/AgentQuotaDetail.vue'
import type { AgentMuseQuotaRowOut } from '@/types/muse'
import {
  formatResetDate,
  formatTokenAmount,
  quotaLevel,
  quotaPercent,
  remainingPercent,
} from '@/utils/quota'

const props = defineProps<{ open: boolean; initialAgentId?: number | null }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const rows = ref<AgentMuseQuotaRowOut[]>([])
const loading = ref(false)
const error = ref('')
const selectedId = ref<number | null>(null)
const refreshingIds = ref<number[]>([])
const batch = ref({ active: false, done: 0, total: 0 })
const updatedAt = ref<Date | null>(null)
const sortMode = ref<'dispatch' | 'risk'>('dispatch')
let loadSeq = 0

const validRows = computed(() => rows.value.filter((row) => row.ok && row.quota))
const dispatchReadyCount = computed(() =>
  validRows.value.filter((row) => {
    const remaining = remainingPercent(row.quota)
    return (remaining !== null && remaining >= 20) || (row.quota?.topup_balance ?? 0) > 0
  }).length,
)
const quotaRiskCount = computed(() =>
  validRows.value.filter((row) => {
    const remaining = remainingPercent(row.quota)
    return remaining !== null && remaining < 20
  }).length,
)
const sortedRows = computed(() =>
  [...rows.value].sort((a, b) => {
    if (sortMode.value === 'dispatch') {
      return (remainingPercent(b.quota) ?? -1) - (remainingPercent(a.quota) ?? -1)
    }
    return (quotaPercent(b.quota) ?? -1) - (quotaPercent(a.quota) ?? -1)
  }),
)
const selectedRow = computed(() => rows.value.find((row) => row.agent_id === selectedId.value) ?? null)
const averageUsed = computed(() => {
  const values = validRows.value.map((row) => quotaPercent(row.quota)).filter((value): value is number => value !== null)
  if (!values.length) return null
  return Math.round((values.reduce((sum, value) => sum + value, 0) / values.length) * 10) / 10
})
const topupBalance = computed<number | null>(() =>
  validRows.value.length
    ? validRows.value.reduce((sum, row) => sum + (row.quota?.topup_balance ?? 0), 0)
    : null,
)
const failedCount = computed(() => rows.value.filter((row) => !row.ok).length)
const nextResetDate = computed(() => {
  const timestamps = validRows.value
    .map((row) => row.quota?.resets_at)
    .filter((value): value is number => typeof value === 'number')
  return timestamps.length ? formatResetDate(Math.min(...timestamps)) : '—'
})

function rowLevel(row: AgentMuseQuotaRowOut) {
  return row.ok && row.quota
    ? quotaLevel(quotaPercent(row.quota))
    : { text: i18nText("agents.0180"), badge: 'bg-[#FEF2F2] text-[#B91C1C]', bar: 'bg-[#EF4444]' }
}

function rowRemaining(row: AgentMuseQuotaRowOut): string {
  const value = remainingPercent(row.quota)
  return value === null ? '—' : String(value)
}

function rowPercent(row: AgentMuseQuotaRowOut): number {
  return Math.min(100, Math.max(0, quotaPercent(row.quota) ?? 0))
}

function updateRow(agentId: number, next: AgentMuseQuotaRowOut) {
  const index = rows.value.findIndex((row) => row.agent_id === agentId)
  if (index >= 0) rows.value.splice(index, 1, next)
}

async function load() {
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const data = await agentApi.listMuseQuotas()
    if (seq !== loadSeq) return
    rows.value = data
    updatedAt.value = new Date()
    const preferred = props.initialAgentId
    selectedId.value = preferred && data.some((row) => row.agent_id === preferred)
      ? preferred
      : data.find((row) => row.ok && row.quota)?.agent_id ?? data[0]?.agent_id ?? null
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof ApiError ? err.message : i18nText("agents.0181")
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function clearRefreshing(ids: number[]) {
  const remove = new Set(ids)
  refreshingIds.value = refreshingIds.value.filter((id) => !remove.has(id))
}

async function fetchQuota(row: AgentMuseQuotaRowOut) {
  try {
    const quota = await agentApi.getMuseQuota(row.agent_id)
    updateRow(row.agent_id, { ...row, ok: true, error_code: null, quota })
  } catch (err) {
    const errorCode = err instanceof ApiError && err.status === 401 ? 'cookie_expired' : 'upstream_error'
    updateRow(row.agent_id, { ...row, ok: false, error_code: errorCode, quota: null })
  }
}

async function refreshOne(row: AgentMuseQuotaRowOut) {
  if (refreshingIds.value.includes(row.agent_id)) return
  refreshingIds.value = [...refreshingIds.value, row.agent_id]
  try {
    await fetchQuota(row)
  } finally {
    clearRefreshing([row.agent_id])
  }
}

async function refreshAll() {
  if (batch.value.active) return
  const targets = rows.value.filter((row) => !refreshingIds.value.includes(row.agent_id))
  const ids = targets.map((row) => row.agent_id)
  batch.value = { active: true, done: 0, total: targets.length }
  refreshingIds.value = [...refreshingIds.value, ...ids]
  try {
    for (const row of targets) {
      await fetchQuota(row)
      batch.value = { active: true, done: batch.value.done + 1, total: batch.value.total }
    }
  } finally {
    clearRefreshing(ids)
    batch.value = { active: false, done: 0, total: 0 }
  }
}

function updatedLabel(): string {
  return updatedAt.value ? updatedAt.value.toLocaleTimeString('zh-CN', { hour12: false }) : '—'
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) load()
  },
  { immediate: true },
)

watch(
  () => props.initialAgentId,
  (agentId) => {
    if (props.open && agentId) selectedId.value = agentId
  },
)
</script>

<template>
  <div v-if="open" class="fixed inset-0 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-4 z-50 animate-fade" @click.self="emit('close')">
    <div class="w-full max-w-[1040px] h-[100dvh] sm:h-[88vh] rounded-none sm:rounded-2xl bg-white shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-4 py-3 border-b border-[#F1F1F3] flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#F4F4F5] text-[#2563EB] flex items-center justify-center shrink-0"><Gauge class="w-4 h-4" /></div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113]">{{ $t('agents.0182') }}</h2>
            <p class="text-[11px] text-[#8A8A93] truncate">{{ $t('agents.0183') }}</p>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button :title="$t('agents.0139')" :disabled="loading || batch.active" class="min-h-10 px-2.5 rounded-lg border border-[#EAEAEF] bg-white text-[#2563EB] hover:bg-[#F4F4F5] disabled:opacity-50 inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap pressable sm:min-h-8" @click="refreshAll">
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading || batch.active }" />{{ batch.active ? $t('agents.0184', { 0: batch.done, "1": batch.total }) : $t('agents.0139') }}
          </button>
          <button :title="$t('vm.0037')" class="min-h-10 min-w-10 rounded-lg bg-[#F4F4F5] hover:bg-[#E5E6EB] text-[#52525B] flex items-center justify-center pressable sm:min-h-8 sm:min-w-8" @click="emit('close')" :aria-label="$t('vm.0037')"><X class="w-4 h-4" /></button>
        </div>
      </div>

      <div v-if="loading && !rows.length" class="flex-1 flex flex-col items-center justify-center text-[#8A8A93] gap-2">
        <RefreshCw class="w-6 h-6 animate-spin text-[#2563EB]" />
        <p class="text-sm">{{ $t('agents.0185') }}</p>
      </div>
      <div v-else-if="error && !rows.length" class="flex-1 flex flex-col items-center justify-center gap-3 px-6 text-center">
        <p class="text-sm text-[#B91C1C]">{{ error }}</p>
        <button class="px-3 py-1.5 rounded-lg bg-[#18181B] text-white text-xs" @click="load">{{ $t('agents.0085') }}</button>
      </div>
      <template v-else>
        <div class="px-3.5 py-3 border-b border-[#F1F1F3] bg-[#F7F7F8] shrink-0">
          <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-2.5">
            <div class="rounded-xl border border-[#EAEAEF] bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <p class="text-[11px] text-[#52525B] inline-flex items-center gap-1"><Users class="w-3.5 h-3.5 text-[#2563EB]" />{{ $t('agents.0186') }}</p>
              <p class="mt-1.5 text-lg font-bold tracking-tight tabular-nums text-[#111113]">{{ validRows.length }}<span class="text-xs text-[#8A8A93] font-normal"> / {{ rows.length }}</span></p>
              <p v-if="failedCount" class="mt-0.5 text-[10px] text-[#B91C1C]">{{ failedCount }}{{ $t('agents.0142') }}</p>
              <p v-else-if="validRows.length" class="mt-0.5 text-[10px] text-[#047857]">{{ $t('agents.0143') }}</p>
              <p v-else class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0187') }}</p>
            </div>
            <div class="rounded-xl border border-[#EAEAEF] bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <p class="text-[11px] text-[#52525B] inline-flex items-center gap-1"><BadgeCheck class="w-3.5 h-3.5 text-[#10B981]" />{{ $t('agents.0188') }}</p>
              <p class="mt-1.5 text-lg font-bold tracking-tight tabular-nums text-[#047857]">{{ dispatchReadyCount }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ quotaRiskCount }}{{ $t('agents.0189') }}</p>
            </div>
            <div class="rounded-xl border border-[#EAEAEF] bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <p class="text-[11px] text-[#52525B] inline-flex items-center gap-1"><Zap class="w-3.5 h-3.5 text-[#D97706]" />{{ $t('agents.0190') }}</p>
              <p class="mt-1.5 text-lg font-bold tracking-tight tabular-nums text-[#111113]">{{ averageUsed === null ? '—' : `${averageUsed}%` }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0191') }}</p>
            </div>
            <div class="rounded-xl border border-[#EAEAEF] bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <p class="text-[11px] text-[#52525B] inline-flex items-center gap-1"><Coins class="w-3.5 h-3.5 text-[#6D28D9]" />{{ $t('agents.0192') }}</p>
              <p class="mt-1.5 text-lg font-bold tracking-tight tabular-nums text-[#111113]">{{ formatTokenAmount(topupBalance) }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0147') }}</p>
            </div>
            <div class="rounded-xl border border-[#EAEAEF] bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
              <p class="text-[11px] text-[#52525B] inline-flex items-center gap-1"><Clock3 class="w-3.5 h-3.5 text-[#0891B2]" />{{ $t('agents.0193') }}</p>
              <p class="mt-1.5 text-lg font-bold tracking-tight tabular-nums text-[#111113]">{{ nextResetDate }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0194') }}</p>
            </div>
          </div>
          <p v-if="error" class="mt-2 text-[11px] text-[#B91C1C]">{{ error }}</p>
        </div>

        <div class="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[310px_1fr] overflow-hidden">
          <aside class="border-b lg:border-b-0 lg:border-r border-[#F1F1F3] bg-white overflow-y-auto max-h-[38vh] lg:max-h-none">
            <div class="sticky top-0 z-10 px-3 py-2 bg-white/95 backdrop-blur border-b border-[#F1F1F3] flex items-center gap-1.5">
              <button
                class="min-h-10 px-2 py-1 rounded-full text-[10px] pressable sm:min-h-0"
                :class="sortMode === 'dispatch' ? 'bg-[#F4F4F5] text-[#2563EB]' : 'bg-[#F4F4F5] text-[#52525B]'"
                @click="sortMode = 'dispatch'"
              >{{ $t('agents.0195') }}</button>
              <button
                class="min-h-10 px-2 py-1 rounded-full text-[10px] pressable sm:min-h-0"
                :class="sortMode === 'risk' ? 'bg-[#FEF3C7] text-[#B45309]' : 'bg-[#F4F4F5] text-[#52525B]'"
                @click="sortMode = 'risk'"
              >{{ $t('agents.0196') }}</button>
            </div>
            <div v-if="!rows.length" class="p-6 text-center text-xs text-[#8A8A93]">{{ $t('agents.0197') }}</div>
            <button
              v-for="row in sortedRows"
              :key="row.agent_id"
              class="w-full text-left px-3 py-2.5 border-b border-[#F1F1F3] transition"
              :class="selectedId === row.agent_id ? 'bg-[#F4F4F5]' : 'hover:bg-[#F7F7F8]'"
              @click="selectedId = row.agent_id"
            >
              <div class="flex items-start gap-2.5">
                <div class="w-8 h-8 rounded-lg bg-[#18181B] text-white text-[10px] font-semibold flex items-center justify-center shrink-0">{{ row.display_name.slice(0, 2).toUpperCase() }}</div>
                <div class="min-w-0 flex-1">
                  <div class="flex items-center justify-between gap-1.5">
                    <span class="text-xs font-semibold text-[#111113] truncate">{{ row.display_name }}</span>
                    <span class="px-1.5 py-0.5 rounded-full text-[10px] font-medium shrink-0" :class="rowLevel(row).badge">{{ rowLevel(row).text }}</span>
                  </div>
                  <p class="text-[10px] text-[#8A8A93] font-mono truncate">@{{ row.handle }}</p>
                  <template v-if="row.quota">
                    <div class="mt-1.5 h-1.5 rounded-full bg-[#F4F4F5] overflow-hidden">
                      <div class="h-full rounded-full" :class="rowLevel(row).bar" :style="{ width: `${rowPercent(row)}%` }" />
                    </div>
                    <div class="mt-1 flex items-center justify-between text-[10px] tabular-nums text-[#52525B]">
                      <span>{{ $t('agents.0198') }}{{ row.quota.percent_used ?? 0 }}%</span>
                      <span>{{ $t('agents.0159') }}{{ rowRemaining(row) }}%</span>
                    </div>
                  </template>
                  <p v-else class="mt-1 text-[10px] text-[#B91C1C] truncate">{{ row.error_code === 'cookie_expired' ? $t('agents.0199') : $t('agents.0200') }}</p>
                </div>
              </div>
            </button>
          </aside>

          <section class="overflow-y-auto bg-[#F7F7F8] p-3 sm:p-4">
            <AgentQuotaDetail :row="selectedRow" :refreshing="refreshingIds.includes(selectedRow?.agent_id ?? -1)" @refresh="selectedRow && refreshOne(selectedRow)" />
          </section>
        </div>

        <div class="px-4 py-2 border-t border-[#F1F1F3] bg-[#F7F7F8] flex items-center justify-between gap-2 text-[11px] text-[#8A8A93] shrink-0 flex-wrap">
          <span>{{ $t('agents.0201') }}{{ updatedLabel() }}</span>
          <span>{{ $t('agents.0202') }}</span>
        </div>
      </template>
    </div>
  </div>
</template>
