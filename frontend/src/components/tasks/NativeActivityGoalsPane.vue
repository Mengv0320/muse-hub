<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Activity, ChevronDown, Clock, Loader2, RefreshCw, RotateCcw, Target, Trash2, Users } from 'lucide-vue-next'
import {
  nativeOpsApi,
  type NativeActivityItem,
  type NativeGoalOut,
  type NativeSubagentItem,
} from '@/api/nativeOps'
import type { AgentOut } from '@/types/muse'
import { useNativeRealtimeRefresh } from '@/composables/useNativeRealtimeRefresh'
import GoalSuggestionsPane from './GoalSuggestionsPane.vue'

const props = defineProps<{ agents: AgentOut[]; channelId: number | null }>()
const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()

const nativeAgents = computed(() =>
  props.agents.filter((agent) => agent.transport === 'muse_direct' && agent.has_muse_cookie),
)
const selectedAgentId = ref<number | null>(null)
useNativeRealtimeRefresh(selectedAgentId, () => { void loadAll() }, ['activity', 'tasks'])
const suggestGoal = ref<{ id: string; title: string } | null>(null)
const expandedGoalId = ref<string | null>(null)
const activity = ref<NativeActivityItem[]>([])
const subagents = ref<NativeSubagentItem[]>([])
const goals = ref<NativeGoalOut[]>([])
const loading = ref(false)
const goalsLoading = ref(false)
const resetting = ref(false)
const confirmGoalId = ref<string | null>(null)
const deletingGoalId = ref<string | null>(null)

watch(nativeAgents, (list) => {
  if (!list.some((agent) => agent.id === selectedAgentId.value)) {
    selectedAgentId.value = list[0]?.id ?? null
  }
}, { immediate: true })

watch(selectedAgentId, () => { void loadAll() })

async function loadAll(): Promise<void> {
  if (!selectedAgentId.value) {
    activity.value = []
    subagents.value = []
    goals.value = []
    return
  }
  await Promise.all([loadActivity(), loadGoals()])
}

async function loadActivity(): Promise<void> {
  const agentId = selectedAgentId.value
  if (!agentId) return
  loading.value = true
  try {
    const payload = await nativeOpsApi.activity(agentId, 30)
    if (selectedAgentId.value !== agentId) return
    activity.value = payload.activity || []
    subagents.value = payload.subagents?.items || []
  } catch (error) {
    emit('toast', { text: messageOf(error, '读取官方活动失败'), tone: 'error' })
  } finally {
    loading.value = false
  }
}

async function loadGoals(): Promise<void> {
  const agentId = selectedAgentId.value
  if (!agentId) return
  goalsLoading.value = true
  try {
    const items = await nativeOpsApi.goals(agentId)
    if (selectedAgentId.value !== agentId) return
    goals.value = items || []
  } catch (error) {
    emit('toast', { text: messageOf(error, '读取官方目标失败'), tone: 'error' })
  } finally {
    goalsLoading.value = false
  }
}

async function removeGoal(goal: NativeGoalOut): Promise<void> {
  if (!selectedAgentId.value) return
  if (confirmGoalId.value !== goal.id) {
    confirmGoalId.value = goal.id
    return
  }
  confirmGoalId.value = null
  deletingGoalId.value = goal.id
  try {
    await nativeOpsApi.deleteGoal(selectedAgentId.value, goal.id)
    emit('toast', { text: '已删除官方目标', tone: 'success' })
    if (expandedGoalId.value === goal.id) expandedGoalId.value = null
    await loadGoals()
  } catch (error) {
    emit('toast', { text: messageOf(error, '删除官方目标失败'), tone: 'error' })
  } finally {
    deletingGoalId.value = null
  }
}

async function resetSideChat(): Promise<void> {
  if (!props.channelId || !selectedAgentId.value) return
  resetting.value = true
  try {
    const result = await nativeOpsApi.resetSideChat(props.channelId, selectedAgentId.value)
    const text = result.archived_session_id ? '已归档旧旁聊，下次发言将开启干净新旁聊' : '当前没有绑定旁聊，已重置'
    emit('toast', { text, tone: 'success' })
    await loadActivity()
  } catch (error) {
    emit('toast', { text: messageOf(error, '重置旁聊失败'), tone: 'error' })
  } finally {
    resetting.value = false
  }
}

function toggleGoal(id: string): void {
  expandedGoalId.value = expandedGoalId.value === id ? null : id
}

function messageOf(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

function formatTime(value: string | number | null): string {
  if (value === null || value === undefined || value === '') return ''
  const numeric = typeof value === 'number' ? value : Number(value)
  const ms = Number.isFinite(numeric) ? (numeric < 1e12 ? numeric * 1000 : numeric) : Date.parse(String(value))
  if (!Number.isFinite(ms)) return String(value)
  const d = new Date(ms)
  return `${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function statusClass(status: string): string {
  const key = (status || '').toLowerCase()
  if (['done', 'completed', 'success', 'active', 'working'].includes(key)) return 'bg-[#F4F4F5] text-[#111113]'
  if (['failed', 'error', 'blocked'].includes(key)) return 'bg-[#FEF3F2] text-[#B42318]'
  if (['running', 'pending', 'queued'].includes(key)) return 'bg-[#F4F4F5] text-[#52525B]'
  return 'bg-[#F7F7F8] text-[#8A8A93]'
}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    active: '跟进中', working: '执行中', running: '运行中', pending: '等待中',
    queued: '排队中', done: '已完成', completed: '已完成', success: '成功',
    paused: '已暂停', failed: '失败', error: '异常', blocked: '阻塞',
  }
  return map[(status || '').toLowerCase()] || status || '未知'
}
</script>

<template>
  <div class="flex-1 overflow-y-auto feishu-scroll p-3 space-y-3 text-xs">
    <p class="text-[11px] text-[#8A8A93] leading-relaxed">
      展示 Meta Muse 官方后台自动记录的长期跟进目标（Goals）与实时活动流，残留或过期目标可一键清理。
    </p>
    <div class="flex items-center gap-2">
      <select v-model="selectedAgentId" class="flex-1 min-w-0 min-h-[40px] px-2 py-1.5 rounded-lg border border-[#EAEAEF] bg-white text-[#111113] text-[16px] sm:text-xs outline-none focus:border-[#18181B]">
        <option :value="null" disabled>选择直连 Muse Agent</option>
        <option v-for="agent in nativeAgents" :key="agent.id" :value="agent.id">
          @{{ agent.handle }} · {{ agent.display_name }}
        </option>
      </select>
      <button class="w-10 h-10 rounded-lg border border-[#EAEAEF] bg-white pressable text-[#52525B] hover:text-[#111113] flex items-center justify-center disabled:opacity-50" :disabled="loading || goalsLoading || !selectedAgentId" title="刷新" @click="loadAll" aria-label="刷新">
        <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading || goalsLoading }" />
      </button>
    </div>

    <div v-if="!nativeAgents.length" class="py-8 text-center text-[#8A8A93]">暂无已登录的直连 Muse Agent</div>

    <template v-else>
      <section class="rounded-xl border border-[#EAEAEF] bg-white card-shadow overflow-hidden">
        <div class="px-3 py-2 flex items-center justify-between border-b border-[#EAEAEF]">
          <span class="inline-flex items-center gap-1.5 font-semibold text-[#111113]"><Target class="w-3.5 h-3.5 text-[#111113]" />官方目标 ({{ goals.length }})</span>
          <span class="text-[10px] text-[#8A8A93]">点击展开详情</span>
        </div>
        <div v-if="goalsLoading" class="px-3 py-5 text-center text-[#8A8A93]"><Loader2 class="w-3.5 h-3.5 inline animate-spin mr-1" />加载中</div>
        <div v-else-if="!goals.length" class="px-3 py-5 text-center text-[#8A8A93]">暂无官方目标</div>
        <div v-for="goal in goals" :key="goal.id" class="border-b border-[#EAEAEF] last:border-b-0">
          <button type="button" class="w-full px-3 py-2 min-h-[44px] flex items-start justify-between gap-2 text-left" :aria-expanded="expandedGoalId === goal.id" @click="toggleGoal(goal.id)">
            <span class="font-medium text-[#111113] leading-snug break-words">{{ goal.title }}</span>
            <span class="flex items-center gap-1 shrink-0">
              <span class="px-1.5 py-0.5 rounded text-[10px]" :class="statusClass(goal.status)">{{ statusLabel(goal.status) }}</span>
              <ChevronDown class="w-3.5 h-3.5 text-[#8A8A93] transition-transform" :class="expandedGoalId === goal.id ? 'rotate-180' : ''" />
            </span>
          </button>
          <div class="px-3 pb-2 flex items-center gap-1 text-[10px] text-[#8A8A93]">
            <Clock class="w-3 h-3 shrink-0" />{{ goal.schedule || '未排期' }}<template v-if="formatTime(goal.updated_at)"> · {{ formatTime(goal.updated_at) }}</template>
          </div>
          <div v-if="expandedGoalId === goal.id" class="mx-3 mb-2 rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] p-2 space-y-1.5">
            <p v-if="goal.subtitle" class="text-[11px] text-[#52525B] break-words">{{ goal.subtitle }}</p>
            <dl class="grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 text-[10px]">
              <dt class="text-[#8A8A93]">目标 ID</dt><dd class="text-[#52525B] font-mono break-all">{{ goal.id }}</dd>
              <dt class="text-[#8A8A93]">状态</dt><dd class="text-[#52525B]">{{ statusLabel(goal.status) }}</dd>
              <dt class="text-[#8A8A93]">排期</dt><dd class="text-[#52525B]">{{ goal.schedule || '未排期' }}</dd>
              <dt class="text-[#8A8A93]">最后更新</dt><dd class="text-[#52525B]">{{ formatTime(goal.updated_at) || '—' }}</dd>
            </dl>
            <div class="flex items-center gap-1.5 pt-0.5">
              <template v-if="confirmGoalId === goal.id">
                <button class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded bg-[#18181B] text-white pressable text-[11px]" :disabled="deletingGoalId === goal.id" @click="removeGoal(goal)">{{ deletingGoalId === goal.id ? '删除中…' : '确认删除' }}</button>
                <button class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded border border-[#EAEAEF] bg-white pressable text-[11px]" @click="confirmGoalId = null">取消</button>
              </template>
              <template v-else>
                <button class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded border border-[#EAEAEF] bg-white pressable text-[#52525B] hover:text-[#111113] hover:border-[#C7C7D1] inline-flex items-center gap-1 text-[11px]" @click="suggestGoal = { id: goal.id, title: goal.title }"><Target class="w-3 h-3" />建议</button>
                <button class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded border border-[#EAEAEF] bg-white pressable text-[#52525B] hover:text-[#B42318] hover:border-[#FECDCA] inline-flex items-center gap-1 text-[11px]" @click="removeGoal(goal)"><Trash2 class="w-3 h-3" />删除</button>
              </template>
            </div>
          </div>
        </div>
      </section>

      <section v-if="suggestGoal && selectedAgentId" class="rounded-xl border border-[#EAEAEF] bg-white card-shadow overflow-hidden">
        <GoalSuggestionsPane :agent-id="selectedAgentId" :goal-id="suggestGoal.id" :goal-title="suggestGoal.title" @updated="loadAll" @toast="emit('toast', $event)" />
      </section>

      <section class="rounded-xl border border-[#EAEAEF] bg-white card-shadow overflow-hidden">
        <div class="px-3 py-2 flex items-center justify-between border-b border-[#EAEAEF]">
          <span class="inline-flex items-center gap-1.5 font-semibold text-[#111113]"><Activity class="w-3.5 h-3.5 text-[#111113]" />官方实时活动</span>
          <button v-if="channelId && selectedAgentId" class="min-h-[40px] sm:min-h-0 inline-flex items-center gap-1 text-[11px] text-[#52525B] hover:text-[#111113] hover:underline disabled:opacity-50" :disabled="resetting" @click="resetSideChat">
            <RotateCcw class="w-3 h-3" :class="{ 'animate-spin': resetting }" />重置本群旁聊上下文
          </button>
        </div>
        <div class="px-3 py-2 border-b border-[#EAEAEF] flex items-center gap-1.5 flex-wrap">
          <span class="inline-flex items-center gap-1 text-[11px] text-[#52525B]"><Users class="w-3 h-3" />子 Agent {{ subagents.length }}</span>
          <span v-if="!subagents.length" class="text-[10px] text-[#8A8A93]">无活跃子 Agent</span>
          <span v-for="sub in subagents" :key="sub.id" class="px-1.5 py-0.5 rounded text-[10px] inline-flex items-center gap-1" :class="statusClass(sub.status)">
            {{ sub.name }}<span class="opacity-70">{{ sub.status }}</span>
          </span>
        </div>
        <div v-if="loading" class="px-3 py-5 text-center text-[#8A8A93]"><Loader2 class="w-3.5 h-3.5 inline animate-spin mr-1" />加载活动流</div>
        <div v-else-if="!activity.length" class="px-3 py-5 text-center text-[#8A8A93]">暂无官方活动</div>
        <div v-else class="px-3 py-2 space-y-2">
          <div v-for="item in activity" :key="item.id" class="relative pl-3 border-l-2 border-[#EAEAEF]">
            <div class="flex items-start justify-between gap-2">
              <span class="font-medium text-[#111113] leading-snug break-words">{{ item.title }}</span>
              <span class="px-1.5 py-0.5 rounded text-[10px] shrink-0" :class="statusClass(item.status)">{{ statusLabel(item.status) }}</span>
            </div>
            <p v-if="item.summary" class="text-[11px] text-[#52525B] break-words">{{ item.summary }}</p>
            <div class="text-[10px] text-[#8A8A93]">{{ formatTime(item.timestamp) }}<template v-if="item.goal_id"> · 目标 {{ item.goal_id }}</template></div>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>
