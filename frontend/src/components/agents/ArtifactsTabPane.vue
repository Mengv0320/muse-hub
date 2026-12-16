<script setup lang="ts">import { t as i18nText } from '@/i18n'
import { computed, ref, watch } from 'vue'
import { BellOff, FolderOpen, Image as ImageIcon, Link2, Loader2, Pencil, Pin, PinOff, Play, RefreshCw, Trash2, Video, FileText, Share2 } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { artifactsSpacesApi } from '@/api/artifactsSpaces'
import type { ArtifactFailure, ArtifactItem } from '@/api/artifactsSpaces'
import GalleryLightboxModal from './GalleryLightboxModal.vue'
import SpaceRunnerModal from './SpaceRunnerModal.vue'
import type { AgentOut } from '@/types/muse'
import { useNativeRealtimeRefresh } from '@/composables/useNativeRealtimeRefresh'
import FileLibrarySearchPane from '@/components/vm/FileLibrarySearchPane.vue'
interface SpaceCard {
  slug: string; name: string; description?: string; is_shared?: boolean; construction_status?: string; preview_card_url?: string
}
const props = withDefaults(
  defineProps<{
    agentId?: number | null
    agent?: AgentOut | null
    mode?: 'artifacts' | 'spaces'
    spaces?: SpaceCard[]
  }>(),
  { agentId: null, agent: null, mode: 'artifacts', spaces: () => [] },
)
const emit = defineEmits<{ toast: [message: string] }>()

const items = ref<ArtifactItem[]>([])
const failed = ref<ArtifactFailure[]>([])
const loading = ref(false)
const error = ref('')
const keyword = ref('')
const kindFilter = ref<'all' | 'image' | 'video' | 'doc' | 'other'>('all')
const agentFilter = ref<'all' | number>('all')
const busy = ref('')
const confirmKey = ref(''); let loadSeq = 0
const lightboxOpen = ref(false)
const lightboxIndex = ref(0)
const spaceRows = ref<SpaceCard[]>(props.spaces)
const renameSlug = ref('')
const runOpen = ref(false); const runSlug = ref('')
const renameDraft = ref('')
const shareSummary = ref<Record<string, string>>({})
const brokenPreviews = ref<Record<string, boolean>>({})
watch(() => props.spaces, (rows) => { spaceRows.value = rows })
watch(() => props.agentId, () => { if (props.mode === 'artifacts') void load() })
useNativeRealtimeRefresh(computed(() => props.agentId ?? null), () => { void load() }, ['fs'])

const agentOptions = computed(() => {
  const seen = new Map<number, string>()
  for (const item of items.value) {
    if (item.agent_id) seen.set(item.agent_id, item.display_name || item.handle || i18nText("agents.0232", { 0: item.agent_id }))
  }
  return [...seen.entries()].map(([id, name]) => ({ id, name }))
})

function kindOf(kind: string, title = ''): 'image' | 'video' | 'doc' | 'other' {
  const raw = `${kind} ${title}`.toLowerCase()
  if (/(image|img|png|jpe?g|webp|gif)/.test(raw)) return 'image'
  if (/(video|mp4|webm|mov)/.test(raw)) return 'video'
  if (/(pdf|doc|docx|md|txt|xls|ppt|sheet|slide)/.test(raw)) return 'doc'
  return 'other'
}

const visible = computed(() => {
  const word = keyword.value.trim().toLowerCase()
  return items.value.filter((item) => {
    if (agentFilter.value !== 'all' && item.agent_id !== agentFilter.value) return false
    if (kindFilter.value !== 'all' && kindOf(item.kind, item.title) !== kindFilter.value) return false
    if (!word) return true
    return `${item.title} ${item.handle || ''}`.toLowerCase().includes(word)
  })
})

const lightboxItems = computed(() =>
  visible.value.map((item) => ({
    key: item.artifact_ref || String(item.id),
    title: item.title,
    kind: item.kind || kindOf(item.kind, item.title),
    preview_url: item.preview_url,
    download_url: item.preview_url || item.share_url || '',
    agent_id: item.agent_id,
    handle: item.handle,
  })),
)

async function load(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const result = await artifactsSpacesApi.list(props.agentId ?? null, 60)
    if (seq !== loadSeq) return
    items.value = result.items
    failed.value = result.failed
  } catch (err) {
    if (seq !== loadSeq) return
    error.value = err instanceof ApiError ? err.message : i18nText("agents.0233")
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function togglePin(item: ArtifactItem): Promise<void> {
  if (!item.agent_id || busy.value) return
  busy.value = `pin-${item.artifact_ref}`
  try {
    const result = await artifactsSpacesApi.pin(item.agent_id, item.artifact_ref, !item.pinned)
    item.pinned = result.pinned ?? !item.pinned
    emit('toast', item.pinned ? i18nText("agents.0234") : i18nText("agents.0235"))
  } catch (err) {
    emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0236"))
  } finally {
    busy.value = ''
  }
}

async function copyShare(item: ArtifactItem): Promise<void> {
  if (!item.agent_id || busy.value) return
  busy.value = `share-${item.artifact_ref}`
  try {
    const result = await artifactsSpacesApi.share(item.agent_id, item.artifact_ref)
    if (!result.share_url) return emit('toast', i18nText("agents.0237"))
    await navigator.clipboard.writeText(result.share_url)
    emit('toast', i18nText("agents.0238"))
  } catch (err) {
    emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0239"))
  } finally {
    busy.value = ''
  }
}

async function removeArtifact(item: ArtifactItem): Promise<void> {
  if (!item.agent_id || busy.value) return
  const key = `remove-${item.artifact_ref}`
  if (confirmKey.value !== key) {
    confirmKey.value = key
    return
  }
  busy.value = key
  try {
    await artifactsSpacesApi.remove(item.agent_id, item.artifact_ref)
    items.value = items.value.filter((row) => row.artifact_ref !== item.artifact_ref)
    confirmKey.value = ''
    emit('toast', i18nText("agents.0240"))
  } catch (err) {
    emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0241"))
  } finally {
    busy.value = ''
  }
}

function openPreview(item: ArtifactItem): void {
  const key = item.artifact_ref || String(item.id)
  const index = lightboxItems.value.findIndex((row) => row.key === key)
  lightboxIndex.value = index >= 0 ? index : 0
  lightboxOpen.value = true
}

function onRemoved(target: { key?: string; title?: string; handle?: string }): void {
  if (target.key) items.value = items.value.filter((item) => (item.artifact_ref || String(item.id)) !== target.key)
  else items.value = items.value.filter((item) => !(item.title === target.title && (item.handle || '') === (target.handle || '')))
}

function startRename(space: SpaceCard): void {
  renameSlug.value = space.slug
  renameDraft.value = space.name
}

function runSpace(space: SpaceCard): void {
  if (!props.agent) return
  runSlug.value = space.slug
  runOpen.value = true
}

async function submitRename(space: SpaceCard): Promise<void> {
  if (!props.agentId || busy.value) return
  busy.value = `rename-${space.slug}`
  try {
    const result = await artifactsSpacesApi.renameSpace(props.agentId, space.slug, renameDraft.value)
    spaceRows.value = spaceRows.value.map((row) => (row.slug === space.slug ? { ...row, name: result.name || renameDraft.value } : row))
    renameSlug.value = ''
    emit('toast', i18nText("agents.0242"))
  } catch (err) {
    emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0243"))
  } finally {
    busy.value = ''
  }
}

async function loadShareStatus(space: SpaceCard): Promise<void> {
  if (!props.agentId || busy.value) return
  busy.value = `status-${space.slug}`
  try {
    const result = await artifactsSpacesApi.getSpaceShareSettings(props.agentId, space.slug)
    const count = Object.keys(result.settings || {}).length; shareSummary.value = { ...shareSummary.value, [space.slug]: count ? i18nText("agents.0244", { 0: count }) : i18nText("agents.0245") }
  } catch (err) { emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0246")) }
  finally { busy.value = '' }
}

async function publishSpace(space: SpaceCard): Promise<void> {
  if (!props.agentId || busy.value) return
  busy.value = `pub-${space.slug}`
  try {
    const result = await artifactsSpacesApi.shareSpace(props.agentId, space.slug)
    if (result.share_url) await navigator.clipboard.writeText(result.share_url)
    emit('toast', result.share_url ? i18nText("agents.0247") : i18nText("agents.0248"))
  } catch (err) { emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0249")) }
  finally { busy.value = '' }
}

async function removeSpace(space: SpaceCard): Promise<void> {
  if (!props.agentId || busy.value) return
  const key = `space-${space.slug}`
  if (confirmKey.value !== key) {
    confirmKey.value = key
    return
  }
  busy.value = key
  try {
    await artifactsSpacesApi.deleteSpace(props.agentId, space.slug)
    spaceRows.value = spaceRows.value.filter((row) => row.slug !== space.slug)
    confirmKey.value = ''
    emit('toast', i18nText("agents.0250"))
  } catch (err) {
    emit('toast', err instanceof ApiError ? err.message : i18nText("agents.0251"))
  } finally {
    busy.value = ''
  }
}
if (props.mode === 'artifacts') void load()
</script>
<template>
  <div class="flex h-full min-h-0 flex-col bg-white dark:bg-[#17171A]">
    <div v-if="mode === 'artifacts'" class="flex flex-wrap items-center gap-2 border-b border-[#EAEAEF] px-4 py-2.5 dark:border-[#2A2A31]">
      <select v-model="agentFilter" class="rounded-lg border border-[#EAEAEF] bg-white px-2 py-1.5 text-xs text-slate-700 dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-slate-200">
        <option value="all">{{ $t('agents.0252') }}</option>
        <option v-for="agent in agentOptions" :key="agent.id" :value="agent.id">{{ agent.name }}</option>
      </select>
      <select v-model="kindFilter" class="rounded-lg border border-[#EAEAEF] bg-white px-2 py-1.5 text-xs text-slate-700 dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-slate-200">
        <option value="all">{{ $t('agents.0253') }}</option>
        <option value="image">{{ $t('agents.0254') }}</option>
        <option value="video">{{ $t('agents.0255') }}</option>
        <option value="doc">{{ $t('agents.0256') }}</option>
        <option value="other">{{ $t('agents.0257') }}</option>
      </select>
      <input v-model="keyword" type="search" :placeholder="$t('common.0163')" class="w-52 rounded-lg border border-[#EAEAEF] px-2 py-1.5 text-xs text-slate-700 outline-none focus:border-[#18181B] dark:border-[#2A2A31] dark:bg-[#17171A] dark:text-slate-200" />
      <span class="text-xs text-slate-400 dark:text-slate-500">{{ $t('agents.0258') }}{{ visible.length }}{{ $t('agents.0259') }}</span>
      <button type="button" class="ml-auto inline-flex items-center gap-1 rounded-lg border border-[#EAEAEF] px-2 py-1.5 text-xs text-slate-600 hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#141416]" :disabled="loading" @click="load"><RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />{{ $t('agents.0162') }}</button>
    </div>
    <div v-if="mode === 'artifacts'" class="min-h-0 flex-1 overflow-y-auto p-4">
      <div v-if="error" class="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600 dark:border-red-500/40 dark:bg-red-500/10 dark:text-red-300">{{ error }}</div>
      <div v-if="failed.length" class="mb-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-300">
        <BellOff class="mt-0.5 h-3.5 w-3.5 shrink-0" />{{ failed.length }}{{ $t('agents.0260') }}{{ failed.map((row) => row.handle).join('、') }}）
      </div>
      <div v-if="loading && !items.length" class="flex items-center gap-2 py-10 text-xs text-slate-500 dark:text-slate-400"><Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0261') }}</div>
      <div v-else-if="!visible.length" class="flex flex-col items-center gap-2 py-16 text-xs text-slate-400 dark:text-slate-500"><FolderOpen class="h-8 w-8" />{{ $t('agents.0262') }}</div>
      <div v-else class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <article v-for="item in visible" :key="item.artifact_ref || item.id" class="group relative flex gap-3 rounded-xl border border-[#EAEAEF] bg-white p-3 transition hover:border-[#E4E4E8] hover:shadow-sm dark:border-[#2A2A31] dark:bg-[#17171A] dark:hover:border-[#2A2A31]">
          <button type="button" class="h-16 w-16 shrink-0 overflow-hidden rounded-lg bg-[#F4F4F5] dark:bg-[#1F1F23]" :title="$t('agents.0528')" @click="openPreview(item)">
            <img v-if="item.preview_url && !brokenPreviews[item.artifact_ref || String(item.id)]" :src="item.preview_url" :alt="item.title" class="h-full w-full object-cover" loading="lazy" @error="brokenPreviews[item.artifact_ref || String(item.id)] = true" />
            <span v-else-if="item.preview_url" class="flex h-full flex-col items-center justify-center text-[9px] text-[#8A8A93]"><ImageIcon class="h-4 w-4" />{{ $t('agents.0263') }}</span>
            <ImageIcon v-else-if="kindOf(item.kind, item.title) === 'image'" class="mx-auto h-6 w-6 text-slate-400" />
            <Video v-else-if="kindOf(item.kind, item.title) === 'video'" class="mx-auto h-6 w-6 text-slate-400" />
            <FileText v-else class="mx-auto h-6 w-6 text-slate-400" />
          </button>
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-1.5"><span v-if="item.pinned" class="inline-flex items-center gap-0.5 rounded bg-[#FFFBEB] px-1.5 py-0.5 text-[10px] text-[#B45309] dark:bg-[#78350F] dark:text-[#D97706]"><Pin class="h-3 w-3" />{{ $t('agents.0264') }}</span><p class="truncate text-sm font-medium text-slate-800 dark:text-slate-100">{{ item.title }}</p></div>
            <p class="mt-0.5 truncate text-xs text-slate-400 dark:text-slate-500">{{ item.handle || $t('agents.0265') }} · {{ item.kind || $t('agents.0266') }}</p>
            <div class="mt-2 flex flex-wrap items-center gap-1.5">
              <button type="button" class="inline-flex items-center gap-1 rounded border border-[#EAEAEF] px-1.5 py-0.5 text-[11px] text-slate-600 hover:bg-[#F4F4F5] disabled:opacity-40 dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]" :disabled="busy === `pin-${item.artifact_ref}`" @click="togglePin(item)"><PinOff v-if="item.pinned" class="h-3 w-3" /><Pin v-else class="h-3 w-3" />{{ item.pinned ? $t('agents.0267') : $t('agents.0264') }}</button>
              <button type="button" class="inline-flex items-center gap-1 rounded border border-[#EAEAEF] px-1.5 py-0.5 text-[11px] text-slate-600 hover:bg-[#F4F4F5] disabled:opacity-40 dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]" :disabled="busy === `share-${item.artifact_ref}`" @click="copyShare(item)"><Link2 class="h-3 w-3" />{{ $t('agents.0268') }}</button>
              <button type="button" class="inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] disabled:opacity-40" :class="confirmKey === `remove-${item.artifact_ref}` ? 'border-red-300 text-red-600 dark:border-red-500/50 dark:text-red-300' : 'border-[#EAEAEF] text-slate-600 hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]'" :disabled="busy === `remove-${item.artifact_ref}`" @click="removeArtifact(item)"><Trash2 class="h-3 w-3" />{{ confirmKey === `remove-${item.artifact_ref}` ? $t('agents.0269') : $t('agents.0270') }}</button>
            </div>
          </div>
        </article>
      </div>
      <FileLibrarySearchPane v-if="agentId" :agent-id="agentId" class="mt-4" />
    </div>
    <div v-else class="min-h-0 flex-1 overflow-y-auto p-4">
      <div v-if="!spaceRows.length" class="flex flex-col items-center gap-2 py-16 text-xs text-slate-400 dark:text-slate-500"><FolderOpen class="h-8 w-8" />{{ $t('agents.0271') }}</div>
      <div v-else class="space-y-2">
        <div v-for="space in spaceRows" :key="space.slug" class="flex flex-wrap items-center gap-2 rounded-xl border border-[#EAEAEF] px-3 py-2 dark:border-[#2A2A31] dark:bg-[#17171A]">
          <img v-if="space.preview_card_url" :src="space.preview_card_url" alt="" class="h-7 w-7 shrink-0 rounded object-cover" /><span v-if="space.is_shared" class="shrink-0 rounded bg-[#F4F4F6] px-1 text-[10px] text-[#18181B] dark:bg-[#18181B]/15 dark:text-[#D4D4D8]">{{ $t('agents.0272') }}</span>
          <input v-if="renameSlug === space.slug" v-model="renameDraft" maxlength="120" class="w-48 rounded border border-[#18181B] px-2 py-1 text-xs dark:border-[#18181B] dark:bg-[#1F1F23] dark:text-slate-100" />
          <span v-else class="truncate text-sm text-slate-800 dark:text-slate-100">{{ space.name }}</span>
          <span v-if="shareSummary[space.slug]" class="rounded bg-[#F4F4F6] px-1.5 py-0.5 text-[10px] text-[#18181B] dark:bg-[#232329] dark:text-[#D4D4D8]">{{ shareSummary[space.slug] }}</span>
          <div class="ml-auto flex items-center gap-1.5">
            <button v-if="renameSlug === space.slug" type="button" class="rounded border border-[#18181B] px-2 py-0.5 text-[11px] text-[#18181B] dark:border-[#18181B] dark:text-[#D4D4D8]" @click="submitRename(space)">{{ $t('agents.0178') }}</button>
            <button v-else type="button" class="inline-flex items-center gap-1 rounded border border-[#EAEAEF] px-2 py-0.5 text-[11px] text-slate-600 hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]" @click="startRename(space)"><Pencil class="h-3 w-3" />{{ $t('agents.0273') }}</button>
            <button v-if="agent" type="button" class="inline-flex items-center gap-1 rounded border border-[#18181B] px-2 py-0.5 text-[11px] text-[#18181B] hover:bg-[#F4F4F6] disabled:opacity-40 dark:border-[#18181B] dark:text-[#D4D4D8] dark:hover:bg-[#232329]" :disabled="!agentId" @click="runSpace(space)"><Play class="h-3 w-3" />{{ $t('agents.0274') }}</button>
            <button type="button" class="inline-flex items-center gap-1 rounded border border-[#EAEAEF] px-2 py-0.5 text-[11px] text-slate-600 hover:bg-[#F4F4F5] disabled:opacity-40 dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]" :disabled="!agentId" @click="loadShareStatus(space)"><Share2 class="h-3 w-3" />{{ $t('agents.0275') }}</button>
            <button type="button" class="inline-flex items-center gap-1 rounded border border-[#EAEAEF] px-2 py-0.5 text-[11px] text-slate-600 hover:bg-[#F4F4F5] disabled:opacity-40 dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]" :disabled="!agentId || busy === `pub-${space.slug}`" @click="publishSpace(space)"><Link2 class="h-3 w-3" />{{ $t('agents.0276') }}</button>
            <button type="button" class="inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px]" :class="confirmKey === `space-${space.slug}` ? 'border-red-300 text-red-600 dark:border-red-500/50 dark:text-red-300' : 'border-[#EAEAEF] text-slate-600 hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-slate-300 dark:hover:bg-[#1F1F23]'" @click="removeSpace(space)"><Trash2 class="h-3 w-3" />{{ confirmKey === `space-${space.slug}` ? $t('agents.0269') : $t('agents.0270') }}</button>
          </div>
        </div>
      </div>
    </div>
    <SpaceRunnerModal :open="runOpen" :agent="agent" :slug="runSlug" @close="runOpen = false" @toast="(t) => emit('toast', t.text)" />
    <GalleryLightboxModal :open="lightboxOpen" :items="lightboxItems" :start-index="lightboxIndex" @close="lightboxOpen = false" @removed="onRemoved" @toast="emit('toast', $event)" />
  </div>
</template>
