<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { ChevronDown, X } from 'lucide-vue-next'
import { taskApi } from '@/api/tasks'
import { ApiError } from '@/api/client'
import DispatchPreviewPanel from './DispatchPreviewPanel.vue'
import type { AgentOut, ChannelOut, DispatchPreviewOut, TaskOut } from '@/types/muse'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { formatAgentOption, sortAgentsForAssignment } from '@/utils/chatComposer'

const props = defineProps<{
  open: boolean
  channel: ChannelOut | null
  agents: AgentOut[]
  initialDraft?: { title?: string; instruction?: string; assigneeId?: number | null } | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'created', msg: string): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

type TaskTemplate = { label: string; title: string; instruction: string }
const templates = computed<Array<TaskTemplate>>(() => [
  { label: i18nText("tasks.0048"), title: i18nText("tasks.0144"), instruction: i18nText("tasks.0145") },
  { label: i18nText("tasks.0146"), title: i18nText("tasks.0147"), instruction: i18nText("tasks.0148") },
  { label: i18nText("agents.0256"), title: i18nText("tasks.0149"), instruction: i18nText("tasks.0150") },
  { label: i18nText("tasks.0151"), title: i18nText("tasks.0152"), instruction: i18nText("tasks.0153") },
])
const priorityOptions = computed<Array<{ value: 'low' | 'normal' | 'high' | 'urgent'; label: string }>>(() => [
  { value: 'low', label: i18nText("agents.0610") }, { value: 'normal', label: i18nText("tasks.0154") }, { value: 'high', label: i18nText("agents.0614") }, { value: 'urgent', label: i18nText("common.0009") },
])

const title = ref(''), instruction = ref(''), assigneeId = ref(''), autoAssigneeId = ref('')
const priority = ref<'low' | 'normal' | 'high' | 'urgent'>('normal')
const tagInput = ref(''), expectedOutput = ref(''), acceptanceText = ref(''), idempotencyKey = ref('')
const contractOpen = ref(false), dependsOnTaskId = ref(''), reviewMode = ref<'auto' | 'human'>('auto')
const dependencyOptions = ref<TaskOut[]>([]), dependencyLoading = ref(false), loading = ref(false)
const previewLoading = ref(false), preview = ref<DispatchPreviewOut | null>(null), errorMsg = ref('')
let previewSeq = 0

const requiredTags = computed(() =>
  tagInput.value.split(/[,，\s]+/).map((tag) => tag.trim()).filter(Boolean),
)
const acceptanceItems = computed(() =>
  acceptanceText.value.split('\n').map((item) => item.trim()).filter(Boolean),
)
const suggestedTags = computed(() => {
  const tags = props.agents.flatMap((agent) => [...agent.capabilities, agent.role])
  return [...new Set(tags.map((tag) => tag.trim()).filter(Boolean))].slice(0, 14)
})
const sortedAgents = computed(() => sortAgentsForAssignment(props.agents))
function toggleTag(tag: string) {
  const tags = requiredTags.value
  tagInput.value = tags.includes(tag) ? tags.filter((item) => item !== tag).join(', ') : [...tags, tag].join(', ')
}
function applyTemplate(tpl: TaskTemplate) {
  title.value = tpl.title
  instruction.value = tpl.instruction
  if (!acceptanceText.value) acceptanceText.value = i18nText("tasks.0155")
}
function removeAcceptanceItem(index: number) {
  acceptanceText.value = acceptanceItems.value.filter((_, i) => i !== index).join('\n')
}
function newIdempotencyKey() {
  const random = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`
  return `task-${random}`.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 128)
}
function markManualAssignee() { autoAssigneeId.value = '' }
function chooseCandidate(agentId: number) {
  assigneeId.value = String(agentId)
  autoAssigneeId.value = ''
}
function applyDraft() {
  const draft = props.initialDraft
  title.value = draft?.title || ''
  instruction.value = draft?.instruction || ''
  if (draft?.assigneeId) {
    assigneeId.value = String(draft.assigneeId)
    autoAssigneeId.value = ''
  } else {
    assigneeId.value = props.channel?.channel_type === 'dm' && props.channel.dm_agent_id ? String(props.channel.dm_agent_id) : ''
  }
}
async function loadDependencyOptions() {
  if (!props.channel) { dependencyOptions.value = []; return }
  dependencyLoading.value = true
  try {
    const page = await taskApi.list(props.channel.id, 1, 100)
    dependencyOptions.value = page.items.filter((task) => !['done', 'cancelled', 'failed'].includes(task.status))
  } catch {
    dependencyOptions.value = []
  } finally {
    dependencyLoading.value = false
  }
}
watch(tagInput, () => {
  previewSeq += 1
  preview.value = null
  previewLoading.value = false
  if (assigneeId.value && assigneeId.value === autoAssigneeId.value) {
    assigneeId.value = ''
    autoAssigneeId.value = ''
  }
})
async function loadPreview(autoSelect = true) {
  if (!props.channel) return
  const requestId = ++previewSeq
  previewLoading.value = true
  errorMsg.value = ''
  try {
    const result = await taskApi.dispatchPreview({ channel_id: props.channel.id, required_tags: requiredTags.value })
    if (requestId !== previewSeq) return
    preview.value = result
    if (autoSelect && result.recommended_agent_id && !assigneeId.value) {
      assigneeId.value = String(result.recommended_agent_id)
      autoAssigneeId.value = assigneeId.value
    } else if (!result.recommended_agent_id && assigneeId.value === autoAssigneeId.value) {
      assigneeId.value = ''
      autoAssigneeId.value = ''
    }
  } catch (err) {
    if (requestId === previewSeq && autoSelect) errorMsg.value = err instanceof ApiError ? err.message : i18nText("tasks.0156")
  } finally {
    if (requestId === previewSeq) previewLoading.value = false
  }
}
watch(
  () => props.open,
  () => {
    applyDraft()
    previewSeq += 1
    previewLoading.value = false
    autoAssigneeId.value = ''
    dependsOnTaskId.value = ''
    reviewMode.value = 'auto'
    dependencyOptions.value = []
    priority.value = 'normal'
    tagInput.value = ''
    expectedOutput.value = ''
    acceptanceText.value = ''
    idempotencyKey.value = newIdempotencyKey()
    contractOpen.value = typeof window !== 'undefined' && window.innerWidth >= 640
    preview.value = null
    errorMsg.value = ''
    if (props.open) {
      void loadDependencyOptions()
      if (props.channel?.channel_type === 'group') void loadPreview(false)
    }
  },
  { immediate: true },
)
async function submit() {
  if (!props.channel || loading.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    const t = await taskApi.create({
      channel_id: props.channel.id,
      title: title.value.trim(),
      instruction: instruction.value.trim(),
      expected_output: expectedOutput.value.trim() || null,
      acceptance_criteria: acceptanceItems.value,
      idempotency_key: idempotencyKey.value,
      assignee_agent_id: assigneeId.value ? Number(assigneeId.value) : null,
      depends_on_task_id: dependsOnTaskId.value ? Number(dependsOnTaskId.value) : null,
      review_mode: reviewMode.value,
      priority: priority.value,
      required_tags: requiredTags.value,
    })
    const noExecutor = !assigneeId.value && (t.agent_runs?.length ?? 0) === 0
    emit('created', noExecutor
      ? i18nText("tasks.0157", { 0: t.id })
      : i18nText("tasks.0158", { 0: t.id, "1": t.title }))
    emit('close')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("tasks.0159")
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 bg-black/40 backdrop-blur-[2px] flex items-end sm:items-center justify-center p-0 sm:p-4 z-50 animate-fade" role="dialog" aria-modal="true" :aria-label="$t('common.0075')">
    <div class="w-full max-w-lg max-h-[92dvh] sm:max-h-[88vh] rounded-t-2xl sm:rounded-2xl bg-white shadow-2xl border border-[#EAEAEF] overflow-hidden animate-popover flex flex-col">
      <div class="px-5 py-3.5 border-b border-[#EAEAEF] flex items-center justify-between shrink-0">
        <h2 class="text-[15px] font-semibold text-[#111113] truncate">{{ $t('tasks.0160') }}{{ channel?.name }}</h2>
        <button type="button" :title="$t('vm.0037')" class="w-10 h-10 sm:w-9 sm:h-9 rounded-lg pressable text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center shrink-0" @click="emit('close')" :aria-label="$t('vm.0037')">
          <X class="w-4 h-4" />
        </button>
      </div>

      <form class="flex-1 min-h-0 flex flex-col" @submit.prevent="submit">
        <div class="flex-1 min-h-0 overflow-y-auto feishu-scroll p-5 space-y-3 text-xs">
          <div v-if="!title && !instruction" class="space-y-1">
            <p class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0161') }}</p>
            <div class="flex flex-wrap gap-1.5">
              <button v-for="tpl in templates" :key="tpl.label" type="button" class="min-h-[40px] sm:min-h-0 px-2.5 py-1 rounded-full border border-[#EAEAEF] bg-white text-[11px] text-[#52525B] pressable hover:border-[#C7C7D1] hover:text-[#111113]" @click="applyTemplate(tpl)">{{ tpl.label }}</button>
            </div>
          </div>

          <div class="space-y-1">
            <label for="task-title" class="text-[#52525B] font-medium">{{ $t('tasks.0162') }}</label>
            <input id="task-title" v-model="title" required :placeholder="$t('tasks.0397')" class="w-full h-10 px-3 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#18181B] text-[16px] sm:text-xs" />
          </div>

          <div class="space-y-1">
            <label for="task-instruction" class="text-[#52525B] font-medium">{{ $t('tasks.0163') }}</label>
            <textarea id="task-instruction" v-model="instruction" required rows="3" :placeholder="$t('tasks.0398')" class="w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#18181B] resize-none text-[16px] sm:text-xs" />
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1">
              <label for="task-assignee" class="text-[#52525B] font-medium">{{ $t('tasks.0164') }}</label>
              <select id="task-assignee" v-model="assigneeId" class="w-full h-10 px-3 rounded-md border border-[#EAEAEF] bg-white text-[16px] sm:text-xs" @change="markManualAssignee">
                <option value="">{{ $t('tasks.0165') }}</option>
                <option v-for="a in sortedAgents" :key="a.id" :value="String(a.id)">{{ formatAgentOption(a) }}</option>
              </select>
            </div>
            <div class="space-y-1">
              <span class="text-[#52525B] font-medium">{{ $t('tasks.0166') }}</span>
              <div class="flex items-center gap-1" role="group" :aria-label="$t('common.7169')">
                <button v-for="opt in priorityOptions" :key="opt.value" type="button" :aria-pressed="priority === opt.value" class="flex-1 min-h-[40px] rounded-md border text-[11px] pressable" :class="priority === opt.value ? 'border-[#18181B] bg-[#18181B] text-white' : 'border-[#EAEAEF] bg-white text-[#52525B] hover:border-[#C7C7D1]'" @click="priority = opt.value">{{ opt.label }}</button>
              </div>
            </div>
          </div>

          <DispatchPreviewPanel :preview="preview" :loading="previewLoading" :selected-id="assigneeId" @preview="loadPreview" @choose="chooseCandidate" />

          <div class="rounded-xl border border-[#EAEAEF] bg-[#F7F7F8] overflow-hidden">
            <button type="button" class="w-full min-h-[40px] px-3 py-2.5 flex items-center justify-between text-left" :aria-expanded="contractOpen" @click="contractOpen = !contractOpen">
              <span class="font-medium text-[#52525B]">{{ $t('tasks.0167') }}</span>
              <ChevronDown class="w-4 h-4 text-[#8A8A93] transition-transform" :class="contractOpen ? 'rotate-180' : ''" />
            </button>
            <div v-show="contractOpen" class="px-3 pb-3 pt-3 border-t border-[#EAEAEF] space-y-2">
              <div class="space-y-1">
                <label for="task-output" class="text-[#52525B] font-medium">{{ $t('tasks.0168') }}</label>
                <textarea id="task-output" v-model="expectedOutput" rows="2" :placeholder="$t('tasks.0399')" class="w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#18181B] resize-none text-[16px] sm:text-xs" />
              </div>
              <div class="space-y-1">
                <label for="task-acceptance" class="text-[#52525B] font-medium">{{ $t('tasks.0169') }}<span class="text-[10px] font-normal text-[#8A8A93]">{{ $t('tasks.0170') }}</span></label>
                <textarea id="task-acceptance" v-model="acceptanceText" rows="2" :placeholder="$t('tasks.0400')" class="w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#18181B] resize-none text-[16px] sm:text-xs" />
                <div v-if="acceptanceItems.length" class="rounded-lg border border-[#EAEAEF] bg-white px-2.5 py-2 space-y-1">
                  <div class="flex items-center justify-between text-[10px] text-[#8A8A93]"><span>{{ $t('tasks.0171') }}</span><span class="tabular-nums">{{ acceptanceItems.length }}{{ $t('agents.0428') }}</span></div>
                  <div v-for="(item, index) in acceptanceItems" :key="index" class="flex items-start gap-1.5 text-[11px] text-[#52525B]">
                    <span class="mt-0.5 w-4 h-4 rounded border border-[#EAEAEF] text-[9px] flex items-center justify-center shrink-0 tabular-nums">{{ index + 1 }}</span>
                    <span class="flex-1 break-words">{{ item }}</span>
                    <button type="button" class="min-h-[40px] sm:min-h-0 inline-flex items-center text-[10px] text-[#8A8A93] hover:text-[#111113] shrink-0" :aria-label="$t('tasks.0172', { 0: index + 1 })" @click="removeAcceptanceItem(index)">{{ $t('agents.0270') }}</button>
                  </div>
                </div>
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div class="space-y-1">
                  <label for="task-dependency" class="text-[#52525B] font-medium">{{ $t('tasks.0173') }}</label>
                  <select id="task-dependency" v-model="dependsOnTaskId" :disabled="dependencyLoading" class="w-full h-10 px-3 rounded-md border border-[#EAEAEF] bg-white text-[16px] sm:text-xs disabled:opacity-50">
                    <option value="">{{ $t('tasks.0174') }}</option>
                    <option v-for="task in dependencyOptions" :key="task.id" :value="String(task.id)">#{{ task.id }} {{ task.title }}</option>
                  </select>
                </div>
                <div class="space-y-1">
                  <label for="task-review-mode" class="text-[#52525B] font-medium">{{ $t('tasks.0175') }}</label>
                  <select id="task-review-mode" v-model="reviewMode" class="w-full h-10 px-3 rounded-md border border-[#EAEAEF] bg-white text-[16px] sm:text-xs">
                    <option value="auto">{{ $t('tasks.0176') }}</option>
                    <option value="human">{{ $t('tasks.0177') }}</option>
                  </select>
                </div>
              </div>
              <p v-if="dependsOnTaskId" class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0178') }}</p>
              <div class="space-y-1.5">
                <label for="task-tags" class="text-[#52525B] font-medium">{{ $t('tasks.0179') }}</label>
                <input id="task-tags" v-model="tagInput" :placeholder="$t('tasks.0401')" class="w-full h-10 px-3 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#18181B] text-[16px] sm:text-xs" />
                <div v-if="suggestedTags.length" class="flex flex-wrap gap-1.5 pt-0.5">
                  <button v-for="tag in suggestedTags" :key="tag" type="button" class="min-h-[40px] sm:min-h-0 inline-flex items-center px-2 py-1 rounded-full border text-[10px] pressable" :class="requiredTags.includes(tag) ? 'border-[#18181B] bg-[#18181B] text-white' : 'border-[#EAEAEF] bg-white text-[#52525B] hover:border-[#C7C7D1]'" @click="toggleTag(tag)">{{ tag }}</button>
                </div>
              </div>
            </div>
          </div>

          <p v-if="errorMsg" role="alert" class="text-[#B42318] bg-[#FEF3F2] border border-[#FECDCA] px-3 py-2 rounded-md">{{ errorMsg }}</p>
        </div>

        <div class="shrink-0 px-5 py-3 pb-[max(12px,env(safe-area-inset-bottom))] sm:pb-3 border-t border-[#EAEAEF] bg-white flex justify-end gap-2">
          <button type="button" class="h-10 px-4 rounded-md border border-[#EAEAEF] text-[#52525B] hover:bg-[#F4F4F5]" @click="emit('close')">{{ $t('agents.0048') }}</button>
          <button type="submit" :disabled="loading" class="h-10 px-4 rounded-md bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium">{{ loading ? $t('tasks.0180') : $t('tasks.0181') }}</button>
        </div>
      </form>
    </div>
  </div>
</template>
