<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { FileClock, History, Loader2, RotateCcw } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetMemoryApi, type WorkspaceCommit, type WorkspaceRestoreResult } from '@/api/fleetMemory'

const props = defineProps<{ agentId: number; filename: string }>()
const emit = defineEmits<{
  (e: 'restored', payload: WorkspaceRestoreResult): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const commits = ref<WorkspaceCommit[]>([])
const loading = ref(false)
const previewing = ref('')
const activeCommit = ref('')
const content = ref('')
const confirmCommit = ref('')
const restoring = ref(false)
const expanded = ref(false)
const lineCount = computed(() => (content.value ? content.value.split('\n').length : 0))
const isLong = computed(() => content.value.length > 4000 || lineCount.value > 60)
let loadSeq = 0
let previewSeq = 0

function formatTime(value: string | null) {
  if (!value) return '未知时间'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

async function loadHistory() {
  if (!props.agentId || !props.filename) {
    commits.value = []
    activeCommit.value = ''
    content.value = ''
    return
  }
  const seq = ++loadSeq
  loading.value = true
  try {
    const res = await fleetMemoryApi.history(props.agentId, props.filename, 30)
    if (seq !== loadSeq) return
    commits.value = res.commits
    if (!commits.value.length) {
      activeCommit.value = ''
      content.value = ''
    }
  } catch (err) {
    if (seq !== loadSeq) return
    emit('toast', { text: err instanceof ApiError ? err.message : '读取 Git 历史失败', tone: 'error' })
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function openCommit(commit: string) {
  if (previewing.value === commit) return
  const seq = ++previewSeq
  previewing.value = commit
  confirmCommit.value = ''
  expanded.value = false
  try {
    const res = await fleetMemoryApi.preview(props.agentId, commit, props.filename)
    if (seq !== previewSeq) return
    activeCommit.value = commit
    content.value = res.content
  } catch (err) {
    if (seq !== previewSeq) return
    emit('toast', { text: err instanceof ApiError ? err.message : '读取历史版本失败', tone: 'error' })
  } finally {
    if (seq === previewSeq) previewing.value = ''
  }
}

async function restoreActive() {
  if (!activeCommit.value || restoring.value) return
  if (confirmCommit.value !== activeCommit.value) {
    confirmCommit.value = activeCommit.value
    emit('toast', { text: '再次点击确认：将先备份当前版本，再回滚到此提交', tone: 'info' })
    return
  }
  restoring.value = true
  try {
    const res = await fleetMemoryApi.restore(props.agentId, activeCommit.value, props.filename)
    emit('restored', res)
    emit('toast', { text: `${props.filename} 已回滚，当前版本已自动备份`, tone: 'success' })
    confirmCommit.value = ''
    await loadHistory()
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '回滚失败', tone: 'error' })
  } finally {
    restoring.value = false
  }
}

watch(
  () => [props.agentId, props.filename],
  () => {
    previewSeq += 1
    commits.value = []
    activeCommit.value = ''
    content.value = ''
    confirmCommit.value = ''
    expanded.value = false
    void loadHistory()
  },
  { immediate: true },
)
</script>

<template>
  <div class="flex h-full min-h-[320px] flex-col overflow-hidden rounded-xl border border-[#F1F1F3] bg-white dark:border-[#2A2A31] dark:bg-[#17181C]">
    <div class="flex shrink-0 items-center justify-between gap-2 border-b border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
      <div class="flex min-w-0 items-center gap-2">
        <History class="h-4 w-4 shrink-0 text-[#2563EB]" />
        <span class="truncate text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ filename }} 时光机</span>
        <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4]">{{ commits.length }} 次提交</span>
      </div>
      <button title="刷新历史记录" aria-label="刷新历史记录" class="flex min-h-10 min-w-10 items-center justify-center rounded-md p-1 text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-40 dark:text-[#C9CDD4] dark:hover:bg-[#1E1F24]" :disabled="loading" @click="loadHistory">
        <Loader2 v-if="loading" class="h-3.5 w-3.5 animate-spin" />
        <FileClock v-else class="h-3.5 w-3.5" />
      </button>
    </div>

    <div class="grid min-h-0 flex-1 grid-cols-1 sm:grid-cols-[minmax(0,240px)_1fr]">
      <div class="max-h-56 overflow-y-auto border-b border-[#F1F1F3] feishu-scroll dark:border-[#2A2A31] sm:max-h-none sm:border-b-0 sm:border-r">
        <p v-if="!commits.length && !loading" class="px-3 py-4 text-center text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">暂无 Git 提交记录</p>
        <button
          v-for="item in commits"
          :key="item.commit"
          type="button"
          class="block w-full border-l-2 px-3 py-2 text-left transition"
          :class="activeCommit === item.commit
            ? 'border-[#2563EB] bg-[#F4F4F5] dark:bg-[#1E2430]'
            : 'border-transparent hover:bg-[#F7F7F8] dark:hover:bg-[#1E1F24]'"
          @click="openCommit(item.commit)"
        >
          <div class="flex items-center gap-1.5">
            <span class="font-mono text-[10px] text-[#2563EB] dark:text-[#60A5FA]">{{ item.commit.slice(0, 8) }}</span>
            <span class="truncate text-[11px] text-[#8A8A93]">{{ formatTime(item.timestamp) }}</span>
          </div>
          <p class="mt-0.5 truncate text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ item.message || '（无提交说明）' }}</p>
          <p class="truncate text-[10px] text-[#8A8A93] dark:text-[#A9AEB8]">{{ item.author || 'muse' }}</p>
        </button>
      </div>

      <div class="flex min-h-0 flex-col">
        <div class="min-h-0 flex-1 overflow-auto bg-[#F7F7F8] p-3 feishu-scroll dark:bg-[#111113]">
          <div v-if="previewing" class="flex h-full items-center justify-center gap-2 text-[12px] text-[#8A8A93]">
            <Loader2 class="h-4 w-4 animate-spin" />正在读取 {{ previewing.slice(0, 8) }} 的历史全文...
          </div>
          <pre v-else-if="content" class="whitespace-pre-wrap break-words font-mono text-[12px] leading-relaxed text-[#111113] dark:text-[#E5E6EB]" :class="isLong && !expanded ? 'max-h-72 overflow-hidden' : ''">{{ content }}</pre>
          <p v-else class="flex h-full items-center justify-center text-center text-[11px] text-[#8A8A93] dark:text-[#A9AEB8]">选择左侧任一提交，预览该版本完整内容</p>
          <div v-if="content && isLong" class="flex justify-center border-t border-[#F1F1F3] pt-1 dark:border-[#2A2A31]">
            <button type="button" class="inline-flex min-h-10 items-center rounded-md px-2 text-[11px] text-[#2563EB] hover:bg-[#F4F4F5] dark:text-[#60A5FA] dark:hover:bg-[#1E1F24]" @click="expanded = !expanded">
              {{ expanded ? '收起全文' : `展开全部 ${lineCount} 行` }}
            </button>
          </div>
        </div>
        <div class="flex shrink-0 items-center justify-between gap-2 border-t border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <span class="truncate text-[10px] text-[#8A8A93] dark:text-[#A9AEB8]">
            {{ activeCommit ? `待回滚版本 ${activeCommit.slice(0, 8)}` : '未选择版本' }}
          </span>
          <button
            :disabled="!activeCommit || restoring"
            class="inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-[11px] font-medium text-white shadow-sm disabled:opacity-40"
            :class="confirmCommit === activeCommit ? 'bg-[#DC2626] hover:bg-[#B91C1C]' : 'bg-[#18181B] hover:bg-[#27272A]'"
            @click="restoreActive"
          >
            <Loader2 v-if="restoring" class="h-3 w-3 animate-spin" />
            <RotateCcw v-else class="h-3 w-3" />
            {{ confirmCommit === activeCommit ? '再次点击确认回滚' : '备份当前并回滚' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
