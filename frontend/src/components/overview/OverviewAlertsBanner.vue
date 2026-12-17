<script setup lang="ts">
import { computed } from 'vue'
import { AlertTriangle, ChevronRight, ShieldAlert } from 'lucide-vue-next'
import { localizeBackendText, useI18n } from '@/i18n'
import type { OverviewAlertKind, OverviewAlertOut } from '@/types/muse'

const { locale, t: i18nText } = useI18n()
defineProps<{ alerts: OverviewAlertOut[] }>()
const emit = defineEmits<{
  (e: 'action', payload: { kind: OverviewAlertKind; alert: OverviewAlertOut }): void
  (e: 'failover', payload: OverviewAlertOut): void
}>()

const actionLabel = computed<Record<OverviewAlertKind, string>>(() => ({
  auth_expired: i18nText('tasks.0015'),
  stalled: i18nText('chat.0185'),
  job_error: i18nText('tasks.0016'),
  low_quota: i18nText('tasks.0017'),
}))
</script>

<template>
  <section v-if="alerts.length" class="rounded-2xl border border-[#F3DFC1] bg-[#FFFAF3] overflow-hidden">
    <div class="px-4 py-2.5 flex items-center gap-2 text-[12px] font-semibold text-[#92400E] border-b border-[#F7E8D0]">
      <ShieldAlert class="w-3.5 h-3.5 shrink-0" />{{ $t('tasks.0018') }}{{ alerts.length }}{{ locale === 'zh-CN' ? '\uff09' : ')' }}
    </div>
    <div class="divide-y divide-[#F7E8D0] max-h-[184px] overflow-y-auto feishu-scroll">
      <div v-for="(a, i) in alerts" :key="a.kind + '-' + i" class="px-4 py-2.5 flex items-center gap-2.5">
        <AlertTriangle class="w-3.5 h-3.5 shrink-0" :class="a.severity === 'high' ? 'text-[#EF4444]' : 'text-[#D97706]'" />
        <div class="min-w-0 flex-1">
          <div class="text-[12px] text-[#111113] font-medium truncate">{{ localizeBackendText(a.title) }}</div>
          <div class="text-[11px] text-[#8A8A93] truncate" :title="localizeBackendText(a.detail)">{{ localizeBackendText(a.detail) }}</div>
        </div>
        <div class="shrink-0 flex items-center gap-1.5">
          <button v-if="a.kind === 'auth_expired'" class="h-7 px-2.5 rounded-lg border border-[#E4E4E8] bg-white text-[11px] text-[#111113] hover:bg-[#F4F4F5] pressable" @click="emit('failover', a)">{{ $t('tasks.0019') }}</button>
          <button class="h-7 px-2.5 rounded-lg bg-[#18181B] text-white text-[11px] font-medium hover:bg-[#27272A] pressable inline-flex items-center gap-0.5" @click="emit('action', { kind: a.kind, alert: a })">
            {{ actionLabel[a.kind] }}<ChevronRight class="w-3 h-3" />
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
