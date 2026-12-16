<script setup lang="ts">import { t as i18nText } from '@/i18n'
import { computed, nextTick, ref, watch } from 'vue'
import { AlertTriangle, Check, Copy, Inbox, KeyRound, Loader2, Mail, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { fleetControlApi, type FleetEmailInbox, type FleetEmailMessage, type FleetEmailRow, type FleetThreadPreview } from '@/api/fleetControl'
import FleetMailboxStatePanel from '@/components/agents/FleetMailboxStatePanel.vue'
import EmailSettingsDrawer from '@/components/agents/EmailSettingsDrawer.vue'
import { useClientPager } from '@/composables/useClientPager'
const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()
const inbox = ref<FleetEmailInbox | null>(null)
const loading = ref(false)
const threadLoading = ref(false)
const threadError = ref('')
const inboxError = ref('')
const activeAgent = ref<number | null>(null)
const activeThread = ref<string | null>(null)
const messages = ref<FleetEmailMessage[]>([])
const copied = ref('')
const settingsOpen = ref(false)
const settingsMessage = ref<FleetEmailMessage | null>(null)
const mobileDetail = ref(false)
const listScrollEl = ref<HTMLElement | null>(null)
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!loading.value && !threadLoading.value) emit('close') } })
let listScrollTop = 0
let inboxSeq = 0
let threadSeq = 0
const activeRow = computed(() => inbox.value?.emails.find((row) => row.agent_id === activeAgent.value) ?? null)
const threads = computed(() => activeRow.value?.threads ?? [])
const activeMeta = computed(() => threads.value.find((thread) => thread.id === activeThread.value) ?? null)
const {
  page: threadPage,
  pages: threadPages,
  items: pagedThreads,
  next: nextThreadPage,
  prev: prevThreadPage,
  reset: resetThreadPage,
} = useClientPager(threads, 15)
const codes = computed(() => {
  const found = new Set<string>()
  for (const message of messages.value) {
    for (const match of (message.body || '').matchAll(/(?<!\d)\d{4,8}(?!\d)/g)) found.add(match[0])
  }
  return Array.from(found).slice(0, 8)
})
function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}
function errText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}
function stateDot(row: FleetEmailRow): string {
  if (row.error || row.mail_state === 'unknown') return 'bg-[#B42318]'
  if (row.mail_state === 'enabled') return 'bg-[#166534]'
  if (row.mail_state === 'creatable') return 'bg-[#B45309]'
  return 'bg-[#A1A1AA]'
}
function splitCodes(text: string): Array<{ text: string; code: boolean }> {
  const parts: Array<{ text: string; code: boolean }> = []
  let last = 0
  for (const match of text.matchAll(/(?<!\d)\d{4,8}(?!\d)/g)) {
    const index = match.index ?? 0
    if (index > last) parts.push({ text: text.slice(last, index), code: false })
    parts.push({ text: match[0], code: true })
    last = index + match[0].length
  }
  if (last < text.length) parts.push({ text: text.slice(last), code: false })
  return parts
}
async function copyCode(code: string) {
  try {
    await navigator.clipboard.writeText(code)
    copied.value = code
    toast(i18nText("agents.0490") + code, 'success')
    window.setTimeout(() => { if (copied.value === code) copied.value = '' }, 1500)
  } catch {
    toast(i18nText("agents.0491"), 'error')
  }
}
function resetThread(): void {
  threadSeq += 1
  threadLoading.value = false
  threadError.value = ''
  messages.value = []
}
async function loadThread() {
  if (!activeAgent.value || !activeThread.value) return
  const agentId = activeAgent.value
  const threadId = activeThread.value
  const seq = ++threadSeq
  threadLoading.value = true
  threadError.value = ''
  try {
    const rows = await fleetControlApi.thread(agentId, threadId)
    if (seq !== threadSeq || activeAgent.value !== agentId || activeThread.value !== threadId) return
    messages.value = rows
  } catch (err) {
    if (seq !== threadSeq || activeAgent.value !== agentId || activeThread.value !== threadId) return
    messages.value = []
    threadError.value = errText(err, i18nText("agents.0492"))
    toast(threadError.value, 'error')
  } finally {
    if (seq === threadSeq) threadLoading.value = false
  }
}

async function loadInbox() {
  const seq = ++inboxSeq
  loading.value = true
  inboxError.value = ''
  try {
    const data = await fleetControlApi.emails()
    if (seq !== inboxSeq) return
    inbox.value = data
    const current = data.emails.find((row) => row.agent_id === activeAgent.value) ?? null
    if (!current) {
      const first = data.emails.find((row) => row.address) ?? data.emails[0] ?? null
      activeAgent.value = first?.agent_id ?? null
      activeThread.value = first?.threads[0]?.id ?? null
      resetThreadPage()
      resetThread()
      if (activeThread.value) await loadThread()
      return
    }
    if (!current.threads.some((thread) => thread.id === activeThread.value)) {
      activeThread.value = current.threads[0]?.id ?? null
      resetThread()
      if (activeThread.value) await loadThread()
    }
  } catch (err) {
    if (seq !== inboxSeq) return
    inbox.value = null
    inboxError.value = errText(err, i18nText("agents.0493"))
    toast(inboxError.value, 'error')
  } finally {
    if (seq === inboxSeq) loading.value = false
  }
}

function selectMailbox(row: FleetEmailRow) {
  activeAgent.value = row.agent_id
  activeThread.value = row.threads[0]?.id ?? null
  resetThreadPage()
  resetThread()
  mobileDetail.value = true
  if (activeThread.value) void loadThread()
}

function selectThread(thread: FleetThreadPreview) {
  listScrollTop = listScrollEl.value?.scrollTop ?? listScrollTop
  activeThread.value = thread.id
  resetThread()
  mobileDetail.value = true
  void loadThread()
}

function backToList() {
  mobileDetail.value = false
  void nextTick(() => {
    if (listScrollEl.value) listScrollEl.value.scrollTop = listScrollTop
  })
}

function openSettings(message?: FleetEmailMessage) {
  if (!activeAgent.value) return
  settingsMessage.value = message ?? messages.value[0] ?? null
  settingsOpen.value = true
}

function onMessageDeleted(messageId: string) {
  messages.value = messages.value.filter((item) => item.id !== messageId)
  settingsOpen.value = false
  toast(i18nText("agents.0361"), 'success')
}

watch(() => props.open, (open) => {
  if (open) {
    mobileDetail.value = false
    listScrollTop = 0
    void loadInbox()
    return
  }
  inboxSeq += 1
  threadSeq += 1
  loading.value = false; threadLoading.value = false; settingsOpen.value = false; settingsMessage.value = null; activeThread.value = null; messages.value = []; mobileDetail.value = false; listScrollTop = 0
}, { immediate: true })
</script>

<template>
<div v-if="open" ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('common.0358')" class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-3 backdrop-blur-[2px] animate-fade" @click.self="!loading && !threadLoading && emit('close')">
<div class="flex h-[min(780px,92vh)] w-full max-w-[1020px] flex-col overflow-hidden rounded-2xl border border-[#EAEAEF] bg-white shadow-2xl dark:border-[#2A2A31] dark:bg-[#111113] animate-popover">
      <header class="flex shrink-0 items-center justify-between border-b border-[#EAEAEF] px-4 py-2.5 dark:border-[#2A2A31]">
        <div class="flex min-w-0 items-center gap-2">
          <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]"><Mail class="h-4 w-4" /></div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0494') }}</h2>
            <p class="truncate text-[11px] text-[#8A8A93]">{{ $t('agents.0495') }}</p>
          </div>
        </div>
        <div class="flex shrink-0 items-center gap-1.5">
          <button :disabled="!activeAgent" class="inline-flex min-h-[40px] items-center gap-1 whitespace-nowrap rounded-md border border-[#EAEAEF] px-2 text-[11px] text-[#52525B] hover:border-[#18181B] hover:text-[#18181B] disabled:opacity-40 dark:border-[#2A2A31] dark:text-[#A1A1AA]" @click="openSettings()">{{ $t('agents.0496') }}</button>
          <button :aria-label="$t('vm.0037')" class="inline-flex min-h-[40px] min-w-[40px] items-center justify-center rounded-md bg-[#F4F4F5] text-[#52525B] hover:bg-[#E4E4E7] dark:bg-[#2A2A31] dark:text-[#A1A1AA]" @click="emit('close')" :title="$t('vm.0037')"><X class="h-4 w-4" /></button>
        </div>
      </header>

      <div v-if="loading" class="flex flex-1 items-center justify-center gap-2 text-[12px] text-[#8A8A93]"><Loader2 class="h-5 w-5 animate-spin" />{{ $t('agents.0497') }}</div>
      <div v-else-if="inboxError" class="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center text-[12px] text-[#8A8A93]">
        <AlertTriangle class="h-5 w-5 text-[#B42318]" />
        <p class="max-w-[520px] break-words text-[#B42318]">{{ inboxError }}</p>
        <button class="min-h-[40px] rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] hover:bg-[#F7F7F8] dark:border-[#2A2A31] dark:text-[#A1A1AA]" @click="loadInbox">{{ $t('agents.0085') }}</button>
      </div>
      <div v-else class="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[300px_minmax(0,1fr)]">
        <aside class="min-h-0 min-w-0 flex-col border-b border-[#EAEAEF] md:border-b-0 md:border-r dark:border-[#2A2A31]" :class="mobileDetail ? 'hidden md:flex' : 'flex'">
          <div class="shrink-0 border-b border-[#EAEAEF] px-3 py-2 dark:border-[#2A2A31]">
            <p class="mb-1 flex items-center justify-between text-[11px] text-[#8A8A93]"><span>{{ $t('agents.0498') }}</span><span>{{ inbox?.ready ?? 0 }}/{{ inbox?.total ?? 0 }}{{ $t('agents.0499') }}</span></p>
            <div class="max-h-24 space-y-1 overflow-y-auto feishu-scroll">
              <button v-for="row in inbox?.emails ?? []" :key="row.agent_id" :title="row.mail_hint || row.address || ''" class="flex w-full items-center gap-1.5 rounded-md px-2 py-1 text-left text-[11px]" :class="row.agent_id === activeAgent ? 'bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]' : 'text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A1A1AA] dark:hover:bg-[#2A2A31]'" @click="selectMailbox(row)">
                <span class="h-1.5 w-1.5 shrink-0 rounded-full" :class="stateDot(row)" />
                <span class="min-w-0 flex-1 truncate">{{ row.address || row.handle }}</span>
                <span v-if="row.mail_state === 'creatable'" class="shrink-0 rounded bg-[#FFFBEB] px-1 text-[9px] text-[#B45309] dark:bg-[#78350F] dark:text-[#D97706]">{{ $t('agents.0500') }}</span>
                <span class="ml-auto shrink-0 text-[10px] opacity-70">{{ row.threads.length }}</span>
              </button>
              <p v-if="!inbox?.emails.length" class="px-2 py-3 text-[11px] text-[#8A8A93]">{{ $t('agents.0501') }}</p>
            </div>
            <p v-if="activeRow?.error" class="mt-1 truncate text-[10px] text-[#B42318]" :title="activeRow.error">{{ activeRow.error }}</p>
          </div>
          <div ref="listScrollEl" class="min-h-0 flex-1 overflow-y-auto px-2 py-2 feishu-scroll">
            <p class="mb-1 flex items-center gap-1 px-1 text-[11px] text-[#8A8A93]"><Inbox class="h-3 w-3" />{{ $t('agents.0502') }}</p>
            <button v-for="thread in pagedThreads" :key="thread.id" :title="thread.subject || $t('agents.0503')" class="mb-1 w-full rounded-lg border px-2.5 py-2 text-left" :class="thread.id === activeThread ? 'border-[#18181B] bg-[#F7F7F8] dark:border-[#18181B] dark:bg-[#2A2A31]' : 'border-transparent hover:bg-[#F7F7F8] dark:hover:bg-[#2A2A31]'" @click="selectThread(thread)">
              <div class="flex items-start justify-between gap-2">
                <span class="line-clamp-1 flex-1 text-[12px] font-medium text-[#111113] dark:text-[#E4E4E7]">{{ thread.subject || $t('agents.0503') }}</span>
                <span v-if="thread.unread" class="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#18181B]" />
              </div>
              <p class="mt-0.5 truncate text-[10px] text-[#8A8A93]">{{ thread.from }}</p>
              <p class="mt-0.5 line-clamp-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ thread.snippet }}</p>
            </button>
            <p v-if="!threads.length" class="py-8 text-center text-[11px] text-[#8A8A93]">{{ $t('agents.0504') }}</p>
            <div v-else-if="threadPages > 1" class="flex items-center justify-between px-1 py-1 text-[10px] text-[#8A8A93]">
              <button class="rounded px-1.5 py-0.5 hover:bg-[#F4F4F5] disabled:opacity-40 dark:hover:bg-[#2A2A31]" :disabled="threadPage <= 1" @click="prevThreadPage">{{ $t('agents.0505') }}</button>
              <span>{{ threadPage }} / {{ threadPages }}{{ $t('agents.0506') }} {{ threads.length }} {{ $t('agents.0507') }}</span>
              <button class="rounded px-1.5 py-0.5 hover:bg-[#F4F4F5] disabled:opacity-40 dark:hover:bg-[#2A2A31]" :disabled="threadPage >= threadPages" @click="nextThreadPage">{{ $t('agents.0508') }}</button>
            </div>
          </div>
        </aside>

        <section class="min-h-0 min-w-0 flex-col" :class="mobileDetail ? 'flex' : 'hidden md:flex'">
          <div class="flex shrink-0 items-center gap-2 border-b border-[#EAEAEF] px-3 py-1 md:hidden dark:border-[#2A2A31]">
            <button class="min-h-[40px] rounded-md px-2 text-[12px] text-[#18181B] dark:text-[#D4D4D8]" @click="backToList">{{ $t('agents.0389') }}</button>
            <span class="min-w-0 flex-1 truncate text-[11px] text-[#8A8A93]">{{ activeRow?.address || activeRow?.handle || '' }}</span>
          </div>
          <FleetMailboxStatePanel v-if="activeRow && activeRow.mail_state !== 'enabled'" :row="activeRow" @refresh="loadInbox" @toast="(payload) => toast(payload.text, payload.tone)" />
          <template v-else>
          <div v-if="activeMeta" class="shrink-0 border-b border-[#EAEAEF] px-4 py-2.5 dark:border-[#2A2A31]">
            <h3 class="truncate text-[13px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ activeMeta.subject || $t('agents.0503') }}</h3>
            <p class="mt-0.5 truncate text-[11px] text-[#8A8A93]">{{ activeMeta.from }} · {{ activeMeta.updated_at || '' }}</p>
            <div v-if="codes.length" class="mt-2 flex flex-wrap items-center gap-1.5">
              <span class="inline-flex items-center gap-1 text-[10px] text-[#8A8A93]"><KeyRound class="h-3 w-3" />{{ $t('agents.0509') }}</span>
              <button v-for="code in codes" :key="code" class="inline-flex items-center gap-1 rounded-md border border-[#18181B] bg-[#F4F4F6] px-2 py-0.5 font-mono text-[12px] font-semibold tracking-wider text-[#18181B] hover:bg-[#E4E4E8] dark:border-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]" @click="copyCode(code)">
                {{ code }}<Check v-if="copied === code" class="h-3 w-3" /><Copy v-else class="h-3 w-3 opacity-70" />
              </button>
            </div>
          </div>
          <div class="min-h-0 flex-1 overflow-y-auto px-4 py-3 feishu-scroll">
            <div v-if="threadLoading" class="flex h-full items-center justify-center gap-2 text-[12px] text-[#8A8A93]"><Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0510') }}</div>
            <div v-else-if="threadError" class="mb-2 flex items-center justify-between gap-2 rounded-lg border border-[#FEF2F2] bg-[#FEF2F2]/60 px-3 py-2 text-[11px] text-[#B42318] dark:border-[#7F1D1D] dark:bg-[#7F1D1D]/40">
              <span class="min-w-0 break-words">{{ threadError }}</span>
              <button class="min-h-[40px] shrink-0 rounded-md border border-[#EAEAEF] px-2 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A1A1AA]" @click="loadThread">{{ $t('agents.0163') }}</button>
            </div>
            <div v-else-if="!activeThread" class="flex h-full flex-col items-center justify-center gap-2 text-[12px] text-[#8A8A93]"><Mail class="h-8 w-8 opacity-40" />{{ $t('agents.0511') }}</div>
            <template v-else>
            <article v-for="message in messages" :key="message.id" class="mb-3 rounded-xl border border-[#EAEAEF] p-3 last:mb-0 dark:border-[#2A2A31]">
              <div class="mb-2 flex items-center justify-between gap-2 border-b border-[#F4F4F5] pb-1.5 text-[11px] dark:border-[#2A2A31]">
                <span class="min-w-0 flex-1 truncate text-[#52525B] dark:text-[#A1A1AA]">{{ message.from }}</span>
                <span class="shrink-0 text-[#8A8A93]">{{ message.created_at || '' }}</span>
              </div>
              <div class="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-[12px] leading-6 text-[#111113] dark:text-[#E4E4E7]">
                <template v-for="(part, index) in splitCodes(message.body || message.subject)" :key="index">
                  <button v-if="part.code" class="mx-0.5 rounded bg-[#FEF3C7] px-1 font-mono font-semibold text-[#92400E] hover:bg-[#FEF3C7] dark:bg-[#78350F] dark:text-[#FDE68A]" :title="$t('agents.0512') + part.text" @click="copyCode(part.text)">{{ part.text }}</button>
                  <span v-else>{{ part.text }}</span>
                </template>
              </div>
              <div class="mt-2 flex items-center justify-end border-t border-[#F4F4F5] pt-1.5 dark:border-[#2A2A31]">
                <button class="inline-flex items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-0.5 text-[11px] text-[#52525B] hover:border-[#18181B] hover:text-[#18181B] dark:border-[#2A2A31] dark:text-[#A1A1AA]" @click="openSettings(message)">{{ $t('agents.0513') }}</button>
              </div>
            </article>
            </template>
            <p v-if="activeThread && !threadLoading && !threadError && !messages.length" class="flex items-center justify-center gap-1 py-10 text-[12px] text-[#8A8A93]"><AlertTriangle class="h-4 w-4" />{{ $t('agents.0514') }}</p>
          </div>
          </template>
        </section>
      </div>
    </div>
    <EmailSettingsDrawer :open="settingsOpen" :agent-id="activeAgent" :message="settingsMessage" @close="settingsOpen = false" @deleted="onMessageDeleted" @toast="(payload) => toast(payload.text, payload.tone)" />
  </div>
</template>
