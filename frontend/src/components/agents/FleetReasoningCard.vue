<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { AlertTriangle, Brain, Loader2, Save } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetControlExtApi, type FleetReasoningConfig } from '@/api/fleetControlExt'

const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const LEVELS = [
  { value: 'low', label: i18nText("agents.0610"), hint: i18nText("agents.0611") },
  { value: 'medium', label: i18nText("agents.0612"), hint: i18nText("agents.0613") },
  { value: 'high', label: i18nText("agents.0614"), hint: i18nText("agents.0615") },
]

const config = ref<FleetReasoningConfig | null>(null)
const rootEffort = ref('')
const subagentEffort = ref('')
const loading = ref(false)
const saving = ref(false)
const failure = ref('')
let loadSeq = 0
let saveSeq = 0

const efforts = computed(() => config.value?.efforts?.length ? config.value.efforts : LEVELS.map(item => item.value))
const levelOptions = computed(() => LEVELS.filter(item => efforts.value.includes(item.value)))
const dirty = computed(
  () => !!config.value && (rootEffort.value !== config.value.root_effort || subagentEffort.value !== config.value.subagent_effort),
)

function failureText(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback
}

function resetFromConfig(): void {
  rootEffort.value = config.value?.root_effort || 'medium'
  subagentEffort.value = config.value?.subagent_effort || 'medium'
}

async function load() {
  const agentId = props.agentId
  if (!agentId) return
  const seq = ++loadSeq
  loading.value = true
  failure.value = ''
  try {
    const data = await fleetControlExtApi.reasoningConfig(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    config.value = data
    resetFromConfig()
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    failure.value = failureText(err, i18nText("agents.0616"))
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function save() {
  if (!config.value || !dirty.value) return
  const agentId = props.agentId
  const seq = ++saveSeq
  const patch: { root_effort?: string; subagent_effort?: string } = {}
  if (rootEffort.value !== config.value.root_effort) patch.root_effort = rootEffort.value
  if (subagentEffort.value !== config.value.subagent_effort) patch.subagent_effort = subagentEffort.value
  saving.value = true
  failure.value = ''
  try {
    const data = await fleetControlExtApi.updateReasoning(agentId, patch)
    if (seq !== saveSeq || props.agentId !== agentId) return
    config.value = data
    resetFromConfig()
    emit('toast', { text: i18nText("agents.0617"), tone: 'success' })
  } catch (err) {
    if (seq !== saveSeq || props.agentId !== agentId) return
    const text = failureText(err, i18nText("agents.0618"))
    failure.value = text
    emit('toast', { text, tone: 'error' })
  } finally {
    if (seq === saveSeq) saving.value = false
  }
}

onMounted(load)
watch(() => props.agentId, () => {
  config.value = null
  failure.value = ''
  void load()
})
</script>

<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
    <header class="flex items-start justify-between gap-3">
      <div class="flex items-start gap-2.5">
        <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">
          <Brain class="h-4 w-4" />
        </div>
        <div>
          <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0619') }}</h3>
          <p class="mt-0.5 text-[11px] leading-5 text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0620') }}</p>
        </div>
      </div>
      <span v-if="loading" class="flex items-center gap-1 text-[11px] text-[#8A8A93]">
        <Loader2 class="h-3 w-3 animate-spin" />{{ $t('agents.0621') }}</span>
    </header>

    <p v-if="failure" class="mt-3 flex items-start gap-1.5 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A]">
      <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" />{{ failure }}
    </p>

    <div class="mt-3 space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0622') }}</span>
        <div class="flex items-center gap-1 rounded-lg bg-[#F4F4F5] p-0.5 dark:bg-[#1E1F24]">
          <button
            v-for="item in levelOptions"
            :key="`root-${item.value}`"
            type="button"
            class="min-h-10 rounded-md px-3 py-1 text-[11px] transition-colors"
            :class="rootEffort === item.value
              ? 'bg-white font-medium text-[#2563EB] shadow-sm dark:bg-[#2A2A31] dark:text-[#60A5FA]'
              : 'text-[#52525B] hover:text-[#111113] dark:text-[#A9AEB8] dark:hover:text-[#E5E6EB]'"
            :title="item.hint"
            @click="rootEffort = item.value"
          >{{ item.label }}</button>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2">
        <span class="text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0623') }}</span>
        <div class="flex items-center gap-1 rounded-lg bg-[#F4F4F5] p-0.5 dark:bg-[#1E1F24]">
          <button
            v-for="item in levelOptions"
            :key="`sub-${item.value}`"
            type="button"
            class="min-h-10 rounded-md px-3 py-1 text-[11px] transition-colors"
            :class="subagentEffort === item.value
              ? 'bg-white font-medium text-[#2563EB] shadow-sm dark:bg-[#2A2A31] dark:text-[#60A5FA]'
              : 'text-[#52525B] hover:text-[#111113] dark:text-[#A9AEB8] dark:hover:text-[#E5E6EB]'"
            :title="item.hint"
            @click="subagentEffort = item.value"
          >{{ item.label }}</button>
        </div>
      </div>
    </div>

    <footer class="mt-3 flex items-center justify-between gap-2">
      <span class="text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">
        {{ dirty ? $t('agents.0573') : config?.available ? $t('agents.0624') : $t('agents.0625') }}
      </span>
      <div class="flex items-center gap-2">
        <button v-if="dirty" type="button" class="min-h-10 rounded-lg border border-[#EAEAEF] px-2.5 py-1.5 text-[11px] text-[#52525B] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8]" :disabled="saving" @click="resetFromConfig">{{ $t('agents.0176') }}</button>
        <button
          type="button"
          class="inline-flex min-h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 py-1.5 text-[11px] font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="saving || loading || !dirty"
          @click="save"
        >
          <Loader2 v-if="saving" class="h-3 w-3 animate-spin" />
          <Save v-else class="h-3 w-3" />{{ $t('agents.0178') }}</button>
      </div>
    </footer>
  </section>
</template>
