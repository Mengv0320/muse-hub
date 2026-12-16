<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { Check, ChevronDown, ChevronRight, RefreshCw, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { soulProposalApi, type SoulProposalOut } from '@/api/soulProposals'

const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()

const proposals = ref<SoulProposalOut[]>([])
const filter = ref<'pending' | 'all'>('pending')
const loading = ref(false)
const expanded = ref<Record<number, boolean>>({})
const notes = ref<Record<number, string>>({})
const submittingId = ref<number | null>(null)
const confirmAction = ref<{ id: number; action: 'approve' | 'reject' } | null>(null)

const pendingCount = computed(() => proposals.value.filter((item) => item.status === 'pending').length)

async function load() {
  loading.value = true
  try {
    proposals.value = await soulProposalApi.list(filter.value === 'pending' ? 'pending' : undefined)
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("tasks.0316"), tone: 'error' })
  } finally {
    loading.value = false
  }
}

function setFilter(next: 'pending' | 'all') {
  if (filter.value === next) return
  filter.value = next
  confirmAction.value = null
  load()
}

function toggle(id: number) {
  expanded.value[id] = !expanded.value[id]
}

function diffLines(text: string): string[] {
  return (text || i18nText("tasks.0317")).split('\n')
}

function lineClass(line: string): string {
  if (line.startsWith('+++') || line.startsWith('---')) return 'text-[#8A8A93]'
  if (line.startsWith('+')) return 'diff-add'
  if (line.startsWith('-')) return 'diff-del'
  if (line.startsWith('@@')) return 'text-[#111113] font-semibold'
  return 'text-[#52525B]'
}

function statusLabel(status: string): string {
  if (status === 'approved') return i18nText("tasks.0318")
  if (status === 'rejected') return i18nText("agents.0394")
  return i18nText("agents.0054")
}

function statusClass(status: string): string {
  if (status === 'approved') return 'bg-[#F4F4F5] text-[#111113]'
  if (status === 'rejected') return 'bg-[#FEF3F2] text-[#B42318]'
  return 'bg-[#F7F7F8] text-[#52525B] border border-[#EAEAEF]'
}

function timeLabel(value: string | null): string {
  return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : ''
}

function askReview(item: SoulProposalOut, action: 'approve' | 'reject') {
  if (submittingId.value !== null) return
  confirmAction.value = { id: item.id, action }
}

function cancelReview() {
  confirmAction.value = null
}

async function review(item: SoulProposalOut, action: 'approve' | 'reject') {
  if (submittingId.value !== null) return
  submittingId.value = item.id
  confirmAction.value = null
  try {
    await soulProposalApi.review(item.id, { action, note: notes.value[item.id] || '' })
    emit('toast', {
      text: action === 'approve' ? i18nText("tasks.0319", { 0: item.title }) : i18nText("tasks.0320", { 0: item.title }),
      tone: 'success',
    })
    await load()
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("tasks.0321"), tone: 'error' })
  } finally {
    submittingId.value = null
  }
}

onMounted(load)
</script>

<template>
  <section class="rounded-2xl border border-[#EAEAEF] bg-white overflow-hidden">
    <header class="flex items-center justify-between gap-2 px-4 py-3 border-b border-[#EAEAEF] bg-[#F7F7F8]">
      <div class="flex items-center gap-1.5 min-w-0">
        <span class="text-sm font-semibold text-[#111113]">{{ $t('tasks.0322') }}</span>
        <span v-if="pendingCount" class="px-2 py-0.5 rounded-full bg-[#18181B] text-white text-[10px] font-medium shrink-0">{{ pendingCount }}{{ $t('agents.0054') }}</span>
      </div>
      <div class="flex items-center gap-1 shrink-0">
        <button class="min-h-[40px] sm:min-h-0 px-2.5 py-1 rounded-lg text-[11px] pressable" :class="filter === 'pending' ? 'bg-[#18181B] text-white font-medium' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="setFilter('pending')">{{ $t('agents.0054') }}</button>
        <button class="min-h-[40px] sm:min-h-0 px-2.5 py-1 rounded-lg text-[11px] pressable" :class="filter === 'all' ? 'bg-[#18181B] text-white font-medium' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="setFilter('all')">{{ $t('agents.0104') }}</button>
        <button class="w-10 h-10 rounded-lg text-[#8A8A93] hover:bg-[#F4F4F5] hover:text-[#111113] pressable flex items-center justify-center" :title="$t('agents.0162')" :disabled="loading" @click="load" :aria-label="$t('agents.0162')">
          <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />
        </button>
      </div>
    </header>

    <p v-if="loading && !proposals.length" class="px-4 py-8 text-center text-xs text-[#8A8A93]">{{ $t('agents.0332') }}</p>
    <p v-else-if="!proposals.length" class="px-4 py-8 text-center text-xs text-[#8A8A93]">{{ $t('tasks.0323') }}</p>

    <div v-for="item in proposals" :key="item.id" class="p-4 border-b border-[#EAEAEF] last:border-b-0 space-y-2.5 transition-colors hover:bg-[#F7F7F8]">
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <div class="flex items-center gap-1.5 flex-wrap">
            <span class="font-semibold text-[13px] text-[#111113] truncate">{{ item.title }}</span>
            <span class="px-1.5 py-0.5 rounded-md text-[10px] font-mono bg-[#F4F4F5] text-[#52525B] shrink-0 break-all">{{ item.target_file }}</span>
            <span v-if="filter === 'all'" class="px-1.5 py-0.5 rounded-md text-[10px] font-medium shrink-0" :class="statusClass(item.status)">{{ statusLabel(item.status) }}</span>
          </div>
          <p class="mt-1 text-[11px] text-[#8A8A93]">@{{ item.agent_handle }} · {{ item.agent_name || $t('tasks.0093') }} · {{ timeLabel(item.created_at) }}</p>
        </div>
        <button class="w-10 h-10 rounded-lg text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center shrink-0" :aria-expanded="!!expanded[item.id]" :aria-label="expanded[item.id] ? $t('tasks.0324') : $t('tasks.0325')" @click="toggle(item.id)" :title="expanded[item.id] ? $t('tasks.0324') : $t('tasks.0325')">
          <ChevronDown v-if="expanded[item.id]" class="w-4 h-4" /><ChevronRight v-else class="w-4 h-4" />
        </button>
      </div>

      <p v-if="item.reason" class="text-xs text-[#52525B] leading-relaxed whitespace-pre-wrap">{{ item.reason }}</p>

      <div v-if="expanded[item.id]" class="rounded-xl border border-[#EAEAEF] overflow-hidden">
        <div class="px-2.5 py-1.5 text-[10px] text-[#8A8A93] bg-[#F7F7F8] border-b border-[#EAEAEF] flex items-center justify-between">
          <span>{{ $t('tasks.0326') }}{{ item.target_file }}</span><span>{{ $t('tasks.0327') }}</span>
        </div>
        <pre class="diff-pre max-h-64 overflow-auto p-2.5 text-[11px] leading-relaxed font-mono"><code><span v-for="(line, idx) in diffLines(item.diff_preview)" :key="idx" class="block px-1" :class="lineClass(line)">{{ line || ' ' }}</span></code></pre>
      </div>

      <template v-if="item.status === 'pending'">
        <input v-model="notes[item.id]" maxlength="1000" :placeholder="$t('tasks.0404')" class="w-full min-h-[40px] px-3 rounded-lg border border-[#EAEAEF] bg-white text-[16px] sm:text-xs text-[#111113] placeholder-[#8A8A93] outline-none focus:border-[#18181B]" />
        <div v-if="confirmAction?.id === item.id" class="rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] p-2.5 space-y-1.5 text-[11px]">
          <p class="text-[#111113] font-medium">{{ $t('agents.0777') }}{{ confirmAction.action === 'approve' ? $t('tasks.0328') : $t('agents.0403') }}「{{ item.title }}」？</p>
          <p class="text-[#8A8A93]">{{ confirmAction.action === 'approve' ? $t('tasks.0329') : $t('tasks.0330') }}</p>
          <div class="flex items-center gap-1.5">
            <button class="min-h-[40px] px-3 rounded-lg bg-[#18181B] text-white text-xs font-medium pressable disabled:opacity-50" :disabled="submittingId !== null" @click="review(item, confirmAction.action)">{{ submittingId === item.id ? $t('tasks.0331') : $t('agents.0777') }}</button>
            <button class="min-h-[40px] px-3 rounded-lg border border-[#EAEAEF] bg-white text-[#52525B] text-xs pressable" :disabled="submittingId !== null" @click="cancelReview">{{ $t('agents.0048') }}</button>
          </div>
        </div>
        <div v-else class="flex items-center gap-2">
          <button class="flex-1 min-h-[40px] inline-flex items-center justify-center gap-1 px-3 rounded-lg bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white text-xs font-medium pressable" :disabled="submittingId !== null" @click="askReview(item, 'approve')"><Check class="w-3.5 h-3.5" />{{ $t('tasks.0328') }}</button>
          <button class="min-h-[40px] inline-flex items-center justify-center gap-1 px-3 rounded-lg border border-[#EAEAEF] text-[#52525B] hover:text-[#B42318] hover:border-[#FECDCA] disabled:opacity-50 text-xs font-medium pressable" :disabled="submittingId !== null" @click="askReview(item, 'reject')"><X class="w-3.5 h-3.5" />{{ $t('agents.0403') }}</button>
        </div>
      </template>
      <p v-else class="text-[11px] text-[#8A8A93]">{{ $t('tasks.0332') }}{{ item.reviewed_by || $t('tasks.0333') }}{{ $t('tasks.0334') }}{{ timeLabel(item.reviewed_at) }} {{ item.status === 'approved' ? $t('tasks.0335') : $t('agents.0403') }}<template v-if="item.review_note">：{{ item.review_note }}</template></p>
    </div>
  </section>
</template>

<style scoped>
.diff-pre { background: #FAFAFB; }
.diff-add { background: #F0FAF3; color: #18794E; }
.diff-del { background: #FEF3F2; color: #B42318; }
:global([data-theme='dark']) .diff-pre { background: #16171B; color: #C8C8D0; }
:global([data-theme='dark']) .diff-add { background: rgba(24, 121, 78, 0.22); color: #7EE2B8; }
:global([data-theme='dark']) .diff-del { background: rgba(180, 35, 24, 0.22); color: #FDA29B; }
</style>
