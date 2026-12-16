<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { ListOrdered, RefreshCw } from 'lucide-vue-next'
import { taskApi } from '@/api/tasks'
import type { SchedulerOverviewOut } from '@/types/muse'

const props = defineProps<{ channelId?: number | null }>()
const overview = ref<SchedulerOverviewOut | null>(null)
const loading = ref(false)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    overview.value = await taskApi.schedulerOverview()
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(() => props.channelId, load)
</script>

<template>
  <section v-if="channelId" class="rounded-2xl border border-[#EAEAEF] bg-white px-3 py-2.5 space-y-1.5">
    <div class="flex items-center justify-between gap-2">
      <span class="text-[11px] font-semibold text-[#111113] flex items-center gap-1">
        <ListOrdered class="w-3.5 h-3.5 text-[#8A8A93]" />{{ $t('tasks.0311') }}</span>
      <button type="button" :title="$t('common.7408')" class="w-7 h-7 rounded-lg text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center pressable" :disabled="loading" @click="load" :aria-label="$t('common.7408')">
        <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loading }" />
      </button>
    </div>
    <p v-if="failed" class="text-[10.5px] text-[#8A8A93]">{{ $t('tasks.0312') }}</p>
    <template v-else-if="overview">
      <p class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0313') }} {{ overview.total_ready }} {{ $t('tasks.0308') }} {{ overview.total_blocked }} {{ $t('tasks.0314') }} {{ overview.total_waiting_review }}</p>
      <div v-if="overview.channels.length === 0" class="text-[10.5px] text-[#8A8A93]">{{ $t('tasks.0315') }}</div>
      <div v-for="row in overview.channels" :key="row.channel_id" class="flex items-center justify-between gap-2 rounded-lg px-1.5 py-1 text-[10.5px]"
        :class="row.channel_id === channelId ? 'bg-[#F4F4F5] text-[#111113]' : 'text-[#52525B]'">
        <span class="truncate">#{{ row.channel_id }} {{ row.channel_name }}</span>
        <span class="shrink-0 text-[#8A8A93]">{{ $t('tasks.0307') }} {{ row.counts.ready || 0 }} {{ $t('tasks.0308') }} {{ row.counts.blocked || 0 }} {{ $t('tasks.0314') }} {{ row.counts.waiting_human || 0 }}</span>
      </div>
    </template>
  </section>
</template>
