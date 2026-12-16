<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref } from 'vue'
import type { FleetEgress } from '@/api/fleetControl'
import FleetSecurityAdvancedPane from './FleetSecurityAdvancedPane.vue'

type EgressSection = { data: (FleetEgress & { history_total?: number }) | null; error: string | null }

const props = defineProps<{ agentId: number; section: EgressSection; retrying?: boolean }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'retry'): void
}>()

const VISIBLE_LIMIT = 5
const MAX_ROWS = 20
const expanded = ref(false)

const data = computed(() => props.section.data)
const rows = computed(() => (data.value?.history ?? []).slice(0, MAX_ROWS))
const total = computed(() => data.value?.history_total ?? data.value?.history?.length ?? 0)
const visibleRows = computed(() => (expanded.value ? rows.value : rows.value.slice(0, VISIBLE_LIMIT)))

function cell(row: Record<string, unknown>, key: string): string {
  const value = row[key]
  const text = typeof value === 'string' ? value.trim() : typeof value === 'number' ? String(value) : ''
  return text.slice(0, 160)
}

function decisionClass(row: Record<string, unknown>): string {
  const value = cell(row, 'decision').toLowerCase()
  if (['allow', 'allowed', 'approved', i18nText("agents.0665"), i18nText("agents.0666")].includes(value)) return 'text-[#10B981] dark:text-[#34D399]'
  if (['deny', 'denied', 'rejected', i18nText("agents.0394"), i18nText("agents.0403"), 'blocked'].includes(value)) return 'text-[#DC2626] dark:text-[#F87171]'
  return 'text-[#52525B] dark:text-[#C9CDD4]'
}
</script>

<template>
  <div class="space-y-3">
    <p v-if="section.error" class="flex items-start gap-1.5 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A]">
      <span class="shrink-0">!</span><span class="min-w-0 break-words">{{ $t('agents.0667') }}{{ section.error }}</span>
      <button type="button" class="ml-auto shrink-0 underline disabled:opacity-50" :disabled="!!retrying" @click="emit('retry')">{{ retrying ? $t('agents.0571') : $t('agents.0572') }}</button>
    </p>
    <div v-else-if="!data" class="rounded-xl border border-[#F1F1F3] p-3 text-[11px] text-[#8A8A93] dark:border-[#2A2A31]">{{ $t('agents.0668') }}</div>
    <div v-else class="rounded-xl border border-[#F1F1F3] p-3 dark:border-[#2A2A31]">
      <div class="mb-2 flex flex-wrap items-center justify-between gap-1">
        <p class="text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0669') }}</p>
        <span class="text-[11px] text-[#8A8A93]">{{ $t('agents.0258') }} {{ total }} {{ $t('agents.0428') }}<span v-if="total > rows.length">{{ $t('agents.0670') }} {{ rows.length }} {{ $t('agents.0428') }}</span>
        </span>
      </div>
      <p v-if="data.errors?.history" class="text-[11px] text-[#DC2626]">{{ $t('agents.0671') }}{{ data.errors.history }}</p>
      <p v-else-if="!rows.length" class="text-[11px] text-[#8A8A93]">{{ $t('agents.0672') }}</p>
      <ul v-else class="divide-y divide-[#F4F4F5] dark:divide-[#2A2A31]">
        <li v-for="(row, index) in visibleRows" :key="index" class="py-2 first:pt-0 last:pb-0">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span class="rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#52525B] dark:bg-white/10 dark:text-[#C9CDD4]">{{ cell(row, 'action') || $t('agents.0673') }}</span>
            <span class="min-w-0 break-all text-[11px] text-[#111113] dark:text-[#E5E6EB]">{{ cell(row, 'target') || $t('agents.0674') }}</span>
            <span class="ml-auto shrink-0 text-[11px] font-medium" :class="decisionClass(row)">{{ cell(row, 'decision') || $t('agents.0675') }}</span>
          </div>
          <p class="mt-1 break-words text-[11px] text-[#8A8A93]">
            {{ cell(row, 'time') || $t('agents.0350') }}<template v-if="cell(row, 'note')"> · {{ cell(row, 'note') }}</template>
          </p>
        </li>
      </ul>
      <button
        v-if="rows.length > VISIBLE_LIMIT"
        type="button"
        class="mt-2 text-[11px] font-medium text-[#2563EB] hover:underline dark:text-[#60A5FA]"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        {{ expanded ? $t('agents.0676') : $t('agents.0677', { 0: rows.length }) }}
      </button>
    </div>
    <FleetSecurityAdvancedPane :key="agentId" :agent-id="agentId" @toast="emit('toast', $event)" />
  </div>
</template>
