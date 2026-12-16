<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { AlarmClock, ChevronDown, Loader2, Plus, Play, Pause, Trash2, Zap } from 'lucide-vue-next'
import { scheduledJobApi } from '@/api/scheduled-jobs'
import { taskApi } from '@/api/tasks'
import { ApiError } from '@/api/client'
import { describeJobSchedule, formatDateTime } from './cronReadable'
import type { AgentOut, ChannelOut, ScheduledJobOut } from '@/types/muse'

const props = defineProps<{ channelId: number | null; agents: AgentOut[]; channels: ChannelOut[] }>()
const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()

const jobs = ref<ScheduledJobOut[]>([])
const loading = ref(false)
const formOpen = ref(false)
const creating = ref(false)
const busyJob = ref<{ id: number; action: 'toggle' | 'run' | 'remove' } | null>(null)
const expandedErrorId = ref<number | null>(null)
const title = ref('')
const prompt = ref('')
const targetAgentId = ref<number | ''>('')
const scheduleType = ref<'once' | 'interval' | 'daily'>('once')
const delaySeconds = ref(60)
const intervalSeconds = ref(300)
const dailyTime = ref('09:00')
const destinationType = ref<'main' | 'dm' | 'group'>('main')
const destinationChannelId = ref<number | ''>('')
const groupChannels = computed(() => {
  const agentId = Number(targetAgentId.value) || 0
  return props.channels.filter((c) => c.channel_type === 'group' && (!agentId || c.members.some((m) => m.agent_id === agentId)))
})

async function loadJobs() {
  if (!props.channelId) { jobs.value = []; return }
  loading.value = true
  try {
    const res = await scheduledJobApi.list(props.channelId)
    jobs.value = res.items || []
  } catch {
    jobs.value = []
  } finally {
    loading.value = false
  }
}

async function chooseQuotaAgent() {
  if (!props.channelId) return
  try {
    const preview = await taskApi.dispatchPreview({ channel_id: props.channelId, required_tags: [] })
    if (!preview.recommended_agent_id) {
      emit('toast', { text: '当前没有满足在线与额度条件的成员', tone: 'info' })
      return
    }
    targetAgentId.value = preview.recommended_agent_id
    const best = preview.candidates.find((c) => c.agent_id === preview.recommended_agent_id)
    emit('toast', { text: `已选择 @${best?.handle || preview.recommended_agent_id}：${best?.reasons?.[0] || '额度与负载最优'}`, tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '智能选择失败', tone: 'error' })
  }
}

async function createJob() {
  if (!props.channelId || creating.value || !title.value.trim() || !prompt.value.trim()) return
  if (destinationType.value === 'dm' && !targetAgentId.value) {
    emit('toast', { text: '私聊目的地需要先选择目标 Agent', tone: 'error' }); return
  }
  if (destinationType.value === 'group' && !destinationChannelId.value) {
    emit('toast', { text: '请选择要发送的群聊', tone: 'error' }); return
  }
  const body: Record<string, unknown> = {
    channel_id: props.channelId,
    target_agent_id: targetAgentId.value || null,
    destination_type: destinationType.value,
    title: title.value.trim(),
    prompt: prompt.value.trim(),
    schedule_type: scheduleType.value,
    timezone: 'Asia/Shanghai',
  }
  if (destinationType.value === 'group') body.destination_channel_id = Number(destinationChannelId.value)
  if (scheduleType.value === 'once') body.delay_seconds = Math.max(0, Number(delaySeconds.value) || 0)
  else if (scheduleType.value === 'interval') body.interval_seconds = Math.max(10, Number(intervalSeconds.value) || 60)
  else body.daily_time = dailyTime.value.trim()
  creating.value = true
  try {
    const created = await scheduledJobApi.create(body)
    jobs.value = [created, ...jobs.value]
    title.value = ''; prompt.value = ''; formOpen.value = false
    destinationType.value = 'main'; destinationChannelId.value = ''
    emit('toast', { text: '已创建站内秒级定时任务', tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '创建定时任务失败', tone: 'error' })
  } finally {
    creating.value = false
  }
}

function patchJob(id: number, updated: ScheduledJobOut) {
  const index = jobs.value.findIndex((item) => item.id === id)
  if (index >= 0) jobs.value[index] = updated
}

async function toggleEnabled(job: ScheduledJobOut) {
  if (busyJob.value) return
  busyJob.value = { id: job.id, action: 'toggle' }
  try {
    const updated = await scheduledJobApi.update(job.id, { enabled: !job.enabled })
    patchJob(job.id, updated)
    emit('toast', { text: updated.enabled ? `已启用「${updated.title}」` : `已暂停「${updated.title}」`, tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '切换失败', tone: 'error' })
  } finally {
    busyJob.value = null
  }
}

async function runNow(job: ScheduledJobOut) {
  if (busyJob.value) return
  busyJob.value = { id: job.id, action: 'run' }
  try {
    const updated = await scheduledJobApi.runNow(job.id)
    patchJob(job.id, updated)
    emit('toast', { text: `已立即触发「${job.title}」`, tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '执行失败', tone: 'error' })
  } finally {
    busyJob.value = null
  }
}

async function removeJob(job: ScheduledJobOut) {
  if (busyJob.value) return
  busyJob.value = { id: job.id, action: 'remove' }
  try {
    await scheduledJobApi.remove(job.id)
    jobs.value = jobs.value.filter((item) => item.id !== job.id)
    emit('toast', { text: `已删除「${job.title}」`, tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '删除失败', tone: 'error' })
  } finally {
    busyJob.value = null
  }
}

function channelName(id: number | null | undefined): string {
  return props.channels.find((c) => c.id === id)?.name || '当前频道'
}

function destinationLabel(job: ScheduledJobOut): string {
  if (job.destination_type === 'dm') return '私聊 · 目标 Agent'
  if (job.destination_type === 'group') return `群聊 · ${channelName(job.destination_channel_id)}`
  return `主会话 · ${channelName(job.channel_id)}`
}

function toggleError(id: number) {
  expandedErrorId.value = expandedErrorId.value === id ? null : id
}

watch(() => props.channelId, loadJobs, { immediate: true })
</script>

<template>
  <div class="space-y-2 pb-2 border-b border-[#EAEAEF]">
    <div class="flex items-center justify-between text-[11px] px-0.5">
      <span class="font-semibold text-[#111113] inline-flex items-center gap-1">
        <AlarmClock class="w-3.5 h-3.5 text-[#111113]" />站内精准定时 ({{ jobs.filter((j) => j.enabled).length }})
      </span>
      <button class="min-h-[40px] sm:min-h-0 text-[#52525B] hover:text-[#111113] hover:underline inline-flex items-center gap-0.5 font-medium" @click="formOpen = !formOpen">
        <Plus class="w-3 h-3" />{{ formOpen ? '收起' : '新建定时' }}
      </button>
    </div>

    <form v-if="formOpen" class="p-2.5 rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] space-y-2 text-[11px]" @submit.prevent="createJob">
      <input v-model="title" required placeholder="标题（如：10秒提醒喝水）" class="w-full min-h-[40px] sm:min-h-0 px-2 py-1.5 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]" />
      <textarea v-model="prompt" required rows="2" placeholder="到点发送的提醒内容，或派给 Muse 执行的指令" class="w-full px-2 py-1.5 rounded border border-[#EAEAEF] bg-white resize-none text-[16px] sm:text-[11px]" />
      <div class="grid grid-cols-2 gap-1.5">
        <select v-model="targetAgentId" class="min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]">
          <option value="">纯群提醒（不调 AI）</option>
          <option v-for="a in agents" :key="a.id" :value="a.id">派给 @{{ a.handle }}</option>
        </select>
        <select v-model="scheduleType" class="min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]">
          <option value="once">倒计时一次</option>
          <option value="interval">每隔 N 秒</option>
          <option value="daily">每天固定点</option>
        </select>
      </div>
      <button type="button" class="w-full min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[#52525B] hover:border-[#C7C7D1] hover:text-[#111113]" @click="chooseQuotaAgent">
        按额度与负载智能选择执行 Muse
      </button>
      <div class="grid grid-cols-2 gap-1.5">
        <select v-model="destinationType" class="min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]">
          <option value="main">主会话（当前频道）</option>
          <option value="dm">私聊（目标 Agent 1v1）</option>
          <option value="group">所选群聊</option>
        </select>
        <select v-if="destinationType === 'group'" v-model="destinationChannelId" class="min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]">
          <option value="">选择群聊</option>
          <option v-for="c in groupChannels" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
        <span v-else class="px-2 py-1 text-[#8A8A93]">{{ destinationType === 'dm' ? '发到目标 Agent 的私聊' : '发到当前打开的主会话' }}</span>
      </div>
      <div v-if="scheduleType === 'once'" class="flex items-center gap-1.5">
        <input v-model.number="delaySeconds" type="number" min="0" class="w-20 min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]" />
        <span class="text-[#52525B]">秒后</span>
        <button v-for="s in [10, 60, 300]" :key="s" type="button" class="min-h-[40px] sm:min-h-0 px-1.5 py-0.5 rounded bg-white border border-[#EAEAEF] hover:border-[#C7C7D1]" @click="delaySeconds = s">{{ s < 60 ? `${s}s` : `${s / 60}m` }}</button>
      </div>
      <div v-else-if="scheduleType === 'interval'" class="flex items-center gap-1.5">
        <span class="text-[#52525B]">每</span>
        <input v-model.number="intervalSeconds" type="number" min="10" class="w-20 min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]" />
        <span class="text-[#52525B]">秒重复（≥10s）</span>
        <span class="text-[#8A8A93]">= {{ describeJobSchedule({ schedule_type: 'interval', daily_time: null, interval_seconds: intervalSeconds, next_run_at: null }) }}</span>
      </div>
      <div v-else class="flex items-center gap-1.5">
        <span class="text-[#52525B]">北京时间</span>
        <input v-model="dailyTime" type="time" class="min-h-[40px] sm:min-h-0 px-2 py-1 rounded border border-[#EAEAEF] bg-white text-[16px] sm:text-[11px]" />
        <span class="text-[#8A8A93]">= 每天 {{ dailyTime }}</span>
      </div>
      <button type="submit" :disabled="creating" class="w-full min-h-[40px] py-1.5 rounded bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 disabled:cursor-not-allowed text-white font-medium">{{ creating ? '保存中…' : '保存并启用（2秒级精度）' }}</button>
    </form>

    <div v-for="j in jobs" :key="j.id" class="p-2.5 rounded-lg border border-[#EAEAEF] bg-white space-y-1">
      <div class="flex items-center justify-between gap-1.5">
        <span class="font-medium text-[#111113] truncate">{{ j.title }}</span>
        <span class="px-1.5 py-0.5 rounded text-[10px] shrink-0" :class="j.enabled ? 'bg-[#18181B] text-white' : 'bg-[#F4F4F5] text-[#8A8A93]'">{{ j.enabled ? '运行中' : (j.last_status === 'ok' ? '已完成' : '已暂停') }}</span>
      </div>
      <div class="flex items-center justify-between gap-2 text-[10px] text-[#8A8A93]">
        <span class="truncate">{{ describeJobSchedule(j) }} · {{ destinationLabel(j) }}</span>
        <div class="flex items-center gap-0.5 shrink-0">
          <button title="立即执行" :disabled="busyJob?.id === j.id" class="w-10 h-10 sm:w-6 sm:h-6 flex items-center justify-center text-[#52525B] hover:text-[#111113] hover:bg-[#F4F4F5] rounded disabled:opacity-50 disabled:cursor-not-allowed" @click="runNow(j)" aria-label="立即执行"><Loader2 v-if="busyJob?.id === j.id && busyJob.action === 'run'" class="w-3 h-3 animate-spin" /><Zap v-else class="w-3 h-3" /></button>
          <button :title="j.enabled ? '暂停' : '启用'" :aria-label="j.enabled ? '暂停定时任务' : '启用定时任务'" :aria-checked="j.enabled" role="switch" :disabled="busyJob?.id === j.id" class="w-10 h-10 sm:w-6 sm:h-6 flex items-center justify-center text-[#52525B] hover:text-[#111113] hover:bg-[#F4F4F5] rounded disabled:opacity-50 disabled:cursor-not-allowed" @click="toggleEnabled(j)">
            <Loader2 v-if="busyJob?.id === j.id && busyJob.action === 'toggle'" class="w-3 h-3 animate-spin" /><Pause v-else-if="j.enabled" class="w-3 h-3" /><Play v-else class="w-3 h-3" />
          </button>
          <button title="删除" :disabled="busyJob?.id === j.id" class="w-10 h-10 sm:w-6 sm:h-6 flex items-center justify-center text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] rounded disabled:opacity-50 disabled:cursor-not-allowed" @click="removeJob(j)" aria-label="删除"><Loader2 v-if="busyJob?.id === j.id && busyJob.action === 'remove'" class="w-3 h-3 animate-spin" /><Trash2 v-else class="w-3 h-3" /></button>
        </div>
      </div>
      <div class="flex items-center gap-2 flex-wrap text-[10px] text-[#8A8A93]">
        <span>下次 {{ j.next_run_at ? formatDateTime(j.next_run_at) : '—' }}</span>
        <span v-if="j.last_run_at">上次 {{ formatDateTime(j.last_run_at) }} · <span :class="j.last_status === 'error' ? 'text-[#B42318]' : 'text-[#52525B]'">{{ j.last_status === 'error' ? '失败' : '成功' }}</span></span>
        <span v-else>尚未执行</span>
        <button v-if="j.last_status === 'error' && j.last_error" type="button" class="inline-flex items-center gap-0.5 text-[#52525B] hover:text-[#111113] underline underline-offset-2" @click="toggleError(j.id)">{{ expandedErrorId === j.id ? '收起原因' : '查看失败原因' }}<ChevronDown class="w-3 h-3 transition-transform" :class="expandedErrorId === j.id ? 'rotate-180' : ''" /></button>
      </div>
      <div v-if="expandedErrorId === j.id && j.last_error" class="text-[10px] text-[#52525B] bg-[#F7F7F8] border border-[#EAEAEF] px-2 py-1.5 rounded whitespace-pre-wrap break-words max-h-32 overflow-y-auto">{{ j.last_error }}</div>
    </div>
  </div>
</template>
