<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { Bell, Send, Save } from 'lucide-vue-next'
import { settingsApi } from '@/api/settings'
import { ApiError } from '@/api/client'
import type { NotificationSettingsOut } from '@/types/muse'

const EVENT_OPTIONS = [
  { key: 'approval', label: i18nText("settings.0029") },
  { key: 'proactive_push', label: i18nText("settings.0030") },
  { key: 'auth_expired', label: i18nText("settings.0031") },
]
const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()
const webhookPreview = ref('')
const webhookInput = ref('')
const webhookType = ref<NotificationSettingsOut['webhook_type']>('auto')
const webhookEvents = ref<string[]>(['approval', 'proactive_push', 'auth_expired'])
const saving = ref(false)
const testing = ref(false)
const webhookTouched = ref(false)
const saveError = ref('')
const testFeedback = ref('')
const testOk = ref(true)

const webhookError = computed(() => {
  const v = webhookInput.value.trim()
  if (!v) return ''
  try {
    const url = new URL(v)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return i18nText("settings.0032")
    return ''
  } catch {
    return i18nText("settings.0033")
  }
})
const showWebhookError = computed(() => webhookTouched.value && !!webhookError.value)

async function load() {
  try {
    const cfg = await settingsApi.get()
    webhookPreview.value = cfg.webhook_url || ''
    webhookType.value = cfg.webhook_type || 'auto'
    webhookEvents.value = cfg.webhook_events || []
  } catch { /* parent already reports load errors */ }
}
function toggleEvent(key: string) {
  webhookEvents.value = webhookEvents.value.includes(key)
    ? webhookEvents.value.filter((e) => e !== key)
    : [...webhookEvents.value, key]
}
async function save() {
  webhookTouched.value = true
  saveError.value = ''
  if (webhookError.value) return
  saving.value = true
  try {
    const patch: Partial<NotificationSettingsOut> = { webhook_type: webhookType.value, webhook_events: webhookEvents.value }
    if (webhookInput.value.trim()) patch.webhook_url = webhookInput.value.trim()
    const saved = await settingsApi.update(patch)
    webhookPreview.value = saved.webhook_url
    webhookInput.value = ''
    emit('toast', { text: i18nText("settings.0034"), tone: 'success' })
  } catch (err) {
    const message = err instanceof ApiError ? err.message : i18nText("settings.0035")
    saveError.value = message
    emit('toast', { text: message, tone: 'error' })
  } finally { saving.value = false }
}
async function sendTest() {
  testing.value = true
  testFeedback.value = ''
  const started = performance.now()
  try {
    const res = await settingsApi.testWebhook()
    const ms = Math.round(performance.now() - started)
    testOk.value = res.delivered
    testFeedback.value = i18nText("settings.0038", { 0: ms, "1": res.delivered ? i18nText("settings.0036") : i18nText("settings.0037") })
    emit('toast', { text: res.delivered ? i18nText("settings.0039") : i18nText("settings.0040"), tone: res.delivered ? 'success' : 'error' })
  } catch (err) {
    const ms = Math.round(performance.now() - started)
    testOk.value = false
    testFeedback.value = err instanceof ApiError
      ? i18nText("settings.0041", { 0: err.status, "1": ms, "2": err.message })
      : i18nText("settings.0042", { 0: ms, "1": err instanceof Error ? err.message : i18nText("roles.0187") })
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("settings.0043"), tone: 'error' })
  } finally { testing.value = false }
}
onMounted(load)
</script>

<template>
  <section class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-3 text-xs">
    <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]"><Bell class="w-4 h-4 text-[#52525B]" />{{ $t('settings.0044') }}</div>
    <p v-if="webhookPreview" class="text-[11px] text-[#111113] bg-[#F4F4F5] border border-[#EAEAEF] px-2.5 py-1 rounded break-all">{{ $t('settings.0045') }}{{ webhookPreview }}{{ $t('settings.0046') }}</p>
    <div class="space-y-1">
      <label class="text-[#52525B] font-medium" for="webhook-url">{{ $t('settings.0047') }}</label>
      <input id="webhook-url" v-model="webhookInput" type="url" :placeholder="$t('settings.0062')" class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="showWebhookError ? 'border-[#DC2626]' : 'border-[#EAEAEF]'" @input="webhookTouched = true" />
      <p v-if="showWebhookError" class="text-[11px] text-[#DC2626]">Webhook URL：{{ webhookError }}</p>
    </div>
    <div class="flex items-center gap-2">
      <span class="text-[#52525B] shrink-0">{{ $t('settings.0048') }}</span>
      <select v-model="webhookType" class="px-2.5 py-1.5 rounded-xl border border-[#EAEAEF] bg-white text-[#111113]">
        <option value="auto">{{ $t('settings.0049') }}</option><option value="feishu">{{ $t('settings.0050') }}</option><option value="wecom">{{ $t('settings.0051') }}</option><option value="bark">Bark (iOS)</option><option value="generic">{{ $t('settings.0052') }}</option>
      </select>
    </div>
    <div class="flex flex-wrap gap-2 pt-1">
      <label v-for="ev in EVENT_OPTIONS" :key="ev.key" class="inline-flex items-center gap-1.5 min-h-10 px-2.5 py-1 rounded-lg border border-[#EAEAEF] bg-white cursor-pointer">
        <input type="checkbox" :checked="webhookEvents.includes(ev.key)" @change="toggleEvent(ev.key)" /><span class="text-[#111113]">{{ ev.label }}</span>
      </label>
    </div>
    <p v-if="saveError" class="text-[11px] text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] px-3 py-2 rounded-lg">{{ $t('settings.0053') }}{{ saveError }}{{ $t('settings.0054') }}</p>
    <div class="flex items-center justify-end gap-2 pt-1">
      <button :disabled="testing" class="min-h-[40px] px-3 rounded-xl border border-[#EAEAEF] bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113] disabled:opacity-50 inline-flex items-center gap-1 font-medium" @click="sendTest"><Send class="w-3.5 h-3.5" />{{ testing ? $t('settings.0055') : $t('settings.0056') }}</button>
      <button :disabled="saving" class="min-h-[40px] px-3.5 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white inline-flex items-center gap-1 font-medium" @click="save"><Save class="w-3.5 h-3.5" />{{ saving ? $t('agents.0381') : $t('settings.0057') }}</button>
    </div>
    <p v-if="testFeedback" class="text-[11px] px-3 py-2 rounded-lg border" :class="testOk ? 'text-[#111113] bg-white border-[#EAEAEF]' : 'text-[#DC2626] bg-[#FEF2F2] border-[#FECACA]'">{{ testFeedback }}</p>
  </section>
</template>
