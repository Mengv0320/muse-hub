<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { Lightbulb, RefreshCw } from 'lucide-vue-next'
import { taskApi } from '@/api/tasks'
import type { SchedulerPlanOut } from '@/types/muse'

const props = defineProps<{ channelId: number | null }>()
const plan = ref<SchedulerPlanOut | null>(null)
const loading = ref(false)
const failed = ref(false)

async function load() {
  if (!props.channelId) return
  loading.value = true
  failed.value = false
  try {
    plan.value = await taskApi.schedulerPlan(props.channelId)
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
        <Lightbulb class="w-3.5 h-3.5 text-[#8A8A93]" />调度建议
      </span>
      <button type="button" title="刷新调度建议" class="w-7 h-7 rounded-lg text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center pressable" :disabled="loading" @click="load">
        <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loading }" />
      </button>
    </div>
    <p v-if="failed" class="text-[10.5px] text-[#8A8A93]">调度建议暂时不可用</p>
    <template v-else-if="plan">
      <p class="text-[11px] leading-5 text-[#52525B] break-words">{{ plan.hint }}</p>
      <p class="text-[10px] text-[#8A8A93]">可派 {{ plan.counts.ready || 0 }} · 阻塞 {{ plan.counts.blocked || 0 }} · 执行中 {{ plan.counts.running || 0 }}</p>
    </template>
  </section>
</template>
