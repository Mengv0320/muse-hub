<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { AlertTriangle, Cable, Loader2, Plus, RefreshCw, Trash2 } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetControlExtApi, type FleetCustomConnector } from '@/api/fleetControlExt'

const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const rows = ref<FleetCustomConnector[]>([])
const loading = ref(false)
const failure = ref('')
const formOpen = ref(false)
const name = ref('')
const endpoint = ref('')
const description = ref('')
const submitting = ref(false)
const pendingDelete = ref('')
const deleting = ref('')
let loadSeq = 0
let actionSeq = 0

const urlValid = computed(() => /^https?:\/\/[^\s]+$/i.test(endpoint.value.trim()))
const nameValid = computed(() => name.value.trim().length > 0 && name.value.trim().length <= 80)
const canSubmit = computed(() => nameValid.value && urlValid.value && !submitting.value)

const failureText = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback)

function resetForm() {
  name.value = ''
  endpoint.value = ''
  description.value = ''
  formOpen.value = false
}

async function load() {
  const agentId = props.agentId
  if (!agentId) return
  const seq = ++loadSeq
  loading.value = true
  failure.value = ''
  try {
    const next = await fleetControlExtApi.customConnectors(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    rows.value = next
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    failure.value = failureText(err, i18nText("agents.0475"))
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function submit() {
  if (!canSubmit.value) return
  const agentId = props.agentId
  const seq = ++actionSeq
  submitting.value = true
  try {
    await fleetControlExtApi.createCustomConnector(agentId, {
      name: name.value.trim(),
      endpoint: endpoint.value.trim(),
      ...(description.value.trim() ? { description: description.value.trim() } : {}),
    })
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: i18nText("agents.0476"), tone: 'success' })
    resetForm()
    await load()
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: failureText(err, i18nText("agents.0477")), tone: 'error' })
  } finally {
    if (seq === actionSeq) submitting.value = false
  }
}

async function remove(connectorId: string) {
  const agentId = props.agentId
  const seq = ++actionSeq
  deleting.value = connectorId
  try {
    await fleetControlExtApi.deleteCustomConnector(agentId, connectorId)
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: i18nText("agents.0478"), tone: 'success' })
    pendingDelete.value = ''
    await load()
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: failureText(err, i18nText("agents.0479")), tone: 'error' })
  } finally {
    if (seq === actionSeq) deleting.value = ''
  }
}

onMounted(load)
watch(
  () => props.agentId,
  () => {
    loadSeq += 1
    actionSeq += 1
    rows.value = []
    failure.value = ''
    loading.value = false
    pendingDelete.value = ''
    resetForm()
    void load()
  },
)
</script>

<template>
  <div class="space-y-3">
    <div class="flex items-start justify-between gap-2">
      <div>
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0480') }}</h3>
        <p class="mt-0.5 text-[11px] leading-5 text-[#8A8A93] dark:text-[#A9AEB8]">{{ $t('agents.0481') }}</p>
      </div>
      <div class="flex shrink-0 items-center gap-1">
        <button type="button" class="inline-flex min-h-10 items-center gap-1 rounded-lg border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" :disabled="loading" @click="load">
          <RefreshCw class="h-3 w-3" :class="{ 'animate-spin': loading }" />{{ $t('agents.0162') }}</button>
        <button type="button" class="inline-flex min-h-10 items-center gap-1 rounded-lg bg-[#18181B] px-2 py-1 text-[11px] text-white" @click="formOpen = !formOpen">
          <Plus class="h-3 w-3" />{{ $t('agents.0482') }}</button>
      </div>
    </div>

    <p v-if="failure" class="flex items-start gap-1.5 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A]">
      <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" />{{ failure }}
    </p>

    <form v-if="formOpen" class="space-y-2 rounded-xl border border-[#EAEAEF] bg-white p-3 dark:border-[#2A2A31] dark:bg-[#17181C]" @submit.prevent="submit">
      <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">{{ $t('agents.0483') }}<input v-model="name" maxlength="80" :placeholder="$t('agents.0883')" class="mt-1 w-full rounded-lg border border-[#EAEAEF] min-h-10 bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]" />
      </label>
      <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">{{ $t('agents.0484') }}<input v-model="endpoint" maxlength="500" placeholder="https://mcp.example.com/sse" class="mt-1 w-full rounded-lg border border-[#EAEAEF] min-h-10 bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]" />
      </label>
      <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">{{ $t('agents.0485') }}<input v-model="description" maxlength="300" :placeholder="$t('common.0338')" class="mt-1 w-full rounded-lg border border-[#EAEAEF] min-h-10 bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]" />
      </label>
      <p v-if="endpoint && !urlValid" class="text-[11px] text-[#DC2626]">{{ $t('agents.0486') }}</p>
      <div class="flex justify-end gap-1">
        <button type="button" class="min-h-10 rounded-lg border border-[#EAEAEF] px-3 py-1.5 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" @click="resetForm">{{ $t('agents.0048') }}</button>
        <button type="submit" class="inline-flex min-h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 py-1.5 text-[11px] font-medium text-white disabled:opacity-50" :disabled="!canSubmit">
          <Loader2 v-if="submitting" class="h-3 w-3 animate-spin" />{{ $t('agents.0178') }}</button>
      </div>
    </form>

    <p v-if="loading && !rows.length" class="flex items-center gap-1 text-[11px] text-[#8A8A93]">
      <Loader2 class="h-3 w-3 animate-spin" />{{ $t('agents.0487') }}</p>
    <p v-else-if="!rows.length" class="rounded-xl border border-dashed border-[#EAEAEF] px-3 py-6 text-center text-[11px] text-[#8A8A93] dark:border-[#2A2A31]">{{ $t('agents.0488') }}</p>
    <ul v-else class="divide-y divide-[#F1F1F3] rounded-xl border border-[#EAEAEF] bg-white dark:divide-[#2A2A31] dark:border-[#2A2A31] dark:bg-[#17181C]">
      <li v-for="row in rows" :key="row.id" class="flex items-center justify-between gap-2 px-3 py-2.5">
        <div class="flex min-w-0 items-start gap-2">
          <Cable class="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2563EB] dark:text-[#60A5FA]" />
          <div class="min-w-0">
            <p class="truncate text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ row.name || row.id }}<span v-if="row.status" class="ml-1 text-[11px] text-[#8A8A93]">（{{ row.status }}）</span></p>
            <p class="truncate text-[11px] text-[#8A8A93]">{{ row.endpoint || $t('agents.0489') }}</p>
            <p v-if="row.description" class="truncate text-[11px] text-[#8A8A93]">{{ row.description }}</p>
          </div>
        </div>
        <div v-if="pendingDelete === row.id" class="flex shrink-0 items-center gap-1">
          <button type="button" class="min-h-10 rounded-md bg-[#DC2626] px-2 py-1 text-[11px] text-white disabled:opacity-50" :disabled="deleting === row.id" @click="remove(row.id)">{{ $t('agents.0269') }}</button>
          <button type="button" class="min-h-10 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" @click="pendingDelete = ''">{{ $t('agents.0048') }}</button>
        </div>
        <button v-else type="button" class="inline-flex min-h-10 shrink-0 items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#DC2626] dark:border-[#2A2A31]" @click="pendingDelete = row.id">
          <Trash2 class="h-3 w-3" />{{ $t('agents.0270') }}</button>
      </li>
    </ul>
  </div>
</template>
