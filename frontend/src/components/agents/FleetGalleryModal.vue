<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { Download, Eye, FileText, Film, Image as ImageIcon, Loader2, RefreshCw, Search, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { vmMediaOpsApi, type FleetGalleryItem } from '@/api/vmMediaOps'
import type { AgentOut } from '@/types/muse'
const ArtifactsTabPane = defineAsyncComponent(() => import('./ArtifactsTabPane.vue'))
import GalleryLightboxModal from './GalleryLightboxModal.vue'
import { useClientPager } from '@/composables/useClientPager'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; agents?: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()
const dialogRoot = ref<HTMLElement | null>(null); useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })
type FilterKind = 'all' | 'image' | 'video' | 'doc'
const FILTERS: Array<{ key: FilterKind; label: string }> = [
  { key: 'all', label: i18nText("agents.0104") },
  { key: 'image', label: i18nText("agents.0254") },
  { key: 'video', label: i18nText("agents.0255") },
  { key: 'doc', label: i18nText("agents.0256") },
]
const IMAGE_EXT = new Set(['png', 'jpg', 'jpeg', 'webp', 'gif', 'avif', 'svg', 'bmp'])
const VIDEO_EXT = new Set(['mp4', 'webm', 'mov', 'm4v', 'mkv'])
const DOC_EXT = new Set(['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'md', 'csv', 'json', 'zip'])
const query = ref('')
const filter = ref<FilterKind>('all')
const items = ref<FleetGalleryItem[]>([])
const failed = ref(0)
const loading = ref(false)
const error = ref('')
const tab = ref<'gallery' | 'artifacts'>('gallery')
const lightboxOpen = ref(false)
const lightboxIndex = ref(0)
const agentFilter = ref(0)
const brokenThumbs = ref(new Set<string>())
let loadSeq = 0

function keyOf(item: { agent_id?: number; path?: string }): string {
  return `${item.agent_id ?? 0}:${item.path ?? ''}`
}

const agentOptions = computed(() => {
  const seen = new Map<number, string>()
  for (const item of items.value) {
    if (!seen.has(item.agent_id)) seen.set(item.agent_id, item.handle)
  }
  return [...seen].map(([id, handle]) => ({ id, handle }))
})

interface LightboxItem {
  key: string
  title: string
  kind: string
  preview_url?: string
  thumbnail_url?: string
  download_url: string
  agent_id?: number
  path?: string
  handle?: string
}

const previewItems = computed<LightboxItem[]>(() =>
  filtered.value.map((item) => ({
    key: keyOf(item),
    title: item.name,
    kind: item.kind,
    thumbnail_url: item.thumbnail_url,
    download_url: item.download_url,
    agent_id: item.agent_id,
    path: item.path,
    handle: item.handle,
  })),
)

function extOf(name: string): string {
  return name.split('.').pop()?.toLowerCase() ?? ''
}

function kindOf(item: FleetGalleryItem): 'image' | 'video' | 'doc' | 'other' {
  const ext = extOf(item.name)
  if (item.kind === 'image' || IMAGE_EXT.has(ext)) return 'image'
  if (item.kind === 'video' || VIDEO_EXT.has(ext)) return 'video'
  if (DOC_EXT.has(ext)) return 'doc'
  return 'other'
}

function iconOf(item: FleetGalleryItem) {
  const kind = kindOf(item)
  if (kind === 'image') return ImageIcon
  if (kind === 'video') return Film
  return FileText
}

function sizeOf(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

const filtered = computed(() => {
  const ids = props.agents ? new Set(props.agents.map((a) => a.id)) : null
  return items.value.filter(
    (item) =>
      (!ids || ids.has(item.agent_id)) &&
      (agentFilter.value === 0 || item.agent_id === agentFilter.value) &&
      (filter.value === 'all' || kindOf(item) === filter.value),
  )
})

const {
  page: galleryPage,
  pages: galleryPages,
  items: pagedFiltered,
  next: nextGalleryPage,
  prev: prevGalleryPage,
} = useClientPager(filtered, 24)

async function load() {
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const res = await vmMediaOpsApi.getGallery(query.value, 80)
    if (seq !== loadSeq) return
    items.value = res.items
    failed.value = res.failed.length
    brokenThumbs.value.clear()
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof ApiError ? err.message : i18nText("agents.0515")
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function preview(item: FleetGalleryItem) {
  const index = filtered.value.findIndex((candidate) => keyOf(candidate) === keyOf(item))
  lightboxIndex.value = index >= 0 ? index : 0
  lightboxOpen.value = true
}

function onLightboxRemoved(removed: { key?: string; agent_id?: number; path?: string }) {
  items.value = items.value.filter((item) => keyOf(item) !== keyOf(removed))
  if (!previewItems.value.length) {
    lightboxOpen.value = false
    lightboxIndex.value = 0
  }
}

function download(item: FleetGalleryItem) {
  const url = new URL(item.download_url, window.location.origin)
  url.searchParams.set('download', '1')
  const link = document.createElement('a')
  link.href = url.toString()
  link.download = item.name
  document.body.appendChild(link)
  link.click()
  link.remove()
}

watch([filter, agentFilter], () => {
  galleryPage.value = 1
})

watch(
  () => props.open,
  (open) => {
    if (open) {
      void load()
      return
    }
    loadSeq += 1
    loading.value = false
    lightboxOpen.value = false
    error.value = ''
    agentFilter.value = 0
    galleryPage.value = 1
    brokenThumbs.value.clear()
    query.value = ''
    filter.value = 'all'
  },
  { immediate: true },
)
defineExpose({ preview, previewItems, filtered, onLightboxRemoved, filter, lightboxIndex, items, load, galleryPage, agentFilter })
</script>

<template>
<div v-if="open" ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('agents.0518')" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-4 animate-fade" @click.self="emit('close')">
    <div class="w-full max-w-[900px] h-[100dvh] sm:h-[84vh] bg-white rounded-none sm:rounded-2xl shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-4 py-3 border-b border-[#EAEAEF] flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#F4F4F6] text-[#18181B] flex items-center justify-center shrink-0">
            <ImageIcon class="w-4 h-4" />
          </div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113]">{{ $t('agents.0516') }}</h2>
            <p class="text-[11px] text-[#8A8A93] truncate">{{ $t('agents.0517') }}</p>
          </div>
        </div>
        <button :title="$t('vm.0037')" :aria-label="$t('common.0379')" class="w-10 h-10 rounded-lg bg-[#F4F4F5] hover:bg-[#E4E4E7] text-[#52525B] flex items-center justify-center shrink-0 pressable" @click="emit('close')">
          <X class="w-4 h-4" />
        </button>
      </div>

      <div class="px-4 py-2 border-b border-[#EAEAEF] flex items-center gap-1.5 shrink-0 text-xs">
        <button class="px-2.5 py-1 rounded-md font-medium min-h-[40px] sm:min-h-0" :class="tab === 'gallery' ? 'bg-[#F4F4F6] text-[#18181B]' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="tab = 'gallery'; load()">{{ $t('agents.0518') }}</button>
        <button class="px-2.5 py-1 rounded-md font-medium min-h-[40px] sm:min-h-0" :class="tab === 'artifacts' ? 'bg-[#F4F4F6] text-[#18181B]' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="tab = 'artifacts'">{{ $t('agents.0519') }}</button>
        <span class="ml-auto text-[10px] text-[#8A8A93]">{{ tab === 'gallery' ? $t('agents.0520', { 0: filtered.length, "1": failed ? $t('common.10302', { count: failed }) : '' }) : $t('agents.0521') }}</span>
      </div>

      <div v-if="tab === 'gallery'" class="px-4 py-2.5 border-b border-[#EAEAEF] bg-[#FAFAFB] space-y-2 shrink-0">
        <form class="flex items-center gap-2" @submit.prevent="load">
          <div class="relative flex-1 min-w-0">
            <Search class="w-3.5 h-3.5 text-[#8A8A93] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              v-model="query"
              type="text"
              maxlength="200"
              :placeholder="$t('agents.0900')"
              class="w-full pl-8 pr-3 py-1.5 rounded-md border border-[#EAEAEF] bg-white text-xs focus:outline-none focus:border-[#18181B]"
            />
          </div>
          <button type="submit" class="px-3 py-1.5 rounded-md bg-[#18181B] hover:bg-[#2A2A2E] text-white text-xs font-medium inline-flex items-center gap-1 min-h-[40px] sm:min-h-0">
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />{{ $t('agents.0522') }}</button>
        </form>
        <div class="flex items-center gap-1.5 flex-wrap">
          <select
            v-model.number="agentFilter"
            class="h-10 sm:h-7 px-2 rounded-md border border-[#EAEAEF] bg-white text-[11px] text-[#52525B]"
          >
            <option :value="0">{{ $t('agents.0523') }}</option>
            <option v-for="agent in agentOptions" :key="agent.id" :value="agent.id">{{ agent.handle }}</option>
          </select>
          <button
            v-for="f in FILTERS"
            :key="f.key"
            class="px-3 py-1 rounded-full text-[11px] border transition min-h-[40px] sm:min-h-0"
            :class="filter === f.key ? 'bg-[#F4F4F6] border-[#18181B] text-[#18181B] font-medium' : 'bg-white border-[#EAEAEF] text-[#52525B]'"
            @click="filter = f.key"
          >{{ f.label }}</button>
        </div>
      </div>

      <div v-if="tab === 'gallery'" class="flex-1 overflow-auto feishu-scroll p-3 bg-[#FAFAFB]">
        <div v-if="error" class="m-2 px-3 py-2 rounded-md bg-red-50 text-[11px] text-red-600 flex items-center justify-between gap-2">
          <span class="min-w-0 break-words">{{ error }}</span><button class="shrink-0 px-2 py-1 rounded border border-red-200 text-red-700" @click="load">{{ $t('agents.0163') }}</button>
        </div>
        <div v-if="loading && !filtered.length" class="h-40 flex items-center justify-center text-[#8A8A93]"><Loader2 class="w-5 h-5 animate-spin" /></div>
        <div v-else-if="!filtered.length" class="h-40 flex flex-col items-center justify-center gap-2 text-[#8A8A93]">
          <ImageIcon class="w-8 h-8 opacity-40" />
          <span class="text-xs">{{ error ? $t('agents.0524') : $t('agents.0525') }}</span>
        </div>
        <template v-else>
          <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
            <article v-for="item in pagedFiltered" :key="keyOf(item)" class="rounded-lg border border-[#EAEAEF] bg-white overflow-hidden">
              <button class="relative w-full aspect-[4/3] bg-[#F4F4F5] flex items-center justify-center overflow-hidden" :aria-label="$t('agents.0527', { 0: item.name })" @click="preview(item)">
                <img v-if="kindOf(item) === 'image' && item.thumbnail_url && !brokenThumbs.has(keyOf(item))" :src="item.thumbnail_url" :alt="item.name" class="w-full h-full object-cover" loading="lazy" referrerpolicy="no-referrer" @error="brokenThumbs.add(keyOf(item))" />
                <component :is="iconOf(item)" v-else class="w-8 h-8 text-[#A1A1AA]" />
                <span v-if="kindOf(item) === 'image' && item.thumbnail_url && brokenThumbs.has(keyOf(item))" class="absolute bottom-1 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-white/90 px-1 text-[9px] text-[#8A8A93]">{{ $t('agents.0526') }}</span>
              </button>
              <div class="p-2 space-y-1">
                <p class="text-[11px] font-medium text-[#111113] truncate" :title="item.name">{{ item.name }}</p>
                <div class="flex items-center justify-between gap-1 text-[10px] text-[#8A8A93]">
                  <span class="min-w-0 truncate">@{{ item.handle }}</span>
                  <span class="shrink-0">{{ sizeOf(item.size) }}</span>
                </div>
                <div class="flex gap-1.5 pt-0.5">
                  <button class="flex-1 min-h-[40px] px-1 rounded bg-[#F4F4F6] hover:bg-[#E4E4E8] text-[#18181B] text-[11px] inline-flex items-center justify-center gap-0.5" @click="preview(item)"><Eye class="w-3 h-3" />{{ $t('agents.0528') }}</button>
                  <button class="flex-1 min-h-[40px] px-1 rounded bg-[#F4F4F5] hover:bg-[#E4E4E7] text-[#52525B] text-[11px] inline-flex items-center justify-center gap-0.5" @click="download(item)"><Download class="w-3 h-3" />{{ $t('agents.0369') }}</button>
                </div>
              </div>
            </article>
          </div>
          <div v-if="galleryPages > 1" class="mt-2 flex items-center justify-between text-[11px] text-[#8A8A93]">
            <button class="rounded px-2 py-1 min-h-[40px] hover:bg-[#F4F4F5] disabled:opacity-40" :disabled="galleryPage <= 1" @click="prevGalleryPage">{{ $t('agents.0505') }}</button>
            <span>{{ galleryPage }} / {{ galleryPages }}{{ $t('agents.0506') }}{{ filtered.length }}{{ $t('agents.0529') }}</span>
            <button class="rounded px-2 py-1 min-h-[40px] hover:bg-[#F4F4F5] disabled:opacity-40" :disabled="galleryPage >= galleryPages" @click="nextGalleryPage">{{ $t('agents.0508') }}</button>
          </div>
        </template>
      </div>

      <div v-else class="flex-1 min-h-0 overflow-hidden">
        <ArtifactsTabPane mode="artifacts" @toast="(msg: string) => emit('toast', { text: msg, tone: 'info' })" />
      </div>
    </div>

    <GalleryLightboxModal
      :open="lightboxOpen"
      :items="previewItems"
      :start-index="lightboxIndex"
      @close="lightboxOpen = false"
      @removed="onLightboxRemoved"
      @toast="(msg: string) => emit('toast', { text: msg, tone: 'info' })"
    />
  </div>
</template>
