<!-- 挂载点：AgentDetailPage 的「文件与记忆」区块｜props: agentId；无 emits -->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { FileText, Loader2, RefreshCw, Search } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { museExtensionsApi } from '@/api/museExtensions'
import type { FilePreset, MuseFileEntry } from '@/api/museExtensions'

const props = defineProps<{ agentId: number }>()

const PAGE = 20
const PRESETS: Array<{ key: FilePreset; label: string }> = [
  { key: 'media', label: '媒体' },
  { key: 'artifacts', label: '产出物' },
  { key: 'recents', label: '最近' },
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
  return '加载文件列表失败'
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
    error.value = '请填写路径（path 必填）'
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
    notice.value = action === 'reindex' ? '已提交记忆索引重建' : '已提交记忆整合'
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
    ? '将重建该 Agent 的长期记忆全文索引：会重新扫描全部记忆文件，期间搜索结果可能不完整。'
    : '将把分散的长期记忆合并整理为新的记忆文件：原始记录可能被重写，且无法自动撤销。'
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
        <FileText class="h-4 w-4" />文件与记忆
      </h3>
      <button type="button" title="刷新" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="loadLibrary(false)" aria-label="刷新">
        <RefreshCw class="h-4 w-4" />
      </button>
    </header>

    <div class="mb-3 flex flex-wrap gap-1.5">
      <button v-for="item in PRESETS" :key="item.key" type="button" class="h-10 rounded-lg border px-3 text-[12px]" :class="preset === item.key ? 'border-[#18181B] bg-[#18181B] text-white dark:border-[#EAEAEF] dark:bg-[#EAEAEF] dark:text-[#111113]' : 'border-[#EAEAEF] text-[#52525B] dark:border-[#34343C] dark:text-[#A9AEB8]'" @click="choosePreset(item.key)">
        {{ item.label }}
      </button>
    </div>

    <div class="mb-3 flex flex-wrap gap-2">
      <input v-model="searchPath" placeholder="路径（必填）" class="h-10 min-w-[120px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <input v-model="searchName" placeholder="名称包含" class="h-10 min-w-[100px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <input v-model="searchExt" placeholder="扩展名，逗号分隔" class="h-10 min-w-[100px] flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-2 text-[12px] outline-none dark:border-[#34343C]" />
      <button type="button" class="flex h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[12px] text-white dark:bg-[#EAEAEF] dark:text-[#111113]" @click="runSearch(false)">
        <Search class="h-3.5 w-3.5" />搜索
      </button>
    </div>

    <p v-if="gate" class="rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">无权访问：{{ gate }}</p>
    <p v-else-if="error" class="text-[12px] text-[#52525B]">{{ error }}</p>
    <p v-if="notice" class="mt-2 text-[12px] text-[#52525B]">{{ notice }}</p>

    <div v-if="loading" class="flex items-center gap-2 py-3 text-[12px] text-[#8A8A93]">
      <Loader2 class="h-4 w-4 animate-spin" />加载中…
    </div>
    <p v-else-if="!entries.length" class="py-2 text-[12px] text-[#8A8A93]">暂无文件</p>
    <ul v-else class="divide-y divide-[#EAEAEF] dark:divide-[#2A2A31]">
      <li v-for="entry in entries" :key="entry.path" class="flex items-center justify-between gap-2 py-2">
        <span class="truncate text-[12px] text-[#18181B] dark:text-[#EAEAEF]">{{ entry.name }}</span>
        <span class="shrink-0 font-mono text-[11px] text-[#8A8A93]">{{ entry.size ?? '-' }}</span>
      </li>
    </ul>

    <div class="mt-3 flex items-center gap-2 text-[11px] text-[#8A8A93]">
      <span v-if="total !== null">共 {{ total }} 条</span>
      <button v-if="hasMore" type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="mode === 'search' ? runSearch(true) : loadLibrary(true)">加载更多</button>
    </div>

    <div class="mt-4 flex flex-wrap gap-2 border-t border-[#EAEAEF] pt-3 dark:border-[#2A2A31]">
      <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = 'reindex'">重建记忆索引</button>
      <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = 'consolidate'">整合记忆</button>
    </div>

    <div v-if="pendingAction" class="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4" role="dialog" aria-modal="true">
      <div class="w-full max-w-sm rounded-xl border border-[#EAEAEF] bg-white p-4 text-[#18181B] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#EAEAEF]">
        <h4 class="text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">{{ pendingAction === 'reindex' ? '确认重建记忆索引？' : '确认整合记忆？' }}</h4>
        <p class="mt-2 text-[12px] text-[#52525B] dark:text-[#A9AEB8]">{{ consequences() }}</p>
        <div class="mt-4 flex justify-end gap-2">
          <button type="button" class="h-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] dark:border-[#34343C]" @click="pendingAction = ''">取消</button>
          <button type="button" class="h-10 rounded-lg bg-[#18181B] px-3 text-[12px] text-white disabled:opacity-50 dark:bg-[#EAEAEF] dark:text-[#111113]" :disabled="confirming" @click="confirmMemoryAction">确认执行</button>
        </div>
      </div>
    </div>
  </section>
</template>
