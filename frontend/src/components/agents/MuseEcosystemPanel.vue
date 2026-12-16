<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { CircleUserRound, ListChecks, Loader2, Megaphone, MessageSquareText, RefreshCw, Wallet } from 'lucide-vue-next'
import { museExtensionsApi, type JsonRecord } from '@/api/museExtensions'

const props = defineProps<{ agentId: number }>()
const data = ref<JsonRecord | null>(null)
const loading = ref(false)
const error = ref('')

const rec = (value: unknown): JsonRecord =>
  value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as JsonRecord) : {}
const rows = (value: unknown): JsonRecord[] =>
  Array.isArray(value) ? value.filter((item) => item !== null && typeof item === 'object') as JsonRecord[] : []
const texts = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
const text = (value: unknown): string =>
  typeof value === 'string' ? value.trim() : typeof value === 'number' && Number.isFinite(value) ? String(value) : ''
const formatTime = (value: unknown): string =>
  typeof value === 'number' && value > 0 ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'

const identity = computed(() => rec(data.value?.identity))
const wallet = computed(() => rec(data.value?.wallet))
const paymentMethods = computed(() => rows(wallet.value.payment_methods))
const announcementText = computed(() => {
  const value = data.value?.announcements
  if (value === null || value === undefined) return i18nText("agents.0720")
  if (Array.isArray(value)) return i18nText("agents.0721", { 0: value.length })
  const item = rec(value)
  return text(item.title) || text(item.message) || i18nText("agents.0722")
})
const onboardingState = computed(() => rec(data.value?.onboarding_state))
const onboardingQuestions = computed(() => rows(rec(data.value?.onboarding_questions).questions))
const onboardingTasks = computed(() => rows(rec(data.value?.onboarding_tasks).tasks))
const onboardingVariants = computed(() => texts(rec(data.value?.onboarding_variants).variants))
const onboardingIdentity = computed(() => rec(data.value?.onboarding_identity))
const assistantNames = computed(() => texts(onboardingIdentity.value.assistant_names).slice(0, 8))
const vibes = computed(() => texts(onboardingIdentity.value.vibes).join(' / ') || '—')
const feedPrompt = computed(() => rec(rec(data.value?.feed_prompt).prompt))
const sectionErrors = computed(() => Object.entries(rec(data.value?.errors)).map(([key, value]) => `${key}：${text(value)}`))

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    data.value = await museExtensionsApi.ecosystemOverview(props.agentId)
  } catch (reason) {
    error.value = reason instanceof Error && reason.message ? reason.message : i18nText("agents.0723")
  } finally {
    loading.value = false
  }
}

watch(() => props.agentId, () => { void load() }, { immediate: true })
</script>

<template>
  <section data-testid="muse-ecosystem-panel" class="space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-1.5">
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0724') }}</h3>
        <span class="text-[11px] text-[#8A8A93]">{{ $t('agents.0725') }}</span>
      </div>
      <button type="button" class="inline-flex h-8 items-center gap-1 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] transition-colors hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="load">
        <RefreshCw :size="12" />{{ $t('agents.0162') }}</button>
    </div>

    <p v-if="loading" class="flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />{{ $t('agents.0726') }}</p>
    <p v-else-if="error" class="rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">{{ error }}</p>
    <p v-else-if="sectionErrors.length" class="rounded-lg bg-[#FFFBEB] px-3 py-2 text-[11px] text-[#92400E] dark:bg-[#2A2113] dark:text-[#FCD34D]">{{ sectionErrors.join('；') }}</p>

    <template v-if="data && !loading">
      <div data-testid="ecosystem-identity" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><CircleUserRound :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0727') }}</h4>
        <div class="mt-2 grid gap-1.5 sm:grid-cols-2">
          <p class="text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ text(identity.name) || $t('agents.0728') }} <span class="text-[11px] font-normal text-[#8A8A93]">{{ text(identity.creature) }}</span></p>
          <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ text(identity.tagline) || '—' }}</p>
          <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0729') }}{{ text(identity.vibe) || '—' }}</p>
          <p class="text-[11px] text-[#8A8A93]">{{ $t('agents.0730') }}{{ formatTime(identity.updated_ms) }}</p>
        </div>
        <p v-if="text(identity.description)" class="mt-2 line-clamp-3 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ text(identity.description) }}</p>
        <p class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('agents.0731') }}{{ rec(identity.avatar).image_exists === true ? $t('agents.0732') : $t('agents.0733') }} · {{ rec(identity.avatar).video_exists === true ? $t('agents.0734') : $t('agents.0735') }}</p>
      </div>

      <div data-testid="ecosystem-wallet" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><Wallet :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0736') }}</h4>
        <p v-if="paymentMethods.length" class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0737') }}{{ paymentMethods.map((item) => text(item.display_name) || text(item.payment_method)).join(' · ') }}</p>
        <p v-else class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('agents.0738') }}</p>
        <p class="mt-1 flex items-center gap-1 text-[11px] text-[#52525B] dark:text-[#A1A1AA]"><Megaphone :size="12" />{{ announcementText }}</p>
      </div>

      <div data-testid="ecosystem-onboarding" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><ListChecks :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0739') }}</h4>
        <p class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0740') }}{{ onboardingState.bootstrap_mode === true ? $t('agents.0741') : $t('agents.0742') }} · {{ onboardingQuestions.length }}{{ $t('agents.0743') }}{{ onboardingVariants.length }}{{ $t('agents.0744') }}</p>
        <ul v-if="onboardingTasks.length" class="mt-2 space-y-1.5">
          <li v-for="task in onboardingTasks.slice(0, 6)" :key="text(task.id)" class="rounded-lg border border-[#F1F1F3] px-3 py-1.5 dark:border-[#2A2A31]">
            <p class="text-[11px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ text(task.title) || text(task.id) }}</p>
            <p class="line-clamp-1 text-[10px] text-[#8A8A93]">{{ text(task.summary) || '—' }}</p>
          </li>
        </ul>
        <p v-else class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('agents.0745') }}</p>
        <p class="mt-2 text-[10px] text-[#8A8A93]">{{ $t('agents.0746') }}{{ assistantNames.join('、') || '—' }}{{ $t('agents.0747') }}{{ vibes }} · {{ text(onboardingIdentity.avatar_count) || '0' }}{{ $t('agents.0748') }}</p>
      </div>

      <div data-testid="ecosystem-feed" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><MessageSquareText :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0749') }}</h4>
        <p class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ feedPrompt.enabled === true ? $t('agents.0299') : $t('agents.0300') }}</p>
        <p class="mt-1 line-clamp-4 whitespace-pre-wrap rounded-lg bg-[#F7F7F8] px-3 py-2 text-[11px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A1A1AA]">{{ text(feedPrompt.free_text) || $t('agents.0750') }}</p>
      </div>
    </template>
  </section>
</template>
