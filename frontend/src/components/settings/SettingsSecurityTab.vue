<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { Gauge, KeyRound } from 'lucide-vue-next'
import { authApi } from '@/api/auth'
import { settingsApi } from '@/api/settings'
import { ApiError } from '@/api/client'

const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()
const oldPwd = ref('')
const newPwd = ref('')
const confirmPwd = ref('')
const saving = ref(false)
const threshold = ref(15)
const loadingThreshold = ref(false)
const savingThreshold = ref(false)
const pwdTouched = ref(false)
const pwdSaveError = ref('')
const oldPwdError = computed(() => (pwdTouched.value && !oldPwd.value ? i18nText("settings.0007") : ''))
const newPwdError = computed(() => {
  if (!newPwd.value) return pwdTouched.value ? i18nText("settings.0008") : ''
  return newPwd.value.length < 6 ? i18nText("settings.0009", { 0: newPwd.value.length }) : ''
})
const confirmPwdError = computed(() => {
  if (!confirmPwd.value) return pwdTouched.value ? i18nText("settings.0010") : ''
  return confirmPwd.value !== newPwd.value ? i18nText("settings.0011") : ''
})

async function changePassword() {
  pwdTouched.value = true
  pwdSaveError.value = ''
  if (oldPwdError.value || newPwdError.value || confirmPwdError.value) return
  saving.value = true
  try {
    await authApi.changePassword(oldPwd.value, newPwd.value)
    oldPwd.value = newPwd.value = confirmPwd.value = ''
    pwdTouched.value = false
    emit('toast', { text: i18nText("settings.0012"), tone: 'success' })
  } catch (err) {
    pwdSaveError.value = err instanceof ApiError ? err.message : i18nText("settings.0013")
    emit('toast', { text: pwdSaveError.value, tone: 'error' })
  } finally { saving.value = false }
}

async function loadThreshold() {
  loadingThreshold.value = true
  try {
    const settings = await settingsApi.get()
    threshold.value = settings.quota_yield_threshold ?? 15
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("settings.0014"), tone: 'error' })
  } finally { loadingThreshold.value = false }
}

async function saveThreshold() {
  const value = Number(threshold.value)
  if (!Number.isInteger(value) || value < 0 || value > 50) {
    return emit('toast', { text: i18nText("settings.0015"), tone: 'error' })
  }
  savingThreshold.value = true
  try {
    const settings = await settingsApi.updateQuotaYieldThreshold(value)
    threshold.value = settings.quota_yield_threshold ?? value
    emit('toast', { text: i18nText("settings.0016"), tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("settings.0017"), tone: 'error' })
  } finally { savingThreshold.value = false }
}

onMounted(loadThreshold)
</script>

<template>
  <div class="space-y-3">
    <form class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-2.5 text-xs" @submit.prevent="changePassword">
      <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]"><KeyRound class="w-4 h-4 text-[#52525B]" />{{ $t('settings.0018') }}</div>
      <div class="space-y-1">
        <input v-model="oldPwd" type="password" required :placeholder="$t('common.6253')" :aria-label="$t('common.6253')" class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="oldPwdError ? 'border-[#DC2626]' : 'border-[#EAEAEF]'" @input="pwdTouched = true" />
        <p v-if="oldPwdError" class="text-[11px] text-[#DC2626]">{{ $t('settings.0019') }}{{ oldPwdError }}</p>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <div class="space-y-1">
          <input v-model="newPwd" type="password" required minlength="6" :placeholder="$t('settings.0061')" :aria-label="$t('common.6364')" class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="newPwdError ? 'border-[#DC2626]' : 'border-[#EAEAEF]'" @input="pwdTouched = true" />
          <p v-if="newPwdError" class="text-[11px] text-[#DC2626]">{{ $t('settings.0020') }}{{ newPwdError }}</p>
        </div>
        <div class="space-y-1">
          <input v-model="confirmPwd" type="password" required minlength="6" :placeholder="$t('common.6476')" :aria-label="$t('common.6476')" class="w-full px-3 py-2 rounded-xl border bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" :class="confirmPwdError ? 'border-[#DC2626]' : 'border-[#EAEAEF]'" @input="pwdTouched = true" />
          <p v-if="confirmPwdError" class="text-[11px] text-[#DC2626]">{{ $t('settings.0021') }}{{ confirmPwdError }}</p>
        </div>
      </div>
      <p v-if="pwdSaveError" class="text-[11px] text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] px-3 py-2 rounded-lg">{{ $t('settings.0022') }}{{ pwdSaveError }}{{ $t('settings.0023') }}</p>
      <div class="flex justify-end pt-1"><button type="submit" :disabled="saving" class="min-h-[40px] px-3.5 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium">{{ saving ? $t('settings.0024') : $t('settings.0025') }}</button></div>
    </form>

    <form class="p-4 rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] space-y-2.5 text-xs" @submit.prevent="saveThreshold">
      <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]"><Gauge class="w-4 h-4 text-[#52525B]" />{{ $t('settings.0026') }}</div>
      <p class="text-[11px] leading-5 text-[#52525B]">{{ $t('settings.0027') }}</p>
      <div class="flex items-center gap-2">
        <input v-model.number="threshold" type="number" min="0" max="50" step="1" :disabled="loadingThreshold || savingThreshold" class="w-24 px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B] disabled:opacity-50" />
        <span class="text-[#52525B]">%（0~50）</span>
        <button type="submit" :disabled="loadingThreshold || savingThreshold" class="ml-auto min-h-[40px] px-3.5 rounded-xl bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium">{{ savingThreshold ? $t('agents.0381') : $t('settings.0028') }}</button>
      </div>
    </form>
  </div>
</template>
