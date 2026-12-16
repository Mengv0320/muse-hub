<!-- 供「全军团总控 → 安全审计」下方挂载；props: agentId:number；emits: toast({text,tone}) / changed() -->
<template>
  <section class="space-y-3">
    <header class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2">
        <ShieldCheck :size="16" class="text-[#2563EB] dark:text-[#60A5FA]" />
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0425') }}</h3>
      </div>
      <button
        type="button"
        class="flex min-h-[40px] items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24] sm:min-h-[30px]"
        :disabled="loading"
        :aria-label="$t('common.0253')"
        @click="load()"
      >
        <Loader2 v-if="loading" :size="13" class="animate-spin" />
        <RefreshCw v-else :size="13" />
        <span>{{ $t('agents.0162') }}</span>
      </button>
    </header>

    <p v-if="errorText" class="rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">
      {{ errorText }}
    </p>

    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-start justify-between gap-2">
        <div>
          <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0426') }}</h4>
          <p class="mt-0.5 text-[11px] text-[#52525B] dark:text-[#A9AEB8]">{{ $t('agents.0427') }}</p>
        </div>
        <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]">
          {{ rules.length }}{{ $t('agents.0428') }}</span>
      </div>

      <button
        type="button"
        class="mt-3 flex min-h-[40px] w-full items-center justify-center gap-1.5 rounded-lg bg-[#18181B] px-3 text-[11px] font-medium text-white hover:bg-[#27272A] disabled:opacity-50"
        :disabled="busy === 'hub'"
        @click="allowHub"
      >
        <Loader2 v-if="busy === 'hub'" :size="13" class="animate-spin" />
        <Zap v-else :size="13" />
        <span>{{ $t('agents.0429') }}</span>
      </button>

      <div class="mt-2 grid gap-2 sm:grid-cols-[1fr_100px_auto]">
        <input
          v-model="hostInput"
          class="min-h-[40px] rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#111113] outline-none focus:border-[#2563EB] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]"
          :placeholder="$t('agents.0898')"
          maxlength="253"
          :aria-label="$t('common.0268')"
        />
        <input
          v-model="portInput"
          class="min-h-[40px] rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#111113] outline-none focus:border-[#2563EB] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]"
          :placeholder="$t('agents.0899')"
          inputmode="numeric"
          maxlength="5"
          :aria-label="$t('common.0284')"
        />
        <button
          type="button"
          class="flex min-h-[40px] items-center justify-center gap-1 rounded-lg border border-[#2563EB] px-3 text-[11px] font-medium text-[#2563EB] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#60A5FA] dark:text-[#60A5FA] dark:hover:bg-[#1E2430]"
          :disabled="!canAdd"
          @click="addRule"
        >
          <Plus :size="13" />
          <span>{{ $t('agents.0430') }}</span>
        </button>
      </div>

      <p v-if="draftDirty" class="mt-1.5 flex items-center gap-2 text-[11px] text-[#B45309]">
        <span class="min-w-0 flex-1 truncate">{{ $t('agents.0431') }}{{ hostInput.trim() || $t('agents.0432') }}<template v-if="portInput.trim()">:{{ portInput.trim() }}</template>{{ $t('agents.0175') }}</span>
        <button type="button" class="min-h-10 shrink-0 rounded-lg border border-[#EAEAEF] px-2 text-[11px] text-[#52525B] dark:border-[#34343C] dark:text-[#D4D4D8]" @click="resetDraft">{{ $t('agents.0176') }}</button>
      </p>

      <p v-if="!rules.length" class="mt-3 text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0433') }}</p>
      <ul v-else class="mt-3 space-y-1.5">
        <li
          v-for="rule in rules"
          :key="ruleKey(rule)"
          class="flex items-center justify-between gap-2 rounded-lg border border-[#F1F1F3] px-2.5 py-1.5 dark:border-[#2A2A31]"
        >
          <div class="min-w-0">
            <p class="truncate font-mono text-[11px] text-[#111113] dark:text-[#E5E6EB]">
              {{ rule.host }}<span v-if="rule.port">:{{ rule.port }}</span>
            </p>
            <p v-if="rule.note" class="truncate text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ rule.note }}</p>
          </div>
          <button
            type="button"
            class="flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg text-[#8A8A93] hover:bg-[#FEF2F2] hover:text-[#DC2626] dark:text-[#8A8A93] dark:hover:bg-[#2A1A1A] sm:min-h-[28px] sm:min-w-[28px]"
            :disabled="busy === 'rules'"
            :aria-label="$t('agents.0434', { 0: rule.host })"
            @click="removeRule(rule)"
           :title="$t('agents.0434', { 0: rule.host })">
            <Trash2 :size="13" />
          </button>
        </li>
      </ul>
    </div>

    <FirewallProtocolSection
      :protocols="overview?.protocols || []"
      :busy="busy === 'protocol'"
      @save="saveProtocol"
    />
    <FirewallInventorySection :inventory="overview?.inventory?.data || null" :error="overview?.inventory?.error || ''" />
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Loader2, Plus, RefreshCw, ShieldCheck, Trash2, Zap } from 'lucide-vue-next'
import { firewallNativeApi, type FirewallNetworkRule, type FirewallOverview } from '@/api/firewallNative'
import FirewallInventorySection from './FirewallInventorySection.vue'
import FirewallProtocolSection from './FirewallProtocolSection.vue'

const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'changed'): void
}>()

const overview = ref<FirewallOverview | null>(null)
const loading = ref(false)
const busy = ref('')
const errorText = ref('')
const hostInput = ref('')
const portInput = ref('')
let loadSeq = 0
let actionSeq = 0

const rules = computed<FirewallNetworkRule[]>(() => overview.value?.network_rules || [])
const canAdd = computed(() => hostInput.value.trim().length > 0 && !busy.value)
const draftDirty = computed(() => hostInput.value.trim().length > 0 || portInput.value.trim().length > 0)
const HOSTNAME_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$/

function isValidHost(host: string): boolean {
  if (!host || host.length > 253) return false
  if (/^(?:\d{1,3}\.){3}\d{1,3}$/.test(host)) return host.split('.').every((part) => Number(part) <= 255)
  return host.includes(':') ? /^[0-9a-f:]+$/i.test(host) : HOSTNAME_RE.test(host)
}

function resetDraft(): void { hostInput.value = ''; portInput.value = '' }

function ruleKey(rule: FirewallNetworkRule): string {
  return `${rule.host.toLowerCase()}:${rule.port || 0}`
}

function toast(text: string, tone: 'info' | 'success' | 'error'): void {
  emit('toast', { text, tone })
}

function fail(reason: unknown, fallback: string): void {
  toast(reason instanceof Error && reason.message ? reason.message : fallback, 'error')
}

function applyRules(rows: FirewallNetworkRule[]): void {
  if (overview.value) overview.value = { ...overview.value, network_rules: rows }
}

async function load(): Promise<void> {
  const agentId = props.agentId
  const seq = ++loadSeq
  loading.value = true
  errorText.value = ''
  try {
    const next = await firewallNativeApi.overview(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    overview.value = next
  } catch (reason) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    fail(reason, i18nText("agents.0412"))
    errorText.value = reason instanceof Error && reason.message ? reason.message : i18nText("agents.0412")
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function allowHub(): Promise<void> {
  const agentId = props.agentId
  const seq = ++actionSeq
  busy.value = 'hub'
  try {
    const result = await firewallNativeApi.allowHub(agentId)
    if (seq !== actionSeq || props.agentId !== agentId) return
    applyRules(result.rules)
    toast(result.added ? i18nText("agents.0413") : i18nText("agents.0414"), result.added ? 'success' : 'info')
    emit('changed')
  } catch (reason) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    fail(reason, i18nText("agents.0415"))
  } finally {
    if (seq === actionSeq) busy.value = ''
  }
}

async function addRule(): Promise<void> {
  const host = hostInput.value.trim().toLowerCase()
  if (!host) return
  if (!isValidHost(host)) {
    toast(i18nText("agents.0416"), 'error')
    return
  }
  const port = portInput.value.trim() ? Number(portInput.value.trim()) : undefined
  if (port !== undefined && (!Number.isInteger(port) || port < 1 || port > 65535)) {
    toast(i18nText("agents.0417"), 'error')
    return
  }
  if (rules.value.some((rule) => ruleKey(rule) === `${host}:${port || 0}`)) {
    toast(i18nText("agents.0418"), 'error')
    return
  }
  const rows = [...rules.value.map((item) => ({ host: item.host, port: item.port || undefined, note: item.note || '' })), { host, port }]
  const agentId = props.agentId
  const seq = ++actionSeq
  busy.value = 'rules'
  try {
    const result = await firewallNativeApi.updateNetworkRules(agentId, rows)
    if (seq !== actionSeq || props.agentId !== agentId) return
    applyRules(result.rules)
    hostInput.value = ''
    portInput.value = ''
    toast(i18nText("agents.0419"), 'success')
    emit('changed')
  } catch (reason) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    fail(reason, i18nText("agents.0420"))
  } finally {
    if (seq === actionSeq) busy.value = ''
  }
}

async function removeRule(target: FirewallNetworkRule): Promise<void> {
  const rows = rules.value
    .filter((item) => ruleKey(item) !== ruleKey(target))
    .map((item) => ({ host: item.host, port: item.port || undefined, note: item.note || '' }))
  const agentId = props.agentId
  const seq = ++actionSeq
  busy.value = 'rules'
  try {
    const result = await firewallNativeApi.updateNetworkRules(agentId, rows)
    if (seq !== actionSeq || props.agentId !== agentId) return
    applyRules(result.rules)
    toast(i18nText("agents.0421"), 'success')
    emit('changed')
  } catch (reason) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    fail(reason, i18nText("agents.0422"))
  } finally {
    if (seq === actionSeq) busy.value = ''
  }
}

async function saveProtocol(payload: { key: string; mode: string }): Promise<void> {
  const agentId = props.agentId
  const seq = ++actionSeq
  busy.value = 'protocol'
  try {
    const result = await firewallNativeApi.updateProtocolMode(agentId, payload.key, payload.mode)
    if (seq !== actionSeq || props.agentId !== agentId) return
    if (overview.value) {
      overview.value = {
        ...overview.value,
        protocols: overview.value.protocols.map((item) =>
          item.key === result.key ? { ...item, mode: result.mode } : item,
        ),
      }
    }
    const labels: Record<string, string> = { deny: i18nText("agents.0403"), ask: i18nText("agents.0396"), allow: i18nText("agents.0404") }
    toast(i18nText("agents.0423", { 0: result.title || result.key, "1": labels[result.mode] || result.mode }), 'success')
    emit('changed')
  } catch (reason) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    fail(reason, i18nText("agents.0424"))
  } finally {
    if (seq === actionSeq) busy.value = ''
  }
}

watch(
  () => props.agentId,
  () => {
    loadSeq += 1
    actionSeq += 1
    overview.value = null
    hostInput.value = ''
    portInput.value = ''
    errorText.value = ''
    busy.value = ''
    loading.value = false
    void load()
  },
  { immediate: true },
)
</script>
