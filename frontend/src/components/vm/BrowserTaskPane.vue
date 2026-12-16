<!-- 远程浏览器任务面板（只读上下文 + 接管/释放入口）。建议挂载：FleetControlDrawer 的 agent 副栏，props: agentId -->
<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-white p-4">
    <header class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <h3 class="text-[13px] font-semibold text-[#111113]">{{ $t('vm.0014') }}</h3>
        <p class="mt-1 text-[12px] text-[#52525B]">{{ summary }}</p>
      </div>
      <div class="flex items-center gap-2">
        <span
          class="rounded-full border px-2 py-1 text-[11px]"
          :class="allowed ? 'border-[#18181B] text-[#111113]' : 'border-[#EAEAEF] text-[#8A8A93]'"
        >
          {{ allowed ? $t('vm.0015') : $t('vm.0016') }}
        </span>
        <button
          type="button"
          class="flex h-10 min-w-10 items-center justify-center rounded-lg border border-[#EAEAEF] text-[#52525B] transition-colors hover:border-[#18181B] hover:text-[#111113] disabled:opacity-40"
          :aria-label="$t('common.7774')"
          :disabled="loading"
          @click="load"
         :title="$t('common.7774')">
          <RefreshCw :size="15" :class="loading ? 'animate-spin' : ''" />
        </button>
      </div>
    </header>

    <p v-if="error" class="mt-3 rounded-lg bg-[#EAEAEF] px-3 py-2 text-[12px] text-[#111113]">{{ error }}</p>
    <p v-else-if="loading && !context" class="mt-3 text-[12px] text-[#8A8A93]">{{ $t('vm.0017') }}</p>
    <div v-else-if="context" class="mt-3 space-y-2">
      <p v-if="!allowed" class="rounded-lg bg-[#EAEAEF] px-3 py-2 text-[11px] text-[#52525B]">{{ $t('vm.0018') }}</p>
      <p v-if="notice" class="rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] text-[#111113]">{{ notice }}</p>
      <p v-if="context.unsupported" class="text-[12px] text-[#8A8A93]">{{ $t('vm.0019') }}</p>
      <p v-else-if="!tasks.length" class="text-[12px] text-[#8A8A93]">{{ $t('vm.0020') }}</p>
      <ul v-else class="space-y-2">
        <li v-for="task in tasks" :key="task.task_id" class="rounded-lg border border-[#EAEAEF] p-3">
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <p class="truncate text-[12px] font-medium text-[#111113]">{{ task.title || task.task_id }}</p>
              <p class="mt-0.5 truncate text-[11px] text-[#52525B]">{{ taskMeta(task) }}</p>
              <p class="mt-0.5 truncate text-[11px] text-[#8A8A93]">{{ snapshotText(task) }}</p>
            </div>
            <div class="flex shrink-0 flex-wrap items-center justify-end gap-2">
              <button
                type="button"
                class="h-10 min-w-10 rounded-lg bg-[#18181B] px-3 text-[12px] text-[#EAEAEF] transition-opacity hover:opacity-90 disabled:opacity-40"
                :aria-label="$t('common.7898')"
                :disabled="busyKey !== ''"
                @click="run(task.task_id, 'takeover')"
              >{{ $t('vm.0021') }}</button>
              <button
                type="button"
                class="h-10 min-w-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] transition-colors hover:border-[#18181B] hover:text-[#111113] disabled:opacity-40"
                :aria-label="$t('common.8023')"
                :disabled="busyKey !== ''"
                @click="run(task.task_id, 'release')"
              >{{ $t('vm.0022') }}</button>
              <button
                type="button"
                class="h-10 min-w-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] transition-colors hover:border-[#18181B] hover:text-[#111113] disabled:opacity-40"
                :aria-label="$t('common.8149')"
                :disabled="busyKey !== ''"
                @click="run(task.task_id, 'stop')"
              >{{ $t('chat.0187') }}</button>
              <button
                type="button"
                class="h-10 min-w-10 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] transition-colors hover:border-[#18181B] hover:text-[#111113] disabled:opacity-40"
                :aria-label="$t('common.8276')"
                :disabled="busyKey !== ''"
                @click="run(task.task_id, 'endAndRelease')"
              >{{ $t('vm.0023') }}</button>
            </div>
          </div>
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { RefreshCw } from 'lucide-vue-next'
import {
  browserEndAndRelease,
  browserRelease,
  browserStop,
  browserTakeover,
  fetchBrowserContext,
  type BrowserContextPayload,
  type BrowserTaskRow,
} from '@/api/subagentsBrowser'

type BrowserTaskAction = 'takeover' | 'release' | 'stop' | 'endAndRelease'

const ACTION_NOTICES: Record<BrowserTaskAction, string> = {
  takeover: i18nText("vm.0001"),
  release: i18nText("vm.0002"),
  stop: i18nText("vm.0003"),
  endAndRelease: i18nText("vm.0004"),
}

const props = defineProps<{ agentId: number }>()

const context = ref<BrowserContextPayload | null>(null)
const loading = ref(false)
const error = ref('')
const notice = ref('')
const busyKey = ref('')
let requestSeq = 0
let runSeq = 0

const tasks = computed<BrowserTaskRow[]>(() => context.value?.tasks ?? [])
const allowed = computed(() => context.value?.debug_access?.allowed === true)

const summary = computed(() => {
  if (error.value) return i18nText("agents.0127")
  if (!context.value) return loading.value ? i18nText("agents.0231") : i18nText("vm.0005")
  if (context.value.unsupported) return i18nText("vm.0006")
  return i18nText("vm.0007", { 0: context.value.active_count })
})

async function load(): Promise<void> {
  const current = ++requestSeq
  loading.value = true
  error.value = ''
  try {
    const payload = await fetchBrowserContext(props.agentId)
    if (current !== requestSeq) return
    context.value = payload
  } catch (err) {
    if (current !== requestSeq) return
    context.value = null
    error.value = err instanceof Error ? err.message : i18nText("vm.0008")
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

async function run(taskId: string, kind: BrowserTaskAction): Promise<void> {
  if (kind === 'stop' || kind === 'endAndRelease') {
    const prompt = kind === 'stop' ? i18nText("vm.0009") : i18nText("vm.0010")
    if (!await confirmDialog(prompt)) return
  }
  const agentId = props.agentId
  const seq = ++runSeq
  busyKey.value = `${kind}:${taskId}`
  notice.value = ''
  try {
    if (kind === 'takeover') await browserTakeover(agentId, taskId)
    else if (kind === 'release') await browserRelease(agentId, taskId)
    else if (kind === 'stop') await browserStop(agentId, taskId, true)
    else await browserEndAndRelease(agentId, taskId, true)
    if (seq !== runSeq || props.agentId !== agentId) return
    notice.value = ACTION_NOTICES[kind]
    await load()
  } catch (err) {
    if (seq !== runSeq || props.agentId !== agentId) return
    notice.value = err instanceof Error ? err.message : i18nText("agents.0008")
  } finally {
    if (seq === runSeq && props.agentId === agentId) busyKey.value = ''
  }
}

function taskMeta(task: BrowserTaskRow): string {
  const owner = task.control_owner || task.owner_kind || ''
  return [task.task_id, task.status || 'unknown', i18nText("vm.0011", { 0: task.step_count ?? 0 }), owner].filter(Boolean).join(' · ')
}

function snapshotText(task: BrowserTaskRow): string {
  const label = task.activity_title || task.latest_tab?.title || task.current_site?.page_title || ''
  const action = task.activity_action_id || task.latest_action_id || ''
  if (!label) return i18nText("vm.0012")
  return i18nText("vm.0013", { 0: label, "1": action ? ` (${action})` : '' })
}

watch(() => props.agentId, () => {
  requestSeq += 1
  runSeq += 1
  context.value = null
  notice.value = ''
  busyKey.value = ''
  error.value = ''
  void load()
})
onMounted(() => void load())
</script>
