<script setup lang="ts">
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
  if (value === null || value === undefined) return '暂无公告'
  if (Array.isArray(value)) return `${value.length} 条公告`
  const item = rec(value)
  return text(item.title) || text(item.message) || '有未读公告'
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
    error.value = reason instanceof Error && reason.message ? reason.message : 'Muse 账号生态加载失败'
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
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">Muse 账号生态</h3>
        <span class="text-[11px] text-[#8A8A93]">身份 · 钱包 · 公告 · 引导 · 信息流提示词</span>
      </div>
      <button type="button" class="inline-flex h-8 items-center gap-1 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] transition-colors hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="load">
        <RefreshCw :size="12" />刷新
      </button>
    </div>

    <p v-if="loading" class="flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />正在读取 Muse 账号生态…</p>
    <p v-else-if="error" class="rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">{{ error }}</p>
    <p v-else-if="sectionErrors.length" class="rounded-lg bg-[#FFFBEB] px-3 py-2 text-[11px] text-[#92400E] dark:bg-[#2A2113] dark:text-[#FCD34D]">{{ sectionErrors.join('；') }}</p>

    <template v-if="data && !loading">
      <div data-testid="ecosystem-identity" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><CircleUserRound :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />账号身份</h4>
        <div class="mt-2 grid gap-1.5 sm:grid-cols-2">
          <p class="text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ text(identity.name) || '未设置账号名' }} <span class="text-[11px] font-normal text-[#8A8A93]">{{ text(identity.creature) }}</span></p>
          <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ text(identity.tagline) || '—' }}</p>
          <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">气质：{{ text(identity.vibe) || '—' }}</p>
          <p class="text-[11px] text-[#8A8A93]">更新：{{ formatTime(identity.updated_ms) }}</p>
        </div>
        <p v-if="text(identity.description)" class="mt-2 line-clamp-3 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ text(identity.description) }}</p>
        <p class="mt-2 text-[11px] text-[#8A8A93]">头像：{{ rec(identity.avatar).image_exists === true ? '有图' : '无图' }} · {{ rec(identity.avatar).video_exists === true ? '有动态' : '无动态' }}</p>
      </div>

      <div data-testid="ecosystem-wallet" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><Wallet :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />钱包与公告</h4>
        <p v-if="paymentMethods.length" class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">支付方式：{{ paymentMethods.map((item) => text(item.display_name) || text(item.payment_method)).join(' · ') }}</p>
        <p v-else class="mt-2 text-[11px] text-[#8A8A93]">暂无支付方式</p>
        <p class="mt-1 flex items-center gap-1 text-[11px] text-[#52525B] dark:text-[#A1A1AA]"><Megaphone :size="12" />{{ announcementText }}</p>
      </div>

      <div data-testid="ecosystem-onboarding" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><ListChecks :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />新手引导</h4>
        <p class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">状态：{{ onboardingState.bootstrap_mode === true ? '引导模式' : '已完成引导' }} · {{ onboardingQuestions.length }} 个问题 · {{ onboardingVariants.length }} 个变体</p>
        <ul v-if="onboardingTasks.length" class="mt-2 space-y-1.5">
          <li v-for="task in onboardingTasks.slice(0, 6)" :key="text(task.id)" class="rounded-lg border border-[#F1F1F3] px-3 py-1.5 dark:border-[#2A2A31]">
            <p class="text-[11px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ text(task.title) || text(task.id) }}</p>
            <p class="line-clamp-1 text-[10px] text-[#8A8A93]">{{ text(task.summary) || '—' }}</p>
          </li>
        </ul>
        <p v-else class="mt-2 text-[11px] text-[#8A8A93]">暂无引导任务</p>
        <p class="mt-2 text-[10px] text-[#8A8A93]">可选名字：{{ assistantNames.join('、') || '—' }} · 气质：{{ vibes }} · {{ text(onboardingIdentity.avatar_count) || '0' }} 个头像</p>
      </div>

      <div data-testid="ecosystem-feed" class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><MessageSquareText :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />信息流提示词</h4>
        <p class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ feedPrompt.enabled === true ? '已启用' : '未启用' }}</p>
        <p class="mt-1 line-clamp-4 whitespace-pre-wrap rounded-lg bg-[#F7F7F8] px-3 py-2 text-[11px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A1A1AA]">{{ text(feedPrompt.free_text) || '暂无提示词' }}</p>
      </div>
    </template>
  </section>
</template>
