<!-- 挂载点：AgentDirectoryView / FleetControlDrawer 内「站内 Space」入口；props: { open: boolean; agent: AgentOut | null; slug?: string }；emits: (close), (toast: { text, tone }) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Box, Bug, ClipboardCopy, Loader2, MessageSquare, RefreshCw, Send, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { spacesIdeasApi, withSandboxCsp, type SpaceDebug } from '@/api/spacesIdeas'
import type { AgentOut } from '@/types/agents'
const props = defineProps<{ open: boolean; agent: AgentOut | null; slug?: string }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

type Tab = 'preview' | 'debug' | 'chat'

const slug = ref(props.slug || '')
const loadedSlug = ref('')
const noteSlug = ref('')
const tab = ref<Tab>('preview')
const html = ref('')
const loading = ref(false)
const previewError = ref('')
const noteError = ref('')
const debug = ref<SpaceDebug | null>(null)
const chatText = ref('')
const savingChat = ref(false)
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!savingChat.value) emit('close') } })
let loadSeq = 0
let saveToken = 0
let activeSlug = ''

const agentId = computed(() => props.agent?.id ?? 0)
const target = computed(() => slug.value.trim())
const canLoad = computed(() => Boolean(agentId.value && target.value))
const isLoaded = computed(() => Boolean(loadedSlug.value) && target.value === loadedSlug.value)
const noteReady = computed(() => Boolean(noteSlug.value) && noteSlug.value === target.value)
const canSaveNote = computed(() => isLoaded.value && noteReady.value && !savingChat.value && !loading.value)

function clearForTarget(next: string): void {
  loadSeq += 1
  saveToken += 1
  activeSlug = next
  loadedSlug.value = ''
  noteSlug.value = ''
  html.value = ''
  debug.value = null
  chatText.value = ''
  previewError.value = ''
  noteError.value = ''
  loading.value = false
  savingChat.value = false
}

async function loadPreview(seq: number, wanted: string): Promise<void> {
  try {
    const rendered = await spacesIdeasApi.fetchSpaceHtml(agentId.value, wanted)
    if (seq !== loadSeq) return
    html.value = withSandboxCsp(rendered)
    loadedSlug.value = wanted
  } catch (err) {
    if (seq === loadSeq) previewError.value = err instanceof ApiError ? err.message : i18nText("agents.0800")
  }
}

async function loadNote(seq: number, wanted: string): Promise<void> {
  try {
    const chat = await spacesIdeasApi.getSideChat(agentId.value, wanted)
    if (seq !== loadSeq) return
    const note = chat.side_chat?.note
    chatText.value = typeof note === 'string' ? note : ''
    noteSlug.value = wanted
  } catch (err) {
    if (seq !== loadSeq) return
    noteSlug.value = ''
    noteError.value = err instanceof ApiError ? err.message : i18nText("agents.0801")
  }
}

async function load(): Promise<void> {
  if (!canLoad.value) return
  const wanted = target.value
  if (wanted !== activeSlug) clearForTarget(wanted)
  const seq = ++loadSeq
  saveToken += 1
  savingChat.value = false
  loading.value = true
  previewError.value = ''
  noteError.value = ''
  loadedSlug.value = ''
  noteSlug.value = ''
  html.value = ''
  debug.value = null
  try {
    await Promise.all([loadPreview(seq, wanted), loadNote(seq, wanted)])
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function loadDebug(): Promise<void> {
  if (!isLoaded.value) return
  const seq = loadSeq
  const wanted = loadedSlug.value
  try {
    const result = await spacesIdeasApi.debug(agentId.value, wanted)
    if (seq !== loadSeq || loadedSlug.value !== wanted) return
    debug.value = result
  } catch (err) {
    if (seq !== loadSeq) return
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("agents.0802"), tone: 'error' })
  }
}

async function saveChat(): Promise<void> {
  if (!canSaveNote.value) return
  const targetSlug = loadedSlug.value
  const seq = loadSeq
  const token = ++saveToken
  savingChat.value = true
  noteError.value = ''
  try {
    await spacesIdeasApi.saveSideChat(agentId.value, targetSlug, { note: chatText.value })
    if (seq !== loadSeq || token !== saveToken) return
    emit('toast', { text: i18nText("agents.0803", { 0: targetSlug }), tone: 'success' })
  } catch (err) {
    if (seq === loadSeq && token === saveToken) {
      noteError.value = err instanceof ApiError ? err.message : i18nText("agents.0804")
    }
  } finally {
    if (token === saveToken) savingChat.value = false
  }
}
function switchTab(next: Tab): void {
  tab.value = next
  if (next === 'debug' && !debug.value) void loadDebug()
}
async function copyDebug(): Promise<void> {
  try {
    await navigator.clipboard.writeText(JSON.stringify(debug.value ?? {}, null, 2))
    emit('toast', { text: i18nText("agents.0805"), tone: 'success' })
  } catch {
    emit('toast', { text: i18nText("agents.0806"), tone: 'error' })
  }
}

watch(slug, (value) => {
  const next = value.trim()
  if (next === activeSlug) return
  clearForTarget(next)
})
watch(agentId, () => {
  if (!props.open) return
  clearForTarget('')
  if (canLoad.value) void load()
})
watch(
  () => props.open,
  (open) => {
    if (!open) {
      loadSeq += 1
      loading.value = false
      savingChat.value = false
      return
    }
    tab.value = 'preview'
    const next = (props.slug || slug.value || '').trim()
    if (next !== activeSlug) clearForTarget(next)
    slug.value = next
    if (canLoad.value) void load()
  },
  { immediate: true },
)
watch(
  () => props.slug,
  (next) => {
    if (!props.open || !next) return
    if (next === activeSlug) return
    slug.value = next
    void load()
  },
)
</script>

<template>
  <div
    v-if="open"
    ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('agents.0807')"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-0 backdrop-blur-[2px] animate-fade sm:p-4"
    @click.self="!savingChat && emit('close')"
  >
    <div
  class="flex h-[100dvh] w-full max-w-[1100px] flex-col overflow-hidden rounded-none border-0 bg-white shadow-2xl sm:h-[90vh] sm:rounded-2xl sm:border sm:border-[#EAEAEF] dark:bg-[#17171A] dark:sm:border-[#2A2A31] animate-popover"
    >
      <div class="flex shrink-0 items-center justify-between gap-3 border-b border-[#EAEAEF] px-4 py-3 dark:border-[#2A2A31]">
        <div class="flex min-w-0 items-center gap-2.5">
          <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]">
            <Box class="h-4 w-4" />
          </div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0807') }}</h2>
            <p class="truncate text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">
              {{ agent?.display_name || $t('agents.0808') }}{{ $t('agents.0809') }}</p>
          </div>
        </div>
        <button
          :title="$t('vm.0037')"
          class="pressable flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] hover:bg-[#E4E4E7] dark:bg-[#2A2A31] dark:text-[#D4D4D8] dark:hover:bg-[#2A2A31]"
          @click="emit('close')"
         :aria-label="$t('vm.0037')">
          <X class="h-4 w-4" />
        </button>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-2 border-b border-[#EAEAEF] bg-[#FAFAFB] px-4 py-2.5 dark:border-[#2A2A31] dark:bg-[#1F1F23]">
        <input
          v-model="slug"
          :placeholder="$t('agents.0888')"
          class="min-h-[40px] w-full min-w-0 flex-1 rounded-lg border border-[#EAEAEF] px-3 text-[16px] text-[#111113] outline-none focus:border-[#18181B] sm:w-auto sm:text-xs dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-[#E4E4E7]"
          @keyup.enter="load"
        />
        <button
          class="pressable flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#18181B] px-3 text-xs font-medium text-white hover:bg-[#2A2A2E] disabled:opacity-50"
          :disabled="!canLoad || loading"
          @click="load"
        >
          <Loader2 v-if="loading" class="h-3.5 w-3.5 animate-spin" />
          <RefreshCw v-else class="h-3.5 w-3.5" />{{ $t('agents.0810') }}</button>
        <div class="ml-auto flex items-center gap-1 text-xs">
          <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg px-2.5 font-medium" :class="tab === 'preview' ? 'bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]' : 'text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#8A8A93] dark:hover:bg-[#2A2A31]'" @click="switchTab('preview')"><Box class="h-3.5 w-3.5" />{{ $t('agents.0528') }}</button>
          <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg px-2.5 font-medium" :class="tab === 'debug' ? 'bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]' : 'text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#8A8A93] dark:hover:bg-[#2A2A31]'" @click="switchTab('debug')"><Bug class="h-3.5 w-3.5" />{{ $t('agents.0811') }}</button>
          <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg px-2.5 font-medium" :class="tab === 'chat' ? 'bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]' : 'text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#8A8A93] dark:hover:bg-[#2A2A31]'" @click="switchTab('chat')"><MessageSquare class="h-3.5 w-3.5" />{{ $t('agents.0812') }}</button>
        </div>
      </div>

      <div class="min-h-0 flex-1 overflow-hidden bg-[#F4F4F5] dark:bg-[#141416]">
        <div v-if="tab === 'preview'" class="flex h-full min-h-0 flex-col">
          <p v-if="previewError" class="shrink-0 px-4 py-2 text-xs text-[#B42318]">{{ previewError }}</p>
          <iframe
            v-if="html"
            :srcdoc="html"
            sandbox="allow-scripts allow-forms"
            referrerpolicy="no-referrer"
            :title="$t('agents.0889')"
            class="min-h-0 w-full flex-1 border-0 bg-white dark:bg-[#17171A]"
          />
          <div v-else class="flex flex-1 items-center justify-center px-4 text-center text-xs text-[#8A8A93] dark:text-[#8A8A93]">
            {{ loading ? $t('agents.0813') : $t('agents.0814') }}
          </div>
        </div>
        <div v-else-if="tab === 'debug'" class="h-full space-y-3 overflow-y-auto p-3 text-[11px]">
          <div class="flex justify-end"><button type="button" class="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-[#EAEAEF] bg-white px-2.5 text-[11px] text-[#52525B] hover:bg-[#F4F4F6] dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-[#D4D4D8]" @click="copyDebug"><ClipboardCopy class="h-3 w-3" />{{ $t('agents.0815') }}</button></div>
          <section>
            <h3 class="mb-1 font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0816') }}</h3>
            <pre class="max-h-40 overflow-auto rounded-lg bg-white p-2 text-[#52525B] dark:bg-[#17171A] dark:text-[#D4D4D8]">{{ JSON.stringify(debug?.summary ?? {}, null, 2) }}</pre>
          </section>
          <section>
            <h3 class="mb-1 font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0817') }}</h3>
            <pre class="max-h-40 overflow-auto rounded-lg bg-white p-2 text-[#52525B] dark:bg-[#17171A] dark:text-[#D4D4D8]">{{ JSON.stringify(debug?.log ?? {}, null, 2) }}</pre>
          </section>
          <section>
            <h3 class="mb-1 font-semibold text-[#111113] dark:text-[#E4E4E7]">{{ $t('agents.0818') }}</h3>
            <p v-if="!debug?.invocations?.length" class="text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0819') }}</p>
            <pre v-else class="max-h-60 overflow-auto rounded-lg bg-white p-2 text-[#52525B] dark:bg-[#17171A] dark:text-[#D4D4D8]">{{ JSON.stringify(debug.invocations, null, 2) }}</pre>
          </section>
        </div>
        <div v-else class="flex h-full flex-col gap-2 p-3">
          <p v-if="isLoaded" class="truncate text-[11px] text-[#18181B] dark:text-[#D4D4D8]">{{ $t('agents.0820') }}{{ loadedSlug }}</p>
          <p v-else class="text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0821') }}</p>
          <p v-if="isLoaded && !noteReady && !noteError" class="text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0822') }}</p>
          <p v-if="noteError" class="text-[11px] text-[#B42318]">{{ noteError }}</p>
          <textarea
            v-model="chatText"
            rows="8"
            :disabled="!isLoaded || !noteReady"
            :placeholder="$t('agents.0890')"
            class="min-h-[160px] w-full flex-1 resize-none rounded-lg border border-[#EAEAEF] p-3 text-[16px] text-[#111113] outline-none focus:border-[#18181B] disabled:bg-[#F4F4F5] sm:text-xs dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-[#E4E4E7] dark:disabled:bg-[#1F1F23]"
          />
          <button
            class="pressable ml-auto flex min-h-[40px] items-center gap-1.5 rounded-lg bg-[#18181B] px-4 text-xs font-medium text-white hover:bg-[#2A2A2E] disabled:opacity-50"
            :disabled="!canSaveNote"
            @click="saveChat"
          >
            <Loader2 v-if="savingChat" class="h-3.5 w-3.5 animate-spin" />
            <Send v-else class="h-3.5 w-3.5" />{{ $t('agents.0823') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>
