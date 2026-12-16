<!-- 挂载点：FleetControlDrawer「原生档案与诊断」区域（主 Agent 集成时挂载）；props: agentId；无 emits -->
<template>
  <section class="w-full space-y-3">
    <header class="flex items-center justify-between gap-3">
      <div>
        <h2 class="text-[14px] font-semibold text-[#111113] dark:text-[#E5E6EB]">原生档案与诊断</h2>
        <p class="text-[12px] text-[#52525B] dark:text-[#A1A1AA]">Agent #{{ agentId }}</p>
      </div>
      <button
        type="button"
        class="flex h-10 min-h-10 min-w-10 items-center justify-center rounded-lg border border-[#EAEAEF] text-[#111113] transition hover:border-[#2563EB] hover:text-[#2563EB] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA] dark:hover:text-[#60A5FA]"
        :disabled="loading"
        aria-label="刷新原生档案"
        @click="load"
       title="刷新原生档案">
        <Loader2 v-if="loading" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <RefreshCw v-else class="h-4 w-4" aria-hidden="true" />
      </button>
    </header>

    <p
      v-if="error"
      class="rounded-lg bg-[#EF4444]/10 px-3 py-2 text-[12px] text-[#DC2626] dark:bg-[#EF4444]/15 dark:text-[#F87171]"
    >
      {{ error }}
    </p>
    <p
      v-if="partialError"
      class="rounded-lg bg-[#D97706]/10 px-3 py-2 text-[12px] text-[#B45309] dark:bg-[#D97706]/15 dark:text-[#FBBF24]"
    >
      {{ partialError }}
    </p>

    <div v-if="loading && !bundle" class="space-y-2" aria-hidden="true">
      <div class="h-28 animate-pulse rounded-xl bg-[#F4F4F5] dark:bg-[#111113]" />
      <div class="h-24 animate-pulse rounded-xl bg-[#F4F4F5] dark:bg-[#111113]" />
    </div>

    <template v-else-if="bundle">
      <AvatarIdentityCard
        :agent-id="agentId"
        :identity="bundle.identity"
        :avatar="bundle.avatar"
        :busy="loading"
        :agent-status="agentStatus"
        :agent-step="agentStep"
        :agent-progress="agentProgress"
        @toast="showToast"
      />

      <ChannelsStatusMatrix
        :channels="bundle.channels.channels"
        :updated-ms="bundle.channels.updated_ms"
        :error="bundle.errors.channels"
        @refresh="load"
      />

      <section
        class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">官方主题色卡</h3>
          <span class="text-[11px] text-[#8A8A93]">当前生效：{{ selectedThemeName || '未设置' }}</span>
        </div>
        <p class="mt-1 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">
          {{ themeOptions.length }} 套可选；选择后需保存才会同步到原生端。
        </p>
        <div v-if="themeOptions.length" class="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
          <button
            v-for="theme in themeOptions"
            :key="theme.id"
            type="button"
            class="flex min-h-10 items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-[12px] transition disabled:cursor-not-allowed disabled:opacity-60"
            :class="
              theme.id === (draftThemeId || selectedTheme)
                ? 'border-[#2563EB] bg-[#18181B]/5 text-[#111113] dark:border-[#60A5FA] dark:bg-[#60A5FA]/10 dark:text-[#E5E6EB]'
                : 'border-[#EAEAEF] text-[#111113] hover:border-[#2563EB] dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA]'
            "
            :disabled="savingTheme !== ''"
            @click="draftThemeId = theme.id"
          >
            <span
              class="h-5 w-5 shrink-0 rounded-full border border-black/10 dark:border-white/20"
              :style="{ backgroundColor: theme.accent || '#2563EB' }"
              aria-hidden="true"
            />
            <span class="truncate">{{ theme.name || theme.id }}</span>
            <Loader2
              v-if="savingTheme === theme.id"
              class="ml-auto h-3.5 w-3.5 animate-spin"
              aria-hidden="true"
            />
            <Check
              v-else-if="theme.id === selectedTheme"
              class="ml-auto h-3.5 w-3.5 text-[#2563EB] dark:text-[#60A5FA]"
              aria-hidden="true"
            />
          </button>
        </div>
        <div
          v-if="dirtyTheme"
          class="mt-2 flex flex-wrap items-center gap-2 rounded-lg bg-[#F4F4F5] px-2.5 py-2 text-[12px] dark:bg-[#1E1F24]"
        >
          <span class="min-w-0 flex-1 truncate text-[#B45309]">未保存：{{ draftTheme?.name || draftThemeId }}（尚未生效）</span>
          <button
            type="button"
            class="min-h-10 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] disabled:opacity-50 dark:border-[#34343C] dark:text-[#D4D4D8]"
            :disabled="savingTheme !== ''"
            @click="draftThemeId = ''"
          >
            还原
          </button>
          <button
            type="button"
            class="min-h-10 rounded-lg bg-[#18181B] px-2.5 text-[11px] font-medium text-white disabled:opacity-50"
            :disabled="savingTheme !== ''"
            @click="applyTheme"
          >
            {{ savingTheme ? '保存中…' : '保存' }}
          </button>
        </div>
        <p v-if="!themeOptions.length" class="mt-3 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">原生端暂未返回主题。</p>
      </section>

      <DiagnosticsBundleButtons :agent-id="agentId" :disabled="loading" @toast="showToast" />
    </template>

    <p
      v-if="toast"
      role="status"
      class="rounded-lg bg-[#111113] px-3 py-2 text-[12px] text-white dark:bg-[#E5E6EB] dark:text-[#111113]"
    >
      {{ toast }}
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Check, Loader2, RefreshCw } from 'lucide-vue-next'
import {
  nativeProfile,
  saveChatTheme,
  type NativeProfileBundle,
  type ThemeOption,
} from '@/api/voiceAvatarDiag'
import type { AgentStatus } from '@/types/agents'
import AvatarIdentityCard from '@/components/agents/AvatarIdentityCard.vue'
import ChannelsStatusMatrix from '@/components/agents/ChannelsStatusMatrix.vue'
import DiagnosticsBundleButtons from '@/components/agents/DiagnosticsBundleButtons.vue'

const props = defineProps<{ agentId: number; agentStatus?: AgentStatus | null; agentStep?: string | null; agentProgress?: number | null }>()

const bundle = ref<NativeProfileBundle | null>(null)
const loading = ref(false)
const error = ref('')
const toast = ref('')
const savingTheme = ref('')
const draftThemeId = ref('')
let toastTimer: number | null = null
let loadSeq = 0
let actionSeq = 0

const selectedTheme = computed(() => bundle.value?.themes.selected_theme_id ?? '')

const themeOptions = computed<ThemeOption[]>(() => {
  const themes = bundle.value?.themes
  if (!themes) return []
  if (themes.options.length) return themes.options.slice(0, 8)
  return themes.order.slice(0, 8).map((id) => ({ id, name: id, accent: '#2563EB', mode: 'auto' }))
})
const selectedThemeName = computed(
  () => themeOptions.value.find((theme) => theme.id === selectedTheme.value)?.name ?? selectedTheme.value,
)
const draftTheme = computed(() => themeOptions.value.find((theme) => theme.id === draftThemeId.value) ?? null)
const dirtyTheme = computed(() => draftThemeId.value !== '' && draftThemeId.value !== selectedTheme.value)

const partialError = computed(() => {
  const errors = bundle.value?.errors ?? {}
  const labels = Object.keys(errors)
  if (!labels.length) return ''
  return `以下分区读取失败：${labels.join('、')}（可点击刷新重试）`
})

function showToast(message: string): void {
  toast.value = message
  if (toastTimer !== null) window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => {
    toast.value = ''
    toastTimer = null
  }, 4000)
}

async function load(): Promise<void> {
  const agentId = props.agentId
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const next = await nativeProfile(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    bundle.value = next
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    error.value = err instanceof Error ? err.message : '原生档案加载失败'
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function applyTheme(): Promise<void> {
  const current = bundle.value
  const theme = draftTheme.value
  if (!current || !theme || savingTheme.value || !dirtyTheme.value) return
  const agentId = props.agentId
  const seq = ++actionSeq
  savingTheme.value = theme.id
  try {
    const result = await saveChatTheme(agentId, theme.id)
    if (seq !== actionSeq || props.agentId !== agentId) return
    current.themes.selected_theme_id = result.selected_theme_id
    draftThemeId.value = ''
    showToast(`已切换主题：${theme.name || theme.id}`)
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    showToast(err instanceof Error ? err.message : '主题切换失败')
  } finally {
    if (seq === actionSeq) savingTheme.value = ''
  }
}

watch(
  () => props.agentId,
  () => {
    loadSeq += 1
    actionSeq += 1
    bundle.value = null
    error.value = ''
    toast.value = ''
    savingTheme.value = ''
    draftThemeId.value = ''
    loading.value = false
    void load()
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  if (toastTimer !== null) window.clearTimeout(toastTimer)
})
</script>
