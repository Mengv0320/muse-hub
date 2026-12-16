<!-- 挂载点：主 Agent 在智能体详情/舰队抽屉挂载 <CloudSessionsModal :open :agent @close @toast />｜props: open/agent；emits: close/toast -->
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Archive, Check, History, Loader2, Pin, RefreshCw, X, Zap } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import {
  fetchCloudSessions,
  pokeCloudSession,
  runCloudSessionAction,
  wakeAgentVm,
  type CloudSession,
  type SessionAction,
} from '@/api/realtimeSessions'
import type { AgentOut } from '@/types/agents'
import CloudSessionsList from './CloudSessionsList.vue'
import RealtimeStreamIndicator from './RealtimeStreamIndicator.vue'
const props = defineProps<{ open: boolean; agent: AgentOut | null }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open && Boolean(props.agent), root: () => dialogRoot.value, dismiss: () => { if (!busyId.value && !waking.value) emit('close') } })

type FilterKey = 'all' | 'pinned' | 'archived'
const filters: Array<{ key: FilterKey; label: string; icon: typeof Archive }> = [
  { key: 'all', label: '全部', icon: History },
  { key: 'pinned', label: '置顶', icon: Pin },
  { key: 'archived', label: '已归档', icon: Archive },
]

const loading = ref(false)
const sessions = ref<CloudSession[]>([])
const filter = ref<FilterKey>('all')
const query = ref('')
const busyId = ref('')
const waking = ref(false)
const wakeText = ref('')
const renaming = ref('')
const renameText = ref('')
const agentId = computed(() => props.agent?.id ?? 0)
const ready = computed(() => props.agent?.transport === 'muse_direct' && props.agent?.has_muse_cookie)

const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  const list = filter.value === 'pinned' ? sessions.value.filter((item) => item.pinned) : filter.value === 'archived' ? sessions.value.filter((item) => item.archived) : sessions.value
  return keyword ? list.filter((item) => item.title.toLowerCase().includes(keyword)) : list
})
const countOf = (key: FilterKey) =>
  key === 'pinned'
    ? sessions.value.filter((item) => item.pinned).length
    : key === 'archived'
      ? sessions.value.filter((item) => item.archived).length
      : sessions.value.length

function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}

let refreshTimer: number | undefined
let loadSeq = 0

function refreshSoon() {
  if (refreshTimer) return
  refreshTimer = window.setTimeout(() => {
    refreshTimer = undefined
    void load()
  }, 2000)
}

function fail(error: unknown, fallback: string) {
  toast(error instanceof ApiError ? error.message : fallback, 'error')
}

async function load() {
  if (!props.open || !agentId.value || !ready.value) return
  const seq = ++loadSeq
  loading.value = true
  try {
    const data = await fetchCloudSessions(agentId.value)
    if (seq !== loadSeq) return
    sessions.value = data.sessions
  } catch (error) {
    if (seq !== loadSeq) return
    fail(error, '云端会话加载失败')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function applyAction(session: CloudSession, action: SessionAction) {
  if (busyId.value) return
  busyId.value = session.id
  try {
    await runCloudSessionAction(agentId.value, session.id, action)
    toast(action === 'delete' ? '会话已删除' : '会话状态已更新', 'success')
    await load()
  } catch (error) {
    fail(error, '会话操作失败')
  } finally {
    busyId.value = ''
  }
}

async function poke(session: CloudSession) {
  if (busyId.value) return
  busyId.value = session.id
  try {
    await pokeCloudSession(agentId.value, session.id)
    toast('已轻戳，云端会话将被再次唤醒', 'success')
  } catch (error) {
    fail(error, '轻戳失败')
  } finally {
    busyId.value = ''
  }
}

function startRename(session: CloudSession) {
  renaming.value = session.id
  renameText.value = session.title
}

async function submitRename() {
  const session = sessions.value.find((item) => item.id === renaming.value)
  const title = renameText.value.trim()
  if (!session) return
  if (!title) {
    toast('会话标题不能为空', 'error')
    return
  }
  busyId.value = session.id
  try {
    await runCloudSessionAction(agentId.value, session.id, 'rename', title.slice(0, 120))
    renaming.value = ''
    toast('会话已重命名', 'success')
    await load()
  } catch (error) {
    fail(error, '重命名失败')
  } finally {
    busyId.value = ''
  }
}

async function wake() {
  if (waking.value || !agentId.value) return
  waking.value = true
  const startedAt = performance.now()
  wakeText.value = '正在唤醒休眠虚拟机'
  try {
    for (let attempt = 0; attempt <= 3; attempt += 1) {
      const result = await wakeAgentVm(agentId.value, attempt)
      const seconds = ((performance.now() - startedAt) / 1000).toFixed(1)
      if (result.awake) {
        wakeText.value = `已唤醒（${seconds} 秒）`
        toast(`虚拟机已唤醒，耗时 ${seconds} 秒`, 'success')
        break
      }
      if (!result.retryable || attempt === 3) {
        wakeText.value = result.detail || '唤醒仍在进行，请稍后重试'
        toast(wakeText.value, result.retryable ? 'info' : 'error')
        break
      }
      await new Promise((resolve) => window.setTimeout(resolve, 1200 * (attempt + 1)))
    }
  } catch (error) {
    wakeText.value = ''
    fail(error, '虚拟机唤醒失败')
  } finally {
    waking.value = false
  }
}

watch(
  () => [props.open, agentId.value] as const,
  ([isOpen]) => {
    if (!isOpen) {
      loadSeq += 1
      renaming.value = ''
      return
    }
    sessions.value = []
    query.value = ''
    wakeText.value = ''
    filter.value = 'all'
    void load()
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  if (refreshTimer) window.clearTimeout(refreshTimer)
})
</script>

<template>
<div v-if="open && agent" ref="dialogRoot" role="dialog" aria-modal="true" aria-label="云端会话" class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-0 backdrop-blur-[2px] animate-fade sm:p-4" @click.self="!busyId && !waking && emit('close')">
<div class="flex h-[100dvh] w-full max-w-[860px] flex-col overflow-hidden rounded-none border-0 bg-white shadow-2xl dark:bg-[#111113] sm:h-[82vh] sm:rounded-2xl sm:border sm:border-[#EAEAEF] sm:dark:border-[#2A2A31] animate-popover">
      <header class="flex shrink-0 items-center justify-between gap-3 border-b border-[#F1F1F3] px-4 py-3 dark:border-[#2A2A31]">
        <div class="flex min-w-0 items-center gap-2.5">
          <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]">
            <History class="h-4 w-4" />
          </div>
          <div class="min-w-0">
            <h2 class="truncate text-[14px] font-semibold text-[#111113] dark:text-[#E5E6EB]">云端会话管理</h2>
            <p class="truncate text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">@{{ agent.handle }} · 原生会话置顶/归档/重命名与休眠唤醒</p>
          </div>
        </div>
        <button title="关闭" class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] hover:bg-[#E5E6EB] dark:bg-[#1E1F24] dark:text-[#C9CDD4] pressable" @click="emit('close')" aria-label="关闭">
          <X class="h-4 w-4" />
        </button>
      </header>

      <div class="flex shrink-0 flex-wrap items-center gap-2 border-b border-[#F1F1F3] bg-[#F7F7F8] px-3 py-2.5 dark:border-[#2A2A31] dark:bg-[#17181C]">
        <button
          type="button"
          :disabled="waking || !ready"
          class="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[#18181B] px-3 text-[12px] font-medium text-white shadow-sm hover:bg-[#27272A] disabled:opacity-50 pressable"
          @click="wake"
        >
          <Loader2 v-if="waking" class="h-3.5 w-3.5 animate-spin" />
          <Zap v-else class="h-3.5 w-3.5" />
          {{ waking ? '唤醒中' : '唤醒休眠 VM' }}
        </button>
        <span v-if="wakeText" class="truncate text-[11px] text-[#52525B] dark:text-[#C9CDD4]">{{ wakeText }}</span>
        <RealtimeStreamIndicator
          :agent-id="agentId"
          :active="open && ready"
          class="ml-auto"
          @event="refreshSoon"
        />
      </div>

      <div class="flex shrink-0 items-center gap-1 border-b border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
        <button
          v-for="item in filters"
          :key="item.key"
          type="button"
          class="inline-flex min-h-9 items-center gap-1.5 rounded-lg px-2.5 text-[12px] pressable"
          :class="filter === item.key ? 'bg-[#F4F4F5] font-medium text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]' : 'text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24]'"
          @click="filter = item.key"
        >
          <component :is="item.icon" class="h-3.5 w-3.5" />{{ item.label }} {{ countOf(item.key) }}
        </button>
        <input v-model="query" type="search" placeholder="搜索会话标题" aria-label="搜索会话标题" class="ml-auto min-h-10 w-32 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-white px-2.5 text-[12px] text-[#111113] outline-none focus:border-[#2563EB] sm:w-44 sm:flex-none dark:border-[#34343C] dark:bg-[#17181C] dark:text-[#E5E6EB]" />
        <button
          type="button"
          title="刷新会话"
          :disabled="loading"
          class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-40 dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24] pressable"
          @click="load"
         aria-label="刷新会话">
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" />
        </button>
      </div>

      <form
        v-if="renaming"
        class="flex shrink-0 items-center gap-2 border-b border-[#F1F1F3] bg-white px-3 py-2 dark:border-[#2A2A31] dark:bg-[#111113]"
        @submit.prevent="submitRename"
      >
        <input
          v-model="renameText"
          maxlength="120"
          class="min-w-0 flex-1 rounded-md border border-[#EAEAEF] px-3 py-2 text-[13px] text-[#111113] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#222229] dark:text-[#E5E6EB]"
          placeholder="输入新的会话标题"
        />
        <button type="submit" class="inline-flex min-h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[12px] text-white hover:bg-[#27272A] pressable">
          <Check class="h-3.5 w-3.5" />保存
        </button>
        <button type="button" class="inline-flex min-h-10 items-center gap-1 rounded-lg bg-[#F4F4F5] px-3 text-[12px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4] pressable" @click="renaming = ''">
          <X class="h-3.5 w-3.5" />取消
        </button>
      </form>

      <div class="min-h-0 flex-1 overflow-y-auto feishu-scroll">
        <div v-if="!ready" class="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
          <Archive class="h-7 w-7 text-[#C9CDD4] dark:text-[#787882]" />
          <p class="text-[13px] text-[#8A8A93] dark:text-[#A9AEB8]">该智能体未接入 Muse 直连或缺少登录 Cookie</p>
        </div>
        <div v-else-if="loading && !sessions.length" class="flex h-full items-center justify-center gap-2 text-[13px] text-[#8A8A93] dark:text-[#A9AEB8]">
          <Loader2 class="h-4 w-4 animate-spin" />正在拉取云端会话
        </div>
        <CloudSessionsList
          v-else
          :sessions="filtered"
          :busy-id="busyId"
          @action="applyAction($event.session, $event.action)"
          @poke="poke"
          @rename="startRename"
          @remove="applyAction($event, 'delete')"
        />
      </div>

      <footer class="flex shrink-0 items-center justify-between gap-2 border-t border-[#F1F1F3] px-4 py-2 text-[11px] text-[#8A8A93] dark:border-[#2A2A31] dark:text-[#A9AEB8]">
        <span>共 {{ sessions.length }} 个原生会话 · 实时流断线自动重连</span>
        <span class="safe-bottom">会话操作全部写入审计日志</span>
      </footer>
    </div>
  </div>
</template>
