<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { AlertTriangle, Loader2, MailPlus, ShieldAlert } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetControlApi, type FleetEmailRow } from '@/api/fleetControl'

const props = defineProps<{ row: FleetEmailRow }>()
const emit = defineEmits<{
  (e: 'refresh'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const proposed = computed(() => props.row.address?.split('@')[0] ?? props.row.handle ?? '')
const handle = ref(proposed.value)
const busy = ref(false)
const failure = ref('')

const handleRule = /^[a-z0-9.-]{3,32}$/
const normalized = computed(() => handle.value.trim().toLowerCase())
const invalidHandle = computed(
  () => normalized.value.length > 0 && (!handleRule.test(normalized.value) || !/[a-z]/.test(normalized.value)),
)
const checking = ref(false)
const available = ref<boolean | null>(null)
const hint = ref('')
let checkTimer: number | null = null
let checkSeq = 0
let submitSeq = 0

function clearCheckTimer() {
  if (checkTimer !== null) window.clearTimeout(checkTimer)
  checkTimer = null
}

function scheduleCheck() {
  checkSeq += 1
  checking.value = false
  available.value = null
  hint.value = ''
  failure.value = ''
  clearCheckTimer()
  const value = normalized.value
  if (!value || invalidHandle.value) return
  const seq = checkSeq
  checkTimer = window.setTimeout(() => void checkAvailability(value, seq), 450)
}

watch(normalized, scheduleCheck)

async function checkAvailability(value: string, seq: number) {
  checking.value = true
  try {
    const result = await fleetControlApi.checkHandle(props.row.agent_id, value)
    if (seq !== checkSeq || normalized.value !== value) return
    available.value = result.available
    hint.value = result.reason || (result.available ? i18nText("agents.0530") : i18nText("agents.0531"))
  } catch (err) {
    if (seq !== checkSeq || normalized.value !== value) return
    available.value = null
    hint.value = err instanceof ApiError ? err.message : i18nText("agents.0532")
  } finally {
    if (seq === checkSeq) checking.value = false
  }
}

watch(() => props.row.agent_id, () => {
  checkSeq += 1
  submitSeq += 1
  clearCheckTimer()
  checking.value = false
  busy.value = false
  handle.value = proposed.value
  failure.value = ''
  available.value = null
  hint.value = ''
  scheduleCheck()
})

onBeforeUnmount(() => {
  checkSeq += 1
  clearCheckTimer()
})

async function submit() {
  if (busy.value) return
  const value = normalized.value
  const agentId = props.row.agent_id
  if (available.value === false) {
    failure.value = hint.value || i18nText("agents.0531")
    return
  }
  const seq = ++submitSeq
  busy.value = true
  failure.value = ''
  try {
    const created = await fleetControlApi.provisionMailbox(agentId, value || undefined)
    if (seq !== submitSeq || props.row.agent_id !== agentId) return
    const address = typeof created?.email_address === 'string' ? created.email_address.trim() : ''
    emit('toast', {
      text: address.includes('@') ? i18nText("agents.0533", { 0: address }) : i18nText("agents.0534"),
      tone: 'success',
    })
    emit('refresh')
  } catch (err) {
    if (seq !== submitSeq || props.row.agent_id !== agentId) return
    const text = err instanceof ApiError ? err.message : i18nText("agents.0535")
    failure.value = text
    emit('toast', { text, tone: 'error' })
  } finally {
    if (seq === submitSeq) busy.value = false
  }
}
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-6 py-8 text-center">
    <template v-if="row.mail_state === 'creatable'">
      <div class="flex h-11 w-11 items-center justify-center rounded-xl bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]">
        <MailPlus class="h-5 w-5" />
      </div>
      <div>
        <p class="text-[13px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0536') }}</p>
        <p class="mt-1 max-w-[420px] text-[11px] leading-5 text-[#8A8A93]">{{ row.mail_hint || $t('agents.0537') }}</p>
      </div>
      <div class="flex w-full max-w-[420px] items-center gap-2">
        <div class="flex min-w-0 flex-1 items-center rounded-lg border border-[#EAEAEF] px-2.5 dark:border-[#2A2A31]">
          <input v-model="handle" class="min-w-0 flex-1 bg-transparent py-1.5 text-[12px] text-[#111113] outline-none dark:text-[#E4E4E7]" :placeholder="$t('common.0401')" :disabled="busy" />
          <span class="shrink-0 text-[11px] text-[#8A8A93]">@muse.ai</span>
        </div>
        <button class="inline-flex shrink-0 items-center gap-1 rounded-lg bg-[#18181B] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#18181B] disabled:opacity-50" :disabled="busy || invalidHandle || checking || available === false" @click="submit">
          <Loader2 v-if="busy" class="h-3.5 w-3.5 animate-spin" />{{ busy ? $t('agents.0538') : $t('agents.0539') }}
        </button>
      </div>
      <p v-if="invalidHandle" class="text-[10px] text-[#B42318]">{{ $t('agents.0540') }}</p>
      <p v-else-if="checking" class="text-[10px] text-[#8A8A93]">{{ $t('agents.0541') }}</p>
      <p v-else-if="hint" class="max-w-[420px] text-[10px]" :class="available ? 'text-[#2B8A3E]' : 'text-[#B42318]'">{{ hint }}</p>
      <p v-if="failure" class="max-w-[420px] text-[10px] text-[#B42318]">{{ failure }}</p>
    </template>

    <template v-else-if="row.mail_state === 'unavailable'">
      <div class="flex h-11 w-11 items-center justify-center rounded-xl bg-[#F4F4F5] text-[#8A8A93] dark:bg-[#2A2A31]">
        <ShieldAlert class="h-5 w-5" />
      </div>
      <div>
        <p class="text-[13px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0542') }}</p>
        <p class="mt-1 max-w-[440px] text-[11px] leading-5 text-[#8A8A93]">{{ row.mail_hint || $t('agents.0543') }}</p>
      </div>
    </template>

    <template v-else>
      <div class="flex h-11 w-11 items-center justify-center rounded-xl bg-[#FEF2F2] text-[#B42318] dark:bg-[#7F1D1D]">
        <AlertTriangle class="h-5 w-5" />
      </div>
      <p class="text-[13px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0544') }}</p>
      <p class="max-w-[440px] text-[11px] leading-5 text-[#8A8A93]">{{ row.error || $t('agents.0545') }}</p>
      <button class="rounded-lg border border-[#EAEAEF] px-3 py-1.5 text-[12px] text-[#52525B] hover:bg-[#F7F7F8] dark:border-[#2A2A31] dark:text-[#A1A1AA]" @click="emit('refresh')">{{ $t('agents.0085') }}</button>
    </template>
  </div>
</template>
