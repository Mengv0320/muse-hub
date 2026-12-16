<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { RefreshCw, Zap } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import type { AgentMuseQuotaOut } from '@/types/muse'

const props = defineProps<{ agentId: number; enabled?: boolean }>()
const emit = defineEmits<{ (e: 'open-detail', agentId: number): void }>()
const quota = ref<AgentMuseQuotaOut | null>(null)
const loading = ref(false)
const error = ref('')

const hasTopup = computed(() => (quota.value?.topup_total ?? 0) > 0)
const remainingPercent = computed(() => {
  const used = quota.value?.percent_used
  return typeof used === 'number' ? Math.max(0, Math.round((100 - used) * 10) / 10) : null
})
const usageTone = computed(() => {
  const value = quota.value?.percent_used ?? 0
  if (value >= 90) return 'text-[#DC2626]'
  if (value >= 70) return 'text-[#D97706]'
  return 'text-[#111113]'
})
const barTone = computed(() => {
  const value = quota.value?.percent_used ?? 0
  if (value >= 90) return 'bg-[#EF4444]'
  if (value >= 70) return 'bg-[#F59E0B]'
  return 'bg-[#18181B]'
})

async function load() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    quota.value = await agentApi.getMuseQuota(props.agentId)
  } catch (e) {
    error.value = e instanceof ApiError ? e.message : i18nText("agents.0200")
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  if (props.enabled !== false) load()
})
</script>

<template>
  <div class="pt-2.5 border-t border-[#F1F1F3] text-[11px]">
    <div class="flex items-center justify-between gap-2">
      <span class="inline-flex items-center gap-1 text-[#6E6E77] font-medium">
        <Zap class="w-3 h-3 text-[#8A8A93]" />{{ $t('agents.0229') }}</span>
      <div class="flex items-center gap-2">
        <span v-if="quota && remainingPercent !== null" class="font-mono tabular-nums font-medium" :class="usageTone">{{ $t('agents.0159') }}{{ remainingPercent }}%</span>
        <button :title="$t('common.0158')" :disabled="loading" class="text-[#8A8A93] hover:text-[#111113] disabled:opacity-50" @click="load" :aria-label="$t('common.0158')">
          <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loading }" />
        </button>
        <button class="text-[#6E6E77] hover:text-[#111113] font-medium" @click="emit('open-detail', agentId)">{{ $t('agents.0230') }}</button>
      </div>
    </div>
    <div v-if="loading" class="mt-1.5 text-[#8A8A93]">{{ $t('agents.0231') }}</div>
    <div v-else-if="error" class="mt-1.5 flex items-center justify-between gap-2 text-[#D97706]">
      <span class="truncate">{{ error }}</span>
      <button class="shrink-0 underline" @click="load">{{ $t('agents.0163') }}</button>
    </div>
    <template v-else-if="quota">
      <div v-if="remainingPercent !== null" class="mt-1.5 h-1 rounded-full bg-[#ECECEF] overflow-hidden">
        <div class="h-full rounded-full transition-all duration-300" :class="barTone" :style="{ width: `${remainingPercent}%` }" />
      </div>
      <div v-if="hasTopup || quota.status_subtitle" class="mt-1.5 flex items-center justify-between gap-2 text-[10px] text-[#8A8A93]">
        <span class="truncate">{{ quota.status_subtitle || quota.usage_row_label || quota.tier_name }}</span>
        <span v-if="hasTopup" class="font-mono tabular-nums shrink-0">{{ quota.topup_row_value_label }}</span>
      </div>
    </template>
  </div>
</template>
