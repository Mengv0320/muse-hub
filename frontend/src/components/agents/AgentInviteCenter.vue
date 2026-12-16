<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { CheckCircle2, Copy, Gift, RefreshCw, Users, X } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import type { AgentMuseInviteOut, AgentMuseInviteRowOut } from '@/types/muse'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const rows = ref<AgentMuseInviteRowOut[]>([])
const loading = ref(false)
const error = ref('')
const busyId = ref<number | null>(null)
const copiedKey = ref('')
const updatedAt = ref<Date | null>(null)
let loadSeq = 0

const validRows = computed(() => rows.value.filter((row) => row.ok && row.invite))
const availableCount = computed(() => validRows.value.filter((row) => row.invite?.code).length)
const totalRemaining = computed(() =>
  validRows.value.reduce((sum, row) => sum + (row.invite?.uses_remaining ?? 0), 0),
)
const failedCount = computed(() => rows.value.filter((row) => !row.ok).length)

function stateLabel(row: AgentMuseInviteRowOut): { text: string; cls: string } {
  if (!row.ok || !row.invite) return { text: i18nText("agents.0127"), cls: 'bg-[#FEF2F2] text-[#B91C1C]' }
  if (row.invite.invite_state === 'EXHAUSTED') return { text: i18nText("agents.0128"), cls: 'bg-[#FEF3C7] text-[#B45309]' }
  if (row.invite.invite_state === 'NOT_ELIGIBLE') return { text: i18nText("agents.0129"), cls: 'bg-[#F4F4F5] text-[#52525B]' }
  if (row.invite.code) return { text: i18nText("agents.0130"), cls: 'bg-[#ECFDF5] text-[#047857]' }
  return { text: i18nText("agents.0131"), cls: 'bg-[#F4F4F5] text-[#2563EB]' }
}

function usagePercent(invite: AgentMuseInviteOut | null): number {
  if (!invite?.max_uses) return 0
  return Math.min(100, Math.round(((invite.use_count ?? 0) / invite.max_uses) * 100))
}

function errorText(row: AgentMuseInviteRowOut): string {
  return row.error_code === 'cookie_expired' ? i18nText("agents.0132") : i18nText("agents.0133")
}

async function copyText(text: string | null | undefined, key: string) {
  if (!text) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const area = document.createElement('textarea')
      area.value = text
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      document.execCommand('copy')
      document.body.removeChild(area)
    }
    copiedKey.value = key
    window.setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = ''
    }, 1600)
  } catch {
    error.value = i18nText("agents.0134")
  }
}

function updateRow(agentId: number, next: AgentMuseInviteRowOut) {
  const index = rows.value.findIndex((row) => row.agent_id === agentId)
  if (index >= 0) rows.value.splice(index, 1, next)
}

async function load() {
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const data = await agentApi.listMuseInvites()
    if (seq !== loadSeq) return
    rows.value = data
    updatedAt.value = new Date()
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof ApiError ? err.message : i18nText("agents.0135")
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function refreshOne(row: AgentMuseInviteRowOut, generate = false) {
  if (busyId.value !== null) return
  busyId.value = row.agent_id
  error.value = ''
  try {
    const invite = generate
      ? await agentApi.generateMuseInvite(row.agent_id)
      : await agentApi.getMuseInvite(row.agent_id)
    updateRow(row.agent_id, { ...row, ok: true, error_code: null, invite })
  } catch (err) {
    const code = err instanceof ApiError && err.status === 401 ? 'cookie_expired' : 'upstream_error'
    updateRow(row.agent_id, { ...row, ok: false, error_code: code, invite: null })
    error.value = err instanceof ApiError ? err.message : i18nText("agents.0136")
  } finally {
    busyId.value = null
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
</script>

<template>
  <div v-if="open" class="fixed inset-0 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-4 z-50 animate-fade" @click.self="emit('close')">
    <div class="w-full max-w-[900px] h-[100dvh] sm:h-[86vh] rounded-none sm:rounded-2xl bg-white shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-4 py-3 border-b border-[#F1F1F3] flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#ECFDF5] text-[#047857] flex items-center justify-center shrink-0"><Gift class="w-4 h-4" /></div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113]">{{ $t('agents.0137') }}</h2>
            <p class="text-[11px] text-[#8A8A93] truncate">{{ $t('agents.0138') }}</p>
          </div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <button :title="$t('agents.0139')" :disabled="loading" class="min-h-10 px-2.5 rounded-lg border border-[#EAEAEF] bg-white text-[#2563EB] hover:bg-[#F4F4F5] disabled:opacity-50 inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap pressable sm:min-h-8" @click="load">
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />{{ $t('agents.0139') }}</button>
          <button :title="$t('vm.0037')" class="min-h-10 min-w-10 rounded-lg bg-[#F4F4F5] hover:bg-[#E5E6EB] text-[#52525B] flex items-center justify-center pressable sm:min-h-8 sm:min-w-8" @click="emit('close')" :aria-label="$t('vm.0037')"><X class="w-4 h-4" /></button>
        </div>
      </div>

      <div v-if="loading && !rows.length" class="flex-1 flex flex-col items-center justify-center text-[#8A8A93] gap-2">
        <RefreshCw class="w-6 h-6 animate-spin text-[#2563EB]" />
        <p class="text-sm">{{ $t('agents.0140') }}</p>
      </div>
      <div v-else-if="error && !rows.length" class="flex-1 flex flex-col items-center justify-center gap-3 px-6 text-center">
        <p class="text-sm text-[#B91C1C]">{{ error }}</p>
        <button class="min-h-10 px-3 py-1.5 rounded-lg bg-[#18181B] text-white text-xs" @click="load">{{ $t('agents.0085') }}</button>
      </div>
      <template v-else>
        <div class="px-3.5 py-3 border-b border-[#F1F1F3] bg-[#F7F7F8] shrink-0">
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            <div class="rounded-lg border border-[#EAEAEF] bg-white p-2.5">
              <p class="text-[10px] text-[#8A8A93] inline-flex items-center gap-1"><Users class="w-3 h-3" />{{ $t('agents.0141') }}</p>
              <p class="mt-1 text-base font-semibold tabular-nums text-[#111113]">{{ validRows.length }}<span class="text-[11px] text-[#8A8A93] font-normal"> / {{ rows.length }}</span></p>
              <p v-if="failedCount" class="mt-0.5 text-[10px] text-[#B91C1C]">{{ failedCount }}{{ $t('agents.0142') }}</p>
              <p v-else class="mt-0.5 text-[10px] text-[#047857]">{{ $t('agents.0143') }}</p>
            </div>
            <div class="rounded-lg border border-[#EAEAEF] bg-white p-2.5">
              <p class="text-[10px] text-[#8A8A93] inline-flex items-center gap-1"><Gift class="w-3 h-3" />{{ $t('agents.0144') }}</p>
              <p class="mt-1 text-base font-semibold tabular-nums text-[#047857]">{{ availableCount }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0145') }}</p>
            </div>
            <div class="rounded-lg border border-[#EAEAEF] bg-white p-2.5">
              <p class="text-[10px] text-[#8A8A93] inline-flex items-center gap-1"><CheckCircle2 class="w-3 h-3" />{{ $t('agents.0146') }}</p>
              <p class="mt-1 text-base font-semibold tabular-nums text-[#111113]">{{ totalRemaining }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0147') }}</p>
            </div>
            <div class="rounded-lg border border-[#EAEAEF] bg-white p-2.5">
              <p class="text-[10px] text-[#8A8A93] inline-flex items-center gap-1">{{ $t('agents.0148') }}</p>
              <p class="mt-1 text-sm font-semibold tabular-nums text-[#111113]">{{ updatedLabel() }}</p>
              <p class="mt-0.5 text-[10px] text-[#8A8A93]">{{ $t('agents.0149') }}</p>
            </div>
          </div>
          <p v-if="error" class="mt-2 text-[11px] text-[#B91C1C]">{{ error }}</p>
        </div>

        <div class="flex-1 overflow-y-auto bg-[#F7F7F8] p-3 sm:p-4">
          <div v-if="!rows.length" class="max-w-md mx-auto mt-12 rounded-xl border border-[#EAEAEF] bg-white p-6 text-center text-xs text-[#8A8A93]">{{ $t('agents.0150') }}</div>
          <div v-else class="grid grid-cols-1 lg:grid-cols-2 gap-3">
            <article v-for="row in rows" :key="row.agent_id" class="rounded-xl border border-[#EAEAEF] bg-white p-3.5 shadow-[0_1px_3px_rgba(0,0,0,0.03)]">
              <div class="flex items-start justify-between gap-2">
                <div class="flex items-center gap-2.5 min-w-0">
                  <div class="w-9 h-9 rounded-lg bg-[#18181B] text-white text-[10px] font-semibold flex items-center justify-center shrink-0">{{ row.display_name.slice(0, 2).toUpperCase() }}</div>
                  <div class="min-w-0">
                    <p class="text-xs font-semibold text-[#111113] truncate">{{ row.display_name }}</p>
                    <p class="text-[10px] text-[#8A8A93] font-mono truncate">@{{ row.handle }}</p>
                  </div>
                </div>
                <span class="px-1.5 py-0.5 rounded-full text-[10px] font-medium shrink-0" :class="stateLabel(row).cls">{{ stateLabel(row).text }}</span>
              </div>

              <template v-if="row.ok && row.invite">
                <div v-if="row.invite.code" class="mt-3 rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2.5">
                  <p class="text-[10px] text-[#8A8A93]">{{ $t('agents.0151') }}</p>
                  <div class="flex items-center justify-between gap-2 mt-0.5">
                    <span class="text-xl font-bold tracking-[0.18em] text-[#111113] font-mono tabular-nums">{{ row.invite.code }}</span>
                    <button class="min-h-10 px-2 py-1 rounded-md border border-[#EAEAEF] bg-white text-[#2563EB] hover:bg-[#F4F4F5] text-[10px] inline-flex items-center gap-1 sm:min-h-0" @click="copyText(row.invite?.code, 'code-' + row.agent_id)">
                      <Copy class="w-3 h-3" />{{ copiedKey === 'code-' + row.agent_id ? $t('agents.0152') : $t('agents.0153') }}
                    </button>
                  </div>
                </div>
                <div v-else class="mt-3 rounded-lg border border-dashed border-[#EAEAEF] bg-[#F7F7F8] px-3 py-3 text-center">
                  <p class="text-[11px] text-[#8A8A93]">{{ $t('agents.0154') }}</p>
                  <button :disabled="busyId !== null" class="mt-2 min-h-10 px-2.5 py-1 rounded-md bg-[#18181B] text-white text-[10px] disabled:opacity-50 sm:min-h-0" @click="refreshOne(row, true)">
                    {{ busyId === row.agent_id ? $t('agents.0155') : $t('agents.0156') }}
                  </button>
                </div>

                <div class="mt-2.5">
                  <div class="flex items-center justify-between text-[10px] tabular-nums text-[#52525B]">
                    <span>{{ $t('agents.0157') }}{{ row.invite.use_count ?? 0 }} / {{ row.invite.max_uses ?? '—' }}{{ $t('agents.0158') }}</span>
                    <span>{{ $t('agents.0159') }}{{ row.invite.uses_remaining ?? '—' }}{{ $t('agents.0160') }}</span>
                  </div>
                  <div class="mt-1 h-1.5 rounded-full bg-[#F4F4F5] overflow-hidden">
                    <div class="h-full rounded-full bg-[#18181B]" :style="{ width: usagePercent(row.invite) + '%' }" />
                  </div>
                </div>

                <p v-if="row.invite.reward?.title" class="mt-2 text-[10px] text-[#047857]">{{ row.invite.reward.title }}<span v-if="row.invite.reward.body" class="text-[#52525B]"> · {{ row.invite.reward.body }}</span></p>

                <div class="mt-3 flex flex-wrap items-center gap-1.5 border-t border-[#F1F1F3] pt-2.5">
                  <button :disabled="busyId !== null" class="ml-auto min-h-10 px-2 py-1 rounded-md border border-[#EAEAEF] text-[#2563EB] hover:bg-[#F4F4F5] text-[10px] disabled:opacity-50 sm:min-h-0" @click="refreshOne(row)">
                    {{ busyId === row.agent_id ? $t('agents.0161') : $t('agents.0162') }}
                  </button>
                </div>
              </template>

              <div v-else class="mt-3 rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-3 py-3">
                <p class="text-[11px] text-[#B91C1C]">{{ errorText(row) }}</p>
                <button :disabled="busyId !== null" class="mt-2 min-h-10 px-2.5 py-1 rounded-md border border-[#FECACA] bg-white text-[#B91C1C] text-[10px] disabled:opacity-50 sm:min-h-0" @click="refreshOne(row)">{{ $t('agents.0163') }}</button>
              </div>
            </article>
          </div>
        </div>

        <div class="px-4 py-2 border-t border-[#F1F1F3] bg-[#F7F7F8] flex items-center justify-between gap-2 text-[11px] text-[#8A8A93] shrink-0 flex-wrap">
          <span>{{ $t('agents.0164') }}</span>
          <span>{{ $t('agents.0165') }}</span>
        </div>
      </template>
    </div>
  </div>
</template>
