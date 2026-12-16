<!-- 挂载点：NativeActivityGoalsPane 同级的「目标建议」面板（tasks 视图右侧）；props: { agentId: number; goalId: string; goalTitle?: string }；emits: (updated), (toast: { text, tone }) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Check, ChevronDown, History, Loader2, Pause, PencilLine, Play, RefreshCw, Target, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { spacesIdeasApi, type GoalSnapshot, type SuggestionDecision } from '@/api/spacesIdeas'

const props = defineProps<{ agentId: number; goalId: string; goalTitle?: string }>()
const emit = defineEmits<{
  (e: 'updated'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const goal = ref<GoalSnapshot | null>(null)
const actions = ref<Array<Record<string, unknown>>>([])
const loading = ref(false)
const busy = ref('')
const error = ref('')
const titleDraft = ref('')
const editing = ref(false)
const expandedSuggestionId = ref<string | null>(null)
const decidedIds = ref<Record<string, SuggestionDecision>>({})
const pendingIds = ref<Record<string, boolean>>({})

const goalBody = computed<Record<string, unknown>>(() => goal.value?.goal ?? {})
const title = computed(() => {
  const raw = goalBody.value.title
  return typeof raw === 'string' && raw.trim() ? raw : props.goalTitle || props.goalId
})
const paused = computed(() => goalBody.value.paused === true || goalBody.value.status === 'paused')
const suggestions = computed<Array<Record<string, unknown>>>(() => {
  const raw = goalBody.value.suggestions
  const rows = Array.isArray(raw) ? raw.filter((row) => row && typeof row === 'object') : []
  return rows.filter((row) => !decidedIds.value[suggestionId(row)])
})

function suggestionId(row: Record<string, unknown>): string {
  return String(row.id ?? row.suggestion_id ?? row.suggestionId ?? '')
}

function suggestionText(row: Record<string, unknown>): string {
  return String(row.text ?? row.title ?? row.summary ?? row.description ?? i18nText("tasks.0202"))
}

function suggestionDetails(row: Record<string, unknown>): Array<[string, string]> {
  const skip = new Set(['text', 'title', 'summary', 'description', 'id', 'suggestion_id', 'suggestionId'])
  return Object.entries(row)
    .filter(([key, value]) => !skip.has(key) && ['string', 'number', 'boolean'].includes(typeof value))
    .slice(0, 6)
    .map(([key, value]) => [key, String(value)] as [string, string])
}

function toggleSuggestion(row: Record<string, unknown>): void {
  const id = suggestionId(row)
  expandedSuggestionId.value = expandedSuggestionId.value === id ? null : id
}

function actionTitle(row: Record<string, unknown>): string {
  return String(row.title ?? row.action ?? row.name ?? row.kind ?? i18nText("tasks.0203"))
}

function actionMeta(row: Record<string, unknown>): string {
  const parts = [row.summary ?? row.status, row.timestamp ?? row.created_at ?? row.at]
  return parts.filter((part) => part !== null && part !== undefined && part !== '').join(' · ')
}

function fail(message: string): void {
  error.value = message
  emit('toast', { text: message, tone: 'error' })
}

async function load(): Promise<void> {
  if (!props.agentId || !props.goalId || loading.value) return
  loading.value = true
  error.value = ''
  try {
    const [snapshot, stream] = await Promise.all([
      spacesIdeasApi.goal(props.agentId, props.goalId),
      spacesIdeasApi.goalActions(props.agentId, props.goalId),
    ])
    goal.value = snapshot
    actions.value = stream.items
    titleDraft.value = title.value
    decidedIds.value = {}
  } catch (err) {
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0204"))
  } finally {
    loading.value = false
  }
}

async function patchGoal(body: Record<string, unknown>, key: string): Promise<boolean> {
  if (busy.value) return false
  busy.value = key
  try {
    goal.value = await spacesIdeasApi.updateGoal(props.agentId, props.goalId, body)
    emit('updated')
    return true
  } catch (err) {
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0205"))
    return false
  } finally {
    busy.value = ''
  }
}

async function saveTitle(): Promise<void> {
  const next = titleDraft.value.trim()
  if (!next) {
    fail(i18nText("tasks.0206"))
    return
  }
  if (await patchGoal({ title: next }, 'title')) {
    editing.value = false
    emit('toast', { text: i18nText("tasks.0207"), tone: 'success' })
    await load()
  }
}

async function togglePause(): Promise<void> {
  if (await patchGoal({ paused: !paused.value }, 'pause')) {
    emit('toast', { text: paused.value ? i18nText("tasks.0208") : i18nText("tasks.0209"), tone: 'success' })
    await load()
  }
}

async function decide(row: Record<string, unknown>, decision: SuggestionDecision): Promise<void> {
  const id = suggestionId(row)
  if (!id || pendingIds.value[id]) return
  decidedIds.value = { ...decidedIds.value, [id]: decision }
  pendingIds.value = { ...pendingIds.value, [id]: true }
  emit('toast', { text: decision === 'accept' ? i18nText("tasks.0210") : i18nText("tasks.0211"), tone: 'info' })
  try {
    await spacesIdeasApi.decideSuggestion(props.agentId, props.goalId, id, decision)
    emit('toast', { text: decision === 'accept' ? i18nText("tasks.0212") : i18nText("tasks.0213"), tone: 'success' })
    emit('updated')
    await load()
  } catch (err) {
    const nextDecided = { ...decidedIds.value }
    delete nextDecided[id]
    decidedIds.value = nextDecided
    fail(err instanceof ApiError ? err.message : i18nText("tasks.0214"))
  } finally {
    const nextPending = { ...pendingIds.value }
    delete nextPending[id]
    pendingIds.value = nextPending
  }
}

watch(
  () => [props.agentId, props.goalId],
  () => {
    goal.value = null
    actions.value = []
    editing.value = false
    expandedSuggestionId.value = null
    decidedIds.value = {}
    void load()
  },
  { immediate: true },
)
</script>

<template>
  <section class="flex h-full flex-col gap-2 rounded-xl border border-[#EAEAEF] bg-white p-3">
    <header class="flex items-start gap-2">
      <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#111113]"><Target class="h-4 w-4" /></div>
      <div class="min-w-0 flex-1">
        <p v-if="!editing" class="truncate text-[13px] font-semibold text-[#111113]">{{ title }}</p>
        <input v-else v-model="titleDraft" class="min-h-[40px] w-full rounded-lg border border-[#18181B] px-2 text-[16px] text-[#111113] outline-none sm:text-xs" @keyup.enter="saveTitle" />
        <p class="text-[11px] text-[#8A8A93]">{{ paused ? $t('tasks.0126') : $t('tasks.0057') }} · {{ suggestions.length }}{{ $t('tasks.0215') }}</p>
      </div>
      <button :title="$t('agents.0162')" class="pressable flex h-10 w-10 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#52525B] hover:bg-[#EAEAEF]" :disabled="loading" @click="load" :aria-label="$t('agents.0162')">
        <Loader2 v-if="loading" class="h-4 w-4 animate-spin" /><RefreshCw v-else class="h-4 w-4" />
      </button>
    </header>

    <div class="flex flex-wrap gap-1.5">
      <button v-if="!editing" class="pressable flex min-h-[40px] items-center gap-1 rounded-lg bg-[#F4F4F5] px-2.5 text-xs text-[#52525B] hover:bg-[#EAEAEF]" @click="editing = true; titleDraft = title"><PencilLine class="h-3.5 w-3.5" />{{ $t('tasks.0216') }}</button>
      <button v-else class="pressable flex min-h-[40px] items-center gap-1 rounded-lg bg-[#18181B] px-2.5 text-xs font-medium text-white hover:bg-[#27272A] disabled:opacity-50" :disabled="busy === 'title'" @click="saveTitle"><Check class="h-3.5 w-3.5" />{{ $t('agents.0178') }}</button>
      <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg px-2.5 text-xs font-medium disabled:opacity-50" :class="paused ? 'bg-[#18181B] text-white' : 'bg-[#F4F4F5] text-[#52525B] hover:bg-[#EAEAEF]'" :disabled="busy === 'pause'" @click="togglePause">
        <Loader2 v-if="busy === 'pause'" class="h-3.5 w-3.5 animate-spin" /><Play v-else-if="paused" class="h-3.5 w-3.5" /><Pause v-else class="h-3.5 w-3.5" />{{ paused ? $t('tasks.0217') : $t('tasks.0218') }}
      </button>
    </div>

    <p v-if="error" class="text-[11px] text-[#B42318]">{{ error }}</p>

    <div class="min-h-0 flex-1 space-y-1.5 overflow-y-auto">
      <p v-if="!suggestions.length" class="rounded-lg bg-[#F7F7F8] p-3 text-center text-[11px] text-[#8A8A93]">{{ $t('tasks.0219') }}</p>
      <article v-for="row in suggestions" :key="suggestionId(row)" class="rounded-lg border border-[#EAEAEF] p-2">
        <div class="flex items-start justify-between gap-1.5">
          <p class="text-[12px] text-[#111113] break-words" :class="expandedSuggestionId === suggestionId(row) ? '' : 'line-clamp-2'">{{ suggestionText(row) }}</p>
          <button class="w-8 h-8 shrink-0 flex items-center justify-center rounded text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5]" :aria-expanded="expandedSuggestionId === suggestionId(row)" :aria-label="expandedSuggestionId === suggestionId(row) ? $t('tasks.0220') : $t('tasks.0221')" @click="toggleSuggestion(row)" :title="expandedSuggestionId === suggestionId(row) ? $t('tasks.0220') : $t('tasks.0221')">
            <ChevronDown class="w-3.5 h-3.5 transition-transform" :class="expandedSuggestionId === suggestionId(row) ? 'rotate-180' : ''" />
          </button>
        </div>
        <div v-if="expandedSuggestionId === suggestionId(row)" class="mt-1.5 rounded-md border border-[#EAEAEF] bg-[#F7F7F8] p-2 space-y-0.5">
          <p class="text-[11px] text-[#52525B] break-words whitespace-pre-wrap">{{ suggestionText(row) }}</p>
          <dl v-if="suggestionDetails(row).length" class="grid grid-cols-[auto_1fr] gap-x-2 text-[10px]">
            <template v-for="[key, value] in suggestionDetails(row)" :key="key"><dt class="text-[#8A8A93]">{{ key }}</dt><dd class="text-[#52525B] break-all">{{ value }}</dd></template>
          </dl>
          <p v-if="!suggestionDetails(row).length" class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0222') }}{{ suggestionId(row) }}</p>
        </div>
        <div class="mt-1.5 flex items-center gap-1.5">
          <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg bg-[#18181B] px-2.5 text-[11px] font-medium text-white hover:bg-[#27272A] disabled:opacity-50" :disabled="!!pendingIds[suggestionId(row)]" @click="decide(row, 'accept')"><Check class="h-3.5 w-3.5" />{{ $t('tasks.0223') }}</button>
          <button class="pressable flex min-h-[40px] items-center gap-1 rounded-lg bg-[#F4F4F5] px-2.5 text-[11px] text-[#52525B] hover:bg-[#EAEAEF] disabled:opacity-50" :disabled="!!pendingIds[suggestionId(row)]" @click="decide(row, 'dismiss')"><X class="h-3.5 w-3.5" />{{ $t('tasks.0224') }}</button>
        </div>
      </article>
    </div>

    <div class="border-t border-[#EAEAEF] pt-2">
      <p class="mb-1 flex items-center gap-1 text-[11px] font-medium text-[#52525B]"><History class="h-3.5 w-3.5" />{{ $t('tasks.0225') }}</p>
      <p v-if="!actions.length" class="text-[11px] text-[#8A8A93]">{{ $t('tasks.0226') }}</p>
      <ul v-else class="max-h-32 space-y-1 overflow-y-auto">
        <li v-for="(row, index) in actions" :key="index" class="truncate text-[11px] text-[#52525B]">{{ actionTitle(row) }}<span v-if="actionMeta(row)" class="text-[#8A8A93]"> · {{ actionMeta(row) }}</span></li>
      </ul>
    </div>
  </section>
</template>
