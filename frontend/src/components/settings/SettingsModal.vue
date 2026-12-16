<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Settings, Wifi, Bell, KeyRound, Terminal, Copy, X, Brain, Sparkles } from 'lucide-vue-next'
import { settingsApi } from '@/api/settings'
import { ApiError } from '@/api/client'
import SettingsWebhookTab from './SettingsWebhookTab.vue'
import SettingsSecurityTab from './SettingsSecurityTab.vue'
import SettingsPersonalMemoryTab from './SettingsPersonalMemoryTab.vue'
import SettingsDisplayTab from './SettingsDisplayTab.vue'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

type TabKey = 'network' | 'notify' | 'openai' | 'security' | 'memory' | 'display'
const tab = ref<TabKey>('network')
const tabs = computed<Array<{ key: TabKey; label: string; icon: typeof Wifi }>>(() => [
  { key: 'network', label: i18nText("common.10405"), icon: Wifi },
  { key: 'notify', label: i18nText("common.10406"), icon: Bell },
  { key: 'openai', label: i18nText("common.10407"), icon: Terminal },
  { key: 'security', label: i18nText("common.10408"), icon: KeyRound },
  { key: 'memory', label: i18nText("common.10409"), icon: Brain },
  { key: 'display', label: i18nText("common.10402"), icon: Sparkles },
])
const testProxy = ref('')
const savingProxy = ref(false)
const openaiKeyMask = ref('')
const newOpenaiKey = ref('')
const rotatingKey = ref(false)
const checkingNet = ref(false)
const netTargets = ref<Array<{ name: string; ok: boolean; status_code: number | null; latency_ms: number; error: string }>>([])
const apiBaseUrl = typeof window !== 'undefined' ? `${window.location.origin}/v1` : '/v1'
const proxyError = computed(() => {
  const v = testProxy.value.trim()
  if (!v) return ''
  return /^(https?|socks5):\/\/\S+$/i.test(v) ? '' : i18nText("common.0114")
})

async function saveDefaultProxy() {
  if (proxyError.value) return
  savingProxy.value = true
  try {
    const saved = await settingsApi.update({ default_proxy: testProxy.value.trim() })
    testProxy.value = saved.default_proxy || ''
    emit('toast', { text: testProxy.value ? i18nText("common.10410") : i18nText("common.10411"), tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10412"), tone: 'error' })
  } finally { savingProxy.value = false }
}
async function rotateOpenaiKey() {
  rotatingKey.value = true
  try {
    const res = await settingsApi.rotateApiKey()
    newOpenaiKey.value = res.openai_api_key
    openaiKeyMask.value = 'sk-muse-***'
    emit('toast', { text: i18nText("common.10413"), tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10414"), tone: 'error' })
  } finally { rotatingKey.value = false }
}
function copyText(text: string) {
  navigator.clipboard?.writeText(text).then(() => emit('toast', { text: i18nText("common.10415"), tone: 'success' })).catch(() => emit('toast', { text: i18nText("common.10416"), tone: 'error' }))
}
async function runNetworkCheck() {
  checkingNet.value = true
  try {
    const res = await settingsApi.checkNetwork(testProxy.value.trim() || undefined)
    netTargets.value = res.targets || []
    emit('toast', { text: res.ok ? i18nText("common.10417") : i18nText("common.10418"), tone: res.ok ? 'success' : 'error' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10419"), tone: 'error' })
  } finally { checkingNet.value = false }
}
async function loadSettings() {
  try {
    const cfg = await settingsApi.get()
    testProxy.value = cfg.default_proxy || ''
    openaiKeyMask.value = cfg.openai_api_key || ''
    newOpenaiKey.value = ''
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("common.10420"), tone: 'error' })
  }
}
watch(() => props.open, (v) => { if (v) { tab.value = 'network'; loadSettings() } })
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-2.5 z-50 animate-fade" @click.self="emit('close')">
    <div role="dialog" aria-modal="true" :aria-label="$t('agents.0119')" class="w-full max-w-[680px] h-[min(640px,90dvh)] rounded-2xl bg-white shadow-[0_20px_50px_rgba(0,0,0,0.12)] border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-5 py-3.5 border-b border-[#EAEAEF] flex items-center justify-between shrink-0">
        <div class="flex items-center gap-2 font-semibold text-[#111113] text-[15px]"><Settings class="w-4 h-4 text-[#111113]" />{{ $t('agents.0119') }}</div>
        <button :title="$t('vm.0037')" :aria-label="$t('common.6034')" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#52525B] flex items-center justify-center pressable" @click="emit('close')"><X class="w-4 h-4" /></button>
      </div>

      <div class="flex-1 min-h-0 flex flex-col md:flex-row">
        <nav class="md:w-[150px] shrink-0 border-b md:border-b-0 md:border-r border-[#EAEAEF] bg-[#FAFAFB] p-2 flex md:flex-col gap-1 overflow-x-auto no-scrollbar">
          <button v-for="t in tabs" :key="t.key" class="min-h-[40px] px-3 rounded-lg text-left text-xs inline-flex items-center gap-2 whitespace-nowrap pressable" :class="tab === t.key ? 'bg-[#ECECEF] text-[#111113] font-medium' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="tab = t.key">
            <component :is="t.icon" class="w-4 h-4 shrink-0" />{{ t.label }}
          </button>
        </nav>

        <div class="flex-1 min-h-0 overflow-y-auto feishu-scroll p-4 space-y-4 text-xs">
          <template v-if="tab === 'network'">
            <section class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-2.5">
              <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]"><Wifi class="w-4 h-4 text-[#52525B]" />{{ $t('common.10421') }}</div>
              <input v-model="testProxy" type="text" :placeholder="$t('settings.0059')" class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="proxyError ? 'border-[#DC2626]' : 'border-[#EAEAEF]'" />
              <p v-if="proxyError" class="text-[11px] text-[#DC2626]">{{ proxyError }}</p>
              <div class="flex items-center gap-2">
              <button :disabled="savingProxy || !!proxyError" class="min-h-[40px] px-3 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium" @click="saveDefaultProxy">{{ savingProxy ? $t('common.0127') : $t('common.0128') }}</button>
                <button :disabled="checkingNet" class="min-h-[40px] px-3 rounded-xl bg-[#F4F4F5] hover:bg-[#EAEAEF] disabled:opacity-50 text-[#111113] font-medium" @click="runNetworkCheck">{{ checkingNet ? $t('common.10422') : $t('common.10423') }}</button>
              </div>
              <div v-if="netTargets.length" class="flex flex-wrap gap-2 pt-0.5">
                <span v-for="t in netTargets" :key="t.name" class="px-2.5 py-1 rounded-full text-[11px] font-medium border" :class="t.ok ? 'bg-[#F4F4F5] border-[#EAEAEF] text-[#111113]' : 'bg-[#FEF2F2] border-[#FECACA] text-[#DC2626]'">{{ t.name }} · {{ t.ok ? `HTTP ${t.status_code} · ${t.latency_ms}ms` : $t('common.10424', { 0: t.error || $t('settings.0058') }) }}</span>
              </div>
            </section>
          </template>

          <template v-else-if="tab === 'openai'">
            <section class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]"><Terminal class="w-4 h-4 text-[#52525B]" />{{ $t('common.10425') }}</span>
                <button :disabled="rotatingKey" class="min-h-[36px] px-3 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium text-[11px]" @click="rotateOpenaiKey">{{ rotatingKey ? $t('agents.0155') : openaiKeyMask ? $t('common.10426') : $t('common.10427') }}</button>
              </div>
              <div class="flex items-center gap-2 rounded-lg border border-[#EAEAEF] bg-white px-2.5 py-2">
                <span class="shrink-0 text-[11px] text-[#52525B]">{{ $t('common.10428') }}</span>
                <code class="min-w-0 flex-1 truncate font-mono text-[11px] text-[#111113]">{{ apiBaseUrl }}</code>
                <button class="min-h-[32px] shrink-0 rounded border border-[#EAEAEF] bg-[#F4F4F5] px-2 text-[11px] text-[#111113] hover:border-[#18181B] inline-flex items-center gap-1" @click="copyText(apiBaseUrl)"><Copy class="w-3 h-3" />{{ $t('agents.0153') }}</button>
              </div>
              <p class="text-[11px] text-[#52525B]">{{ $t('common.10429') }}<code class="px-1 bg-white rounded border">/v1</code>{{ $t('common.10430') }}<code class="px-1 bg-white rounded border">muse-pool</code>{{ $t('common.10431') }}<code class="px-1 bg-white rounded border">muse:handle</code>。</p>
              <div v-if="newOpenaiKey" class="p-2.5 rounded-lg bg-[#FAFAFB] border border-[#EAEAEF] space-y-1">
                <div class="text-[11px] text-[#111113] font-medium">{{ $t('common.10432') }}</div>
                <div class="flex items-center gap-2"><code class="flex-1 truncate font-mono text-[11px] bg-white px-2 py-1 rounded border">{{ newOpenaiKey }}</code><button class="min-h-[36px] px-2 rounded bg-[#18181B] text-white inline-flex items-center gap-1 text-[11px]" @click="copyText(newOpenaiKey)"><Copy class="w-3 h-3" />{{ $t('agents.0153') }}</button></div>
              </div>
              <p v-else-if="openaiKeyMask" class="text-[11px] text-[#111113] bg-[#F4F4F5] border border-[#EAEAEF] px-2.5 py-1 rounded break-all">{{ $t('common.10433') }}{{ openaiKeyMask }}{{ $t('common.10434') }}</p>
            </section>
          </template>

          <SettingsWebhookTab v-else-if="tab === 'notify'" @toast="emit('toast', $event)" />
          <SettingsPersonalMemoryTab v-if="tab === 'memory'" @toast="emit('toast', $event)" />
          <SettingsDisplayTab v-else-if="tab === 'display'" @toast="emit('toast', $event)" />
          <SettingsSecurityTab v-else-if="tab === 'security'" @toast="emit('toast', $event)" />
        </div>
      </div>
    </div>
  </div>
</template>
