<!-- 挂载点：AgentDetailPage 的「文件与记忆」区块｜props: agentId；无 emits -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { onMounted, ref, watch } from 'vue'
import { FileText, Loader2, RefreshCw, Search } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { museExtensionsApi } from '@/api/museExtensions'
import type { FilePreset, MuseFileEntry } from '@/api/museExtensions'

const props = defineProps<{ agentId: number }>()

const PAGE = 20
const PRESETS: Array<{ key: FilePreset; label: string }> = [
  { key: 'media', label: i18nText("vm.0048") },
  { key: 'artifacts', label: i18nText("vm.0049") },
  { key: 'recents', label: i18nText("vm.0050") },
]

const preset = ref<FilePreset>('media')
const entries = ref<MuseFileEntry[]>([])
const hasMore = ref(false)
const total = ref<number | null>(null)
const loading = ref(false)
const gate = ref('')
const error = ref('')
const searchPath = ref('')
const searchName = ref('')
const searchExt = ref('')
const notice = ref('')
const pendingAction = ref<'' | 'reindex' | 'consolidate'>('')
const confirming = ref(false)
const mode = ref<'library' | 'search'>('library')
let loadSeq = 0
let actionSeq = 0

function errorText(err: unknown): string {
  if (err instanceof Error && err.message) return err.message
  return i18nText("vm.0051")
}

function applyPage(page: { entries: MuseFileEntry[]; has_more: boolean; total?: number | null }, append: boolean): void {
  entries.value = append ? [...entries.value, ...page.entries] : page.entries
  hasMore.value = Boolean(page.has_more)
  total.value = page.total ?? null
}

async function loadLibrary(append = false): Promise<void> {
  const seq = ++loadSeq
  mode.value = 'library'
  loading.value = true
  gate.value = ''
  error.value = ''
  try {
    const page = await museExtensionsApi.fsLibrary(props.agentId, preset.value, PAGE, append ? entries.value.length : 0)
    if (seq !== loadSeq) return
    applyPage(page, append)
  } catch (err: unknown) {
    if (seq !== loadSeq) return
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function runSearch(append = false): Promise<void> {
  if (!searchPath.value.trim()) {
    error.value = i18nText("vm.0052")
    return
  }
  const seq = ++loadSeq
  mode.value = 'search'
  loading.value = true
  gate.value = ''
  error.value = ''
  try {
    const extensions = searchExt.value.split(',').map((item) => item.trim()).filter(Boolean)
    const page = await museExtensionsApi.fsSearch(props.agentId, {
      path: searchPath.value.trim(),
      name_contains: searchName.value.trim() || undefined,
      extensions: extensions.length ? extensions : undefined,
      limit: PAGE,
      offset: append ? entries.value.length : 0,
    })
    if (seq !== loadSeq) return
    applyPage(page, append)
  } catch (err: unknown) {
    if (seq !== loadSeq) return
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function choosePreset(value: FilePreset): void {
  preset.value = value
  void loadLibrary(false)
}

async function confirmMemoryAction(): Promise<void> {
  const action = pendingAction.value
  if (!action || confirming.value) return
  const agentId = props.agentId
  const seq = ++actionSeq
  confirming.value = true
  try {
    if (action === 'reindex') await museExtensionsApi.memoryReindex(agentId, true)
    else await museExtensionsApi.memoryConsolidate(agentId, true)
    if (seq !== actionSeq || props.agentId !== agentId) return
    notice.value = action === 'reindex' ? i18nText("vm.0053") : i18nText("vm.0054")
    pendingAction.value = ''
  } catch (err: unknown) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    pendingAction.value = ''
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === actionSeq) confirming.value = false
  }
}

function consequences(): string {
  return pendingAction.value === 'reindex'
    ? i18nText("vm.0055")
    : i18nText("vm.0056")
}

onMounted(() => void loadLibrary(false))
watch(() => props.agentId, () => {
  actionSeq += 1
  confirming.value = false
  entries.value = []
  hasMore.value = false
  total.value = null
  notice.value = ''
  pendingAction.value = ''
  error.value = ''
  gate.value = ''
  void loadLibrary(false)
})
</script>

<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 text-[#18181B] dark:border-[#2A2A31] dark:bg-[#111113] dark:text-[#EAEAEF]">
    <header class="mb-3 flex items-center justify-between gap-2">
      <h3 class="flex items-center gap-1.5 text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">
        <FileText class="h-4 w-4" />{{ $t('vm.0057') }}</h3>
      <button type="button" :title="$t('agents.0162')" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="loadLibrary(false)" :aria-label="$t('agents.0162')">
        <RefreshCw class="h-4 w-4" />
      </button>
    </header>

    <div class="mb-3 flex flex-wrap gap-1.5">
      <button v-for="item in PRESETS" :key="item.key" type="button" class="h-10 rounded-lg border px-3 text-[12px]" :class="preset === item.key ? 'border-[#18181B] bg-[#18181B] text-white dark:border-[#EAEAEF] dark:bg-[#EAEAEF] dark:text-[#111113]' : 'border-[#EAEAEF] text-[#52525B] dark:border-[#34343C] dark:text-[#A9AEB8]'" @click="choosePreset(item.key)">
        {{ item.label }}
      </button>
    </div>

    <div class="mb-3 flex flex-wrap gap-2">
      <input v-model="searchPath" :placeholder="$t('vm.0225')" class="h-10 min-w-[120px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <input v-model="searchName" :placeholder="$t('common.8404')" class="h-10 min-w-[100px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <input v-model="searchExt" :placeholder="$t('vm.0226')" class="h-10 min-w-[100px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <button type="button" class="flex h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[12px] text-white dark:bg-[#EAEAEF] dark:text-[#111113]" @click="runSearch(false)">
        <Search class="h-3.5 w-3.5" />{{ $t('agents.0387') }}</button>
    </div>

    <p v-if="gate" class="rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">{{ $t('vm.0058') }}{{ gate }}</p>
    <p v-else-if="error" class="text-[12px] text-[#52525B]">{{ error }}</p>
    <p v-if="notice" class="mt-2 text-[12px] text-[#52525B]">{{ notice }}</p>

    <div v-if="loading" class="flex items-center gap-2 py-3 text-[12px] text-[#8A8A93]">
      <Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0332') }}</div>
    <p v-else-if="!entries.length" class="py-2 text-[12px] text-[#8A8A93]">{{ $t('vm.0059') }}</p>
    <ul v-else class="divide-y divide-[#EAEAEF] dark:divide-[#2A2A31]">
      <li v-for="entry in entries" :key="entry.path" class="flex items-center justify-between gap-2 py-2">
        <span class="truncate text-[12px] text-[#18181B] dark:text-[#EAEAEF]">{{ entry.name }}</span>
        <span class="shrink-0 font-mono text-[11px] text-[#8A8A93]">{{ entry.size ?? '-' }}</span>
      </li>
    </ul>

    <div class="mt-3 flex items-center gap-2 text-[11px] text-[#8A8A93]">
      <span v-if="total !== null">{{ $t('agents.0258') }} {{ total }} {{ $t('agents.0428') }}</span>
      <button v-if="hasMore" type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="mode === 'search' ? runSearch(true) : loadLibrary(true)">{{ $t('vm.0060') }}</button>
    </div>

    <div class="mt-4 flex flex-wrap gap-2 border-t border-[#EAEAEF] pt-3 dark:border-[#2A2A31]">
      <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = 'reindex'">{{ $t('vm.0061') }}</button>
      <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = 'consolidate'">{{ $t('vm.0062') }}</button>
    </div>

    <div v-if="pendingAction" class="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" role="dialog" aria-modal="true">
      <div class="w-full max-w-sm rounded-xl border border-[#EAEAEF] bg-white p-4 text-[#18181B] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#EAEAEF]">
        <h4 class="text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">{{ pendingAction === 'reindex' ? $t('vm.0063') : $t('vm.0064') }}</h4>
        <p class="mt-2 text-[12px] text-[#52525B] dark:text-[#A9AEB8]">{{ consequences() }}</p>
        <div class="mt-4 flex justify-end gap-2">
          <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = ''">{{ $t('agents.0048') }}</button>
          <button type="button" class="h-10 rounded-lg bg-[#18181B] px-3 text-[12px] text-white disabled:opacity-50 dark:bg-[#EAEAEF] dark:text-[#111113]" :disabled="confirming" @click="confirmMemoryAction">{{ $t('vm.0065') }}</button>
        </div>
      </div>
    </div>
  </section>
</template>
