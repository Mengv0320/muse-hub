<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import {
  AlertTriangle,
  AudioLines,
  Globe,
  Loader2,
  MonitorSmartphone,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
} from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import {
  nativeExtrasApi,
  type DeviceVoiceBundle,
  type PairedNode,
  type VoiceOption,
} from '@/api/nativeExtras'
import VoiceCatalogPane from './VoiceCatalogPane.vue'

const props = defineProps<{ agentId: number | null; active?: boolean }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const loading = ref(false)
const bundle = ref<DeviceVoiceBundle | null>(null)
const failure = ref('')
const saving = ref('')
const clearing = ref(false)
const confirmClear = ref(false)
const refreshing = ref(false)
const taskId = ref('')
let loadSeq = 0
let actionSeq = 0

const nodes = computed<PairedNode[]>(() => bundle.value?.nodes ?? [])
const voice = computed(() => bundle.value?.voice ?? null)
const available = computed<VoiceOption[]>(() => voice.value?.available ?? [])
const voiceErrors = computed(() =>
  Object.entries(voice.value?.errors ?? {}).map(([key, message]) => ({
    label: key === 'active' ? i18nText("agents.0073") : key === 'available' ? i18nText("agents.0074") : key,
    message,
  })),
)

function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}

function errText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

async function load() {
  const agentId = props.agentId
  if (!agentId) {
    failure.value = i18nText("agents.0075")
    return
  }
  const seq = ++loadSeq
  loading.value = true
  failure.value = ''
  try {
    const next = await nativeExtrasApi.deviceVoice(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    bundle.value = next
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    bundle.value = null
    failure.value = errText(err, i18nText("agents.0076"))
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function selectVoice(option: VoiceOption) {
  if (!props.agentId || saving.value) return
  const agentId = props.agentId
  const seq = ++actionSeq
  saving.value = option.id
  try {
    const result = await nativeExtrasApi.setVoice(agentId, option.id)
    if (seq !== actionSeq || props.agentId !== agentId) return
    if (bundle.value) {
      bundle.value = {
        ...bundle.value,
        voice: {
          ...bundle.value.voice,
          voice_id: result.voice_id,
          voice_name: result.voice_name,
          available: bundle.value.voice.available.map((item) => ({
            ...item,
            selected: item.id === result.voice_id,
          })),
        },
      }
    }
    toast(i18nText("agents.0077", { 0: result.voice_name }), 'success')
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    toast(errText(err, i18nText("agents.0078")), 'error')
  } finally {
    if (seq === actionSeq) saving.value = ''
  }
}

async function clearCookies() {
  if (!props.agentId || clearing.value) return
  const agentId = props.agentId
  clearing.value = true
  try {
    const result = await nativeExtrasApi.clearBrowserCookies(agentId)
    if (props.agentId !== agentId) return
    toast(result.detail || i18nText("agents.0079"), 'success')
    confirmClear.value = false
  } catch (err) {
    if (props.agentId !== agentId) return
    toast(errText(err, i18nText("agents.0080")), 'error')
  } finally {
    clearing.value = false
  }
}

async function refreshEnvironment() {
  const id = taskId.value.trim()
  if (!props.agentId || !id || refreshing.value) {
    if (!id) toast(i18nText("agents.0081"), 'info')
    return
  }
  const agentId = props.agentId
  refreshing.value = true
  try {
    const result = await nativeExtrasApi.refreshBrowserEnvironment(agentId, id)
    if (props.agentId !== agentId) return
    toast(result.detail || i18nText("agents.0082", { 0: id }), 'success')
  } catch (err) {
    if (props.agentId !== agentId) return
    toast(errText(err, i18nText("agents.0083")), 'error')
  } finally {
    refreshing.value = false
  }
}

watch(
  () => [props.active !== false, props.agentId],
  ([active]) => {
    if (!active) return
    loadSeq += 1
    actionSeq += 1
    bundle.value = null
    failure.value = ''
    taskId.value = ''
    confirmClear.value = false
    void load()
  },
  { immediate: true },
)
</script>

<template>
  <div class="space-y-4">
    <div v-if="loading" class="flex items-center justify-center gap-2 py-10 text-xs text-[#8A8A93] dark:text-[#A1A1AA]">
      <Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0084') }}</div>

    <div v-else-if="failure" class="space-y-3 rounded-xl border border-[#FEF2F2] bg-[#FEF2F2]/60 p-4 dark:border-[#2A1A1A] dark:bg-[#2A1A1A]/40">
      <div class="flex items-center gap-2 text-xs font-medium text-[#DC2626] dark:text-[#F87171]">
        <AlertTriangle class="h-4 w-4" />{{ failure }}
      </div>
      <button
        class="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-3 py-1.5 text-[12px] text-[#52525B] hover:bg-white dark:border-[#34343C] dark:text-[#D4D4D8] dark:hover:bg-[#1E1F24]"
        @click="load"
      >
        <RefreshCw class="h-3.5 w-3.5" />{{ $t('agents.0085') }}</button>
    </div>

    <template v-else-if="bundle">
      <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="flex items-center gap-2 text-xs font-semibold text-[#111113] dark:text-[#E5E6EB]">
            <MonitorSmartphone class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0086') }}</h3>
          <span class="text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ nodes.length }}{{ $t('agents.0087') }}</span>
        </div>
        <p v-if="!nodes.length" class="rounded-lg border border-dashed border-[#EAEAEF] px-4 py-5 text-center text-[11px] text-[#8A8A93] dark:border-[#34343C] dark:text-[#8A8A93]">{{ $t('agents.0088') }}</p>
        <div v-for="node in nodes" :key="node.id" class="mb-2 rounded-lg bg-[#F4F4F5] px-3 py-2.5 last:mb-0 dark:bg-[#1E1F24]">
          <div class="flex items-center justify-between gap-2">
            <div class="flex min-w-0 items-center gap-2">
              <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="node.online ? 'bg-[#10B981]' : 'bg-[#D4D4D8] dark:bg-[#52525B]'"></span>
              <span class="truncate text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ node.name }}</span>
              <span class="shrink-0 rounded bg-white px-1.5 py-0.5 text-[10px] text-[#8A8A93] dark:bg-[#17181C] dark:text-[#A1A1AA]">{{ node.platform }}</span>
            </div>
            <span class="shrink-0 text-[10px]" :class="node.online ? 'text-[#059669] dark:text-[#34D399]' : 'text-[#8A8A93] dark:text-[#8A8A93]'">{{ node.online ? $t('agents.0089') : $t('agents.0056') }}</span>
          </div>
          <p v-if="node.model" class="mt-1 truncate text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ node.model }}</p>
          <div v-if="node.commands.length" class="mt-1.5 flex flex-wrap gap-1">
            <span
              v-for="command in node.commands.slice(0, 8)"
              :key="command"
              class="rounded bg-[#F4F4F5] px-1.5 py-0.5 text-[10px] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]"
            >{{ command }}</span>
            <span v-if="node.commands.length > 8" class="px-1 text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">+{{ node.commands.length - 8 }}</span>
          </div>
          <p v-else class="mt-1 text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0090') }}</p>
        </div>
      </section>

      <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="flex items-center gap-2 text-xs font-semibold text-[#111113] dark:text-[#E5E6EB]">
            <AudioLines class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0091') }}</h3>
          <span class="rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] font-medium text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">
            {{ voice?.voice_name || $t('agents.0092') }}
          </span>
        </div>
        <div class="mb-3 rounded-lg bg-[#F4F4F5] px-3 py-2.5 dark:bg-[#1E1F24]">
          <p class="text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0093') }}</p>
          <p class="truncate text-[11px] font-medium text-[#111113] dark:text-[#D4D4D8]">{{ voice?.voice_id || $t('agents.0094') }}</p>
          <p class="mt-1.5 text-[12px] leading-5 text-[#52525B] dark:text-[#A1A1AA]">{{ voice?.sample_line || $t('agents.0095') }}</p>
        </div>
        <p v-if="!available.length" class="rounded-lg border border-dashed border-[#EAEAEF] px-4 py-4 text-center text-[11px] text-[#8A8A93] dark:border-[#34343C] dark:text-[#8A8A93]">{{ $t('agents.0096') }}</p>
        <div class="grid gap-2 sm:grid-cols-2">
          <button
            v-for="option in available"
            :key="option.id"
            class="min-h-10 rounded-lg border px-3 py-2 text-left transition disabled:opacity-60"
            :class="option.selected
              ? 'border-[#2563EB] bg-[#F4F4F5] dark:border-[#60A5FA] dark:bg-[#1E2430]'
              : 'border-[#EAEAEF] hover:border-[#2563EB]/50 hover:bg-[#F4F4F5] dark:border-[#34343C] dark:hover:bg-[#1E1F24]'"
            :disabled="!!saving"
            @click="selectVoice(option)"
          >
            <span class="flex items-center justify-between gap-1">
              <span class="truncate text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ option.name }}</span>
              <Loader2 v-if="saving === option.id" class="h-3 w-3 shrink-0 animate-spin text-[#2563EB]" />
              <Sparkles v-else-if="option.selected" class="h-3 w-3 shrink-0 text-[#2563EB] dark:text-[#60A5FA]" />
            </span>
            <span class="mt-1 block truncate text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ option.description || option.sample_line }}</span>
          </button>
        </div>
        <div v-if="voiceErrors.length" class="mt-2 space-y-1">
          <p v-for="error in voiceErrors" :key="error.label" class="text-[10px] text-[#DC2626] dark:text-[#F87171]">{{ error.label }}：{{ error.message }}</p>
        </div>
      </section>

      <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h3 class="mb-1 flex items-center gap-2 text-xs font-semibold text-[#111113] dark:text-[#E5E6EB]">
          <Globe class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0097') }}</h3>
        <p class="mb-3 text-[11px] text-[#8A8A93] dark:text-[#A1A1AA]">{{ $t('agents.0098') }}</p>
        <div class="mb-3 flex items-center gap-2">
          <input
            v-model="taskId"
            class="min-h-10 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-white px-2.5 py-1.5 text-[12px] text-[#111113] outline-none placeholder:text-[#8A8A93] focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#17181C] dark:text-[#D4D4D8] dark:placeholder:text-[#8A8A93]"
            :placeholder="$t('agents.0879')"
          />
          <button
            class="inline-flex min-h-10 shrink-0 items-center gap-1 rounded-lg border border-[#EAEAEF] px-2.5 py-1.5 text-[11px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#34343C] dark:text-[#D4D4D8] dark:hover:bg-[#1E1F24]"
            :disabled="refreshing"
            @click="refreshEnvironment"
          >
            <Loader2 v-if="refreshing" class="h-3 w-3 animate-spin" />
            <RefreshCw v-else class="h-3 w-3" />{{ $t('agents.0099') }}</button>
        </div>
        <div v-if="confirmClear" class="space-y-2 rounded-lg bg-[#FEF2F2] px-3 py-2.5 dark:bg-[#2A1A1A]/60">
          <p class="flex items-start gap-1.5 text-[11px] leading-4 text-[#DC2626] dark:text-[#F87171]">
            <ShieldAlert class="mt-0.5 h-3.5 w-3.5 shrink-0" />{{ $t('agents.0100') }}</p>
          <div class="flex items-center justify-end gap-1.5">
            <button
              class="min-h-10 rounded-md bg-[#DC2626] px-2.5 py-1 text-[10px] font-medium text-white disabled:opacity-50"
              :disabled="clearing"
              @click="clearCookies"
            >{{ clearing ? $t('agents.0101') : $t('agents.0102') }}</button>
            <button class="min-h-10 rounded-md px-1.5 py-1 text-[10px] text-[#8A8A93] dark:text-[#A1A1AA]" @click="confirmClear = false">{{ $t('agents.0048') }}</button>
          </div>
        </div>
        <button
          v-else
          class="inline-flex min-h-10 w-full items-center justify-center gap-1.5 rounded-lg border border-[#FEF2F2] px-3 py-2 text-[12px] text-[#DC2626] hover:bg-[#FEF2F2] dark:border-[#2A1A1A] dark:text-[#F87171] dark:hover:bg-[#2A1A1A]"
          @click="confirmClear = true"
        >
          <Trash2 class="h-3.5 w-3.5" />{{ $t('agents.0103') }}</button>
      </section>
    </template>
    <VoiceCatalogPane v-if="agentId" :agent-id="agentId" />
  </div>
</template>
