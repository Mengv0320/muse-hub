<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref } from 'vue'
import type { TaskEventOut } from '@/types/tasks'

const MAX_VISIBLE = 8
const props = defineProps<{ events: TaskEventOut[] }>()
const showAll = ref(false)
const expandedIds = ref<Record<number, boolean>>({})
const allEvents = computed(() => [...props.events].reverse())
const visibleEvents = computed(() => (showAll.value ? allEvents.value : allEvents.value.slice(0, MAX_VISIBLE)))
const hiddenCount = computed(() => Math.max(0, allEvents.value.length - MAX_VISIBLE))

const labels: Record<string, string> = {
  created: i18nText("tasks.0365"),
  assigned: i18nText("tasks.0366"),
  claimed: i18nText("tasks.0367"),
  status_changed: i18nText("tasks.0368"),
}

function describe(event: TaskEventOut) {
  if (event.event_type !== 'status_changed') return event.actor
  const from = Array.isArray(event.detail.from) ? event.detail.from.join(', ') : String(event.detail.from ?? '')
  return `${event.actor} · ${from} → ${String(event.detail.to ?? '')}`
}
function isLong(event: TaskEventOut): boolean {
  const text = describe(event)
  return text.length > 80 || text.includes('\n')
}
function toggleEvent(id: number): void {
  expandedIds.value = { ...expandedIds.value, [id]: !expandedIds.value[id] }
}
function formatTime(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}
</script>

<template>
  <div v-if="events.length" class="space-y-1.5">
    <div class="flex items-center justify-between gap-2">
      <p class="text-[11px] font-semibold text-[#111113]">{{ $t('tasks.0369') }}</p>
      <span class="text-[10px] text-[#8A8A93] tabular-nums">{{ events.length }}{{ $t('agents.0428') }}</span>
    </div>
    <div v-for="event in visibleEvents" :key="event.id" class="flex items-start gap-2 text-[10px] text-[#8A8A93]">
      <span class="mt-1 w-1.5 h-1.5 rounded-full bg-[#A1A1AA] shrink-0" />
      <span class="text-[#52525B] shrink-0">{{ labels[event.event_type] || event.event_type }}</span>
      <span class="min-w-0 flex-1">
        <span class="block whitespace-pre-wrap break-words" :class="expandedIds[event.id] ? '' : 'line-clamp-3'">{{ describe(event) }}</span>
        <button v-if="isLong(event)" type="button" class="mt-0.5 min-h-[40px] sm:min-h-0 inline-flex items-center text-[10px] text-[#52525B] underline underline-offset-2" @click="toggleEvent(event.id)">{{ expandedIds[event.id] ? $t('agents.0676') : $t('tasks.0370') }}</button>
      </span>
      <span class="shrink-0 tabular-nums">{{ formatTime(event.created_at) }}</span>
    </div>
    <button v-if="hiddenCount > 0" type="button" class="min-h-[40px] sm:min-h-0 inline-flex items-center text-[10px] text-[#52525B] underline underline-offset-2" @click="showAll = !showAll">{{ showAll ? $t('tasks.0371') : $t('tasks.0372', { 0: hiddenCount }) }}</button>
  </div>
</template>
