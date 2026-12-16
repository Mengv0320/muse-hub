<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ChevronLeft, ChevronRight, Download, FileText, Film, Image as ImageIcon,
  Loader2, Send, Trash2, X, ZoomIn, ZoomOut,
} from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { appendDownloadFlag, artifactsSpacesApi } from '@/api/artifactsSpaces'
import { channelApi } from '@/api/channels'
import { workspaceApi } from '@/api/workspace'

interface PreviewItem {
  key?: string
  title: string
  kind: string
  preview_url?: string
  thumbnail_url?: string
  download_url: string
  agent_id?: number
  path?: string
  handle?: string
}

const props = withDefaults(
  defineProps<{ open: boolean; items: PreviewItem[]; startIndex?: number }>(),
  { startIndex: 0 },
)
const emit = defineEmits<{ close: []; removed: [item: PreviewItem]; toast: [message: string] }>()

const index = ref(0)
const zoom = ref(1)
const caption = ref('')
const channelId = ref<number | null>(null)
const channels = ref<{ id: number; name: string }[]>([])
const channelsLoaded = ref(false)
const forwarding = ref(false)
const deleting = ref(false)
const confirmDelete = ref(false)
const imageFailed = ref(false)
let opSeq = 0

const current = computed<PreviewItem | null>(() => props.items[index.value] ?? null)
const previewUrl = computed(() => current.value?.preview_url || current.value?.thumbnail_url || current.value?.download_url || '')
const canForward = computed(() => Boolean(current.value?.path && current.value?.agent_id))

const kind = computed<'image' | 'video' | 'pdf' | 'other'>(() => {
  const raw = (current.value?.kind || '').toLowerCase()
  const title = (current.value?.title || '').toLowerCase()
  if (/\b(image|img|picture|photo)\b/.test(raw) || /\.(png|jpe?g|webp|gif|bmp)$/.test(title)) return 'image'
  if (/\b(video|movie|mp4)\b/.test(raw) || /\.(mp4|webm|mov)$/.test(title)) return 'video'
  if (raw === 'pdf' || title.endsWith('.pdf')) return 'pdf'
  return 'other'
})

function clamp(value: number): number {
  return Math.min(Math.max(0, value), Math.max(0, props.items.length - 1))
}

function step(delta: number): void {
  index.value = clamp(index.value + delta)
  zoom.value = 1
  imageFailed.value = false
}

function zoomBy(delta: number): void {
  zoom.value = Math.min(3, Math.max(0.5, Number((zoom.value + delta).toFixed(2))))
}

function download(): void {
  if (!current.value) return
  if (!current.value.download_url) return emit('toast', i18nText("agents.0678"))
  const link = document.createElement('a')
  link.href = appendDownloadFlag(current.value.download_url)
  link.download = current.value.title
  document.body.appendChild(link)
  link.click()
  link.remove()
  emit('toast', i18nText("agents.0679"))
}

async function loadChannels(): Promise<void> {
  if (channelsLoaded.value) return
  try {
    const page = await channelApi.list(1, 100)
    channels.value = page.items.map((channel) => ({ id: channel.id, name: channel.name }))
    channelsLoaded.value = true
  } catch {
    channels.value = []
  }
}

async function forward(): Promise<void> {
  const item = current.value
  if (!item?.path || !item.agent_id) return emit('toast', i18nText("agents.0680"))
  if (!channelId.value) return emit('toast', i18nText("agents.0681"))
  const seq = ++opSeq
  forwarding.value = true
  try {
    await artifactsSpacesApi.forwardToChannel({
      agent_id: item.agent_id, channel_id: channelId.value, path: item.path, caption: caption.value,
    })
    if (seq !== opSeq || current.value !== item) return
    caption.value = ''
    emit('toast', i18nText("agents.0682"))
  } catch (error) {
    if (seq !== opSeq || current.value !== item) return
    emit('toast', error instanceof ApiError ? error.message : i18nText("agents.0683"))
  } finally {
    if (seq === opSeq) forwarding.value = false
  }
}

async function removeFromVm(): Promise<void> {
  const item = current.value
  if (!item?.path || !item.agent_id) return emit('toast', i18nText("agents.0684"))
  if (!confirmDelete.value) {
    confirmDelete.value = true
    return
  }
  const seq = ++opSeq
  deleting.value = true
  try {
    await workspaceApi.deleteVmFile(item.agent_id, item.path)
    if (seq !== opSeq) return
    const stillViewing = current.value === item
    emit('removed', item)
    emit('toast', i18nText("agents.0685"))
    if (stillViewing) emit('close')
  } catch (error) {
    if (seq !== opSeq || current.value !== item) return
    emit('toast', error instanceof ApiError ? error.message : i18nText("agents.0241"))
  } finally {
    if (seq === opSeq) {
      deleting.value = false
      confirmDelete.value = false
    }
  }
}

function onKey(event: KeyboardEvent): void {
  if (!props.open) return
  if (event.key === 'Escape') emit('close')
  if (event.key === 'ArrowLeft') step(-1)
  if (event.key === 'ArrowRight') step(1)
}

watch(
  () => props.open,
  (open) => {
    document.body.style.overflow = open ? 'hidden' : ''
    opSeq += 1
    if (!open) return
    index.value = clamp(props.startIndex)
    zoom.value = 1
    confirmDelete.value = false
    forwarding.value = false
    deleting.value = false
    imageFailed.value = false
    void loadChannels()
  },
)
watch(index, () => { confirmDelete.value = false; imageFailed.value = false })
watch(() => props.items.length, () => { index.value = clamp(index.value) })

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open && current"
      class="fixed inset-0 z-[60] flex flex-col overflow-hidden bg-black/85 text-slate-100 backdrop-blur-sm dark:bg-black/90"
      @click.self="emit('close')"
    >
      <header class="flex shrink-0 items-center justify-between gap-3 px-4 py-3">
        <div class="flex min-w-0 flex-1 items-center gap-2">
          <ImageIcon v-if="kind === 'image'" class="h-4 w-4 text-[#D4D4D8]" />
          <Film v-else-if="kind === 'video'" class="h-4 w-4 text-[#D4D4D8]" />
          <FileText v-else class="h-4 w-4 text-[#D4D4D8]" />
          <span class="min-w-0 truncate text-sm font-medium" :title="current.title">{{ current.title }}</span>
          <span v-if="current.handle" class="shrink-0 text-xs text-slate-400">{{ current.handle }}</span>
        </div>
        <div class="flex items-center gap-3 text-xs text-slate-400">
          <span>{{ index + 1 }} / {{ items.length }}</span>
          <button type="button" class="flex h-10 w-10 items-center justify-center rounded-lg hover:bg-white/10 dark:hover:bg-white/15" :title="$t('vm.0037')" :aria-label="$t('common.0473')" @click="emit('close')">
            <X class="h-4 w-4" />
          </button>
        </div>
      </header>

      <div class="relative flex min-h-0 flex-1 items-center justify-center px-4">
        <button
          type="button" :title="$t('common.0499')" :disabled="index <= 0" @click="step(-1)"
          class="absolute left-3 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/20 disabled:opacity-30 dark:bg-white/10 dark:hover:bg-white/25"
         :aria-label="$t('common.0499')">
          <ChevronLeft class="h-5 w-5" />
        </button>

        <img
          v-if="kind === 'image' && !imageFailed" :src="previewUrl" :alt="current.title"
          class="max-h-[72vh] max-w-full object-contain transition-transform duration-150"
          :style="{ transform: `scale(${zoom})` }"
          @error="imageFailed = true"
        />
        <div v-else-if="kind === 'image'" class="max-w-md rounded-xl border border-white/10 bg-white/5 px-6 py-8 text-center text-sm text-slate-300">
          <ImageIcon class="mx-auto mb-2 h-8 w-8 text-slate-400" />{{ $t('agents.0686') }}</div>
        <video v-else-if="kind === 'video'" :src="current.download_url" class="max-h-[72vh] max-w-full rounded-lg bg-black" controls />
        <iframe
          v-else-if="kind === 'pdf'" :src="previewUrl" :title="$t('agents.0902')"
          class="h-[72vh] w-full max-w-5xl rounded-lg border border-white/10 bg-white"
        />
        <div v-else class="rounded-xl border border-white/10 bg-white/5 px-6 py-8 text-center text-sm text-slate-300">
          <FileText class="mx-auto mb-2 h-8 w-8 text-slate-400" />{{ $t('agents.0687') }}</div>

        <button
          type="button" :title="$t('common.0526')" :disabled="index >= items.length - 1" @click="step(1)"
          class="absolute right-3 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/20 disabled:opacity-30 dark:bg-white/10 dark:hover:bg-white/25"
         :aria-label="$t('common.0526')">
          <ChevronRight class="h-5 w-5" />
        </button>
      </div>

      <footer class="shrink-0 border-t border-white/10 bg-[#111113] px-4 py-3 dark:border-white/15 dark:bg-[#0A0A0B]">
        <div class="mx-auto flex max-w-5xl flex-wrap items-center gap-2 text-xs">
          <template v-if="kind === 'image'">
            <button type="button" :title="$t('common.0554')" class="flex h-10 w-10 items-center justify-center rounded-lg border border-white/15 hover:bg-white/10 dark:border-white/20 dark:hover:bg-white/15" @click="zoomBy(-0.25)" :aria-label="$t('common.0554')">
              <ZoomOut class="h-3.5 w-3.5" />
            </button>
            <button type="button" :title="$t('common.0583')" class="flex h-10 w-10 items-center justify-center rounded-lg border border-white/15 hover:bg-white/10 dark:border-white/20 dark:hover:bg-white/15" @click="zoomBy(0.25)" :aria-label="$t('common.0583')">
              <ZoomIn class="h-3.5 w-3.5" />
            </button>
          </template>
          <button
            type="button" @click="download"
            class="inline-flex min-h-[40px] items-center gap-1 rounded-lg bg-[#18181B] px-2.5 py-1.5 font-medium text-white hover:bg-[#2A2A2E] dark:bg-[#18181B] dark:hover:bg-[#2A2A2E]"
          >
            <Download class="h-3.5 w-3.5" />{{ $t('agents.0688') }}</button>
          <a
            v-if="kind === 'pdf'" :href="previewUrl" target="_blank" rel="noopener"
            class="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-white/15 px-2.5 py-1.5 hover:bg-white/10 dark:border-white/20 dark:hover:bg-white/15"
          >
            <FileText class="h-3.5 w-3.5" />{{ $t('agents.0689') }}</a>
          <div class="ml-auto flex flex-wrap items-center gap-2">
            <input
              v-model="caption" type="text" maxlength="200" :placeholder="$t('agents.0903')"
              class="min-h-[40px] w-36 rounded-lg border border-white/15 bg-white/5 px-2 py-1.5 text-slate-100 placeholder:text-slate-500 dark:border-white/20 dark:bg-white/10"
            />
            <select v-model="channelId" class="min-h-[40px] rounded-lg border border-white/15 bg-white/5 px-2 py-1.5 text-slate-100 dark:border-white/20 dark:bg-white/10">
              <option :value="null" class="text-slate-900">{{ $t('agents.0690') }}</option>
              <option v-for="channel in channels" :key="channel.id" :value="channel.id" class="text-slate-900">{{ channel.name }}</option>
            </select>
            <button
              type="button" :title="$t('common.0613')" :disabled="!canForward || forwarding" @click="forward"
              class="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-white/15 px-2.5 py-1.5 hover:bg-white/10 disabled:opacity-40 dark:border-white/20 dark:hover:bg-white/15"
            >
              <Loader2 v-if="forwarding" class="h-3.5 w-3.5 animate-spin" />
              <Send v-else class="h-3.5 w-3.5" />{{ $t('agents.0691') }}</button>
            <span class="mx-1 h-5 w-px bg-white/15" aria-hidden="true"></span>
            <button
              type="button" :disabled="!canForward || deleting" @click="removeFromVm"
              :title="confirmDelete ? $t('agents.0692') : $t('agents.0693')"
              class="inline-flex min-h-[40px] items-center gap-1 rounded-lg border px-2.5 py-1.5 disabled:opacity-40"
              :class="confirmDelete ? 'border-red-400 bg-red-500/20 text-red-200' : 'border-white/15 hover:bg-white/10 dark:border-white/20 dark:hover:bg-white/15'"
            >
              <Loader2 v-if="deleting" class="h-3.5 w-3.5 animate-spin" />
              <Trash2 v-else class="h-3.5 w-3.5" />
              {{ confirmDelete ? $t('agents.0269') : $t('agents.0270') }}
            </button>
          </div>
        </div>
      </footer>
    </div>
  </Teleport>
</template>
