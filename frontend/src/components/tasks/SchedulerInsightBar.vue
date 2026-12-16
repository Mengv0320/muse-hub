<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { Lightbulb, RefreshCw } from 'lucide-vue-next'
import { taskApi } from '@/api/tasks'
import type { SchedulerPlanOut } from '@/types/muse'

const props = defineProps<{ channelId: number | null }>()
const emit = defineEmits<{ (e: 'changed'): void }>()
const plan = ref<SchedulerPlanOut | null>(null)
const loading = ref(false)
const failed = ref(false)
const assigning = ref(false)
const assignError = ref('')
const recommended = computed(() => plan.value?.candidates.find((c) => c.agent_id === plan.value?.recommended_agent_id) ?? null)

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
async function assignNext() {
  const task = plan.value?.next_task
  const agentId = plan.value?.recommended_agent_id
  if (!task || !agentId || assigning.value) return
  const handle = recommended.value?.handle || String(agentId)
  if (!await confirmDialog(i18nText("tasks.0303", { 0: task.id, "1": task.title, "2": handle }))) return
  assigning.value = true
  assignError.value = ''
  try {
    await taskApi.assign(task.id, agentId)
    emit('changed')
    await load()
  } catch (error) {
    assignError.value = error instanceof Error ? error.message : i18nText("tasks.0304")
  } finally {
    assigning.value = false
  }
}
onMounted(load)
watch(() => props.channelId, load)
</script>

<template>
  <section v-if="channelId" class="rounded-2xl border border-[#EAEAEF] bg-white px-3 py-2.5 space-y-1.5">
    <div class="flex items-center justify-between gap-2">
      <span class="text-[11px] font-semibold text-[#111113] flex items-center gap-1">
        <Lightbulb class="w-3.5 h-3.5 text-[#8A8A93]" />{{ $t('tasks.0305') }}</span>
      <button type="button" :title="$t('common.7288')" class="w-7 h-7 rounded-lg text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center pressable" :disabled="loading" @click="load" :aria-label="$t('common.7288')">
        <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loading }" />
      </button>
    </div>
    <p v-if="failed" class="text-[10.5px] text-[#8A8A93]">{{ $t('tasks.0306') }}</p>
    <template v-else-if="plan">
      <p class="text-[11px] leading-5 text-[#52525B] break-words">{{ plan.hint }}</p>
      <p class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0307') }} {{ plan.counts.ready || 0 }} {{ $t('tasks.0308') }} {{ plan.counts.blocked || 0 }} {{ $t('tasks.0309') }} {{ plan.counts.running || 0 }}</p>
      <div v-if="plan.next_task && plan.recommended_agent_id" class="flex items-center gap-2">
        <button type="button" class="h-7 px-2 rounded-lg bg-[#18181B] text-white text-[10.5px] font-medium pressable disabled:opacity-50" :disabled="assigning" @click="assignNext">{{ $t('tasks.0310') }}{{ recommended?.handle || plan.recommended_agent_id }}</button>
        <span v-if="assignError" class="text-[10px] text-red-500 break-words">{{ assignError }}</span>
      </div>
    </template>
  </section>
</template>
