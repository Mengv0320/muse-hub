<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Archive, ChevronDown, ChevronRight, Clock, Pause, Play, RefreshCw, Trash2 } from 'lucide-vue-next'
import ScheduledJobsSection from './ScheduledJobsSection.vue'
import { describeScheduleKey } from './cronReadable'
import type { AgentOut, ChannelOut, MuseNativeTaskOut } from '@/types/muse'

const props = defineProps<{
  channelId: number | null
  museNativeTasks: MuseNativeTaskOut[]
  museNativeLoading: boolean
  agents: AgentOut[]
  channels: ChannelOut[]
}>()

const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'refreshMuseTasks'): void
  (e: 'controlMuseTask', payload: { agentId: number; jobId: string; action: 'pause' | 'resume' | 'run' | 'delete' }): void
  (e: 'clearExpiredMuseTasks', items: Array<{ agentId: number; jobId: string }>): void
}>()

const nowMs = ref(Date.now())
let clockTimer: number | null = null
let busyTimer: number | null = null
onMounted(() => { clockTimer = window.setInterval(() => { nowMs.value = Date.now() }, 30000) })
onUnmounted(() => {
  if (clockTimer !== null) window.clearInterval(clockTimer)
  if (busyTimer !== null) window.clearTimeout(busyTimer)
})
const showArchivedNative = ref(false)
const busyKey = ref('')

function control(mt: MuseNativeTaskOut, action: 'pause' | 'resume' | 'run' | 'delete') {
  if (busyKey.value) return
  const key = `${mt.agent_id}:${mt.job_id}:${action}`
  busyKey.value = key
  emit('controlMuseTask', { agentId: mt.agent_id, jobId: mt.job_id, action })
  if (busyTimer !== null) window.clearTimeout(busyTimer)
  busyTimer = window.setTimeout(() => { busyKey.value = '' }, 1200)
}

function nativeTaskStatus(mt: MuseNativeTaskOut): { label: string; cls: string; expired: boolean } {
  if (!mt.enabled) return { label: '已暂停', cls: 'bg-[#F4F4F5] text-[#8A8A93]', expired: false }
  const isOnce = mt.schedule_key.startsWith('runonce')
  const targetMs = mt.next_run_at_utc ? mt.next_run_at_utc * 1000 : null
  if (isOnce && (!targetMs || targetMs <= nowMs.value)) return { label: '已到期', cls: 'bg-[#F4F4F5] text-[#52525B]', expired: true }
  if (targetMs && targetMs <= nowMs.value) return { label: '已过期', cls: 'bg-[#F4F4F5] text-[#52525B]', expired: true }
  return { label: isOnce ? '待触发' : '定时中', cls: 'bg-[#F4F4F5] text-[#111113] ring-1 ring-[#EAEAEF]', expired: false }
}
const activeNativeTasks = computed(() => props.museNativeTasks.filter((m) => m.enabled && !nativeTaskStatus(m).expired))
const archivedNativeTasks = computed(() => props.museNativeTasks.filter((m) => !m.enabled || nativeTaskStatus(m).expired))
const expiredNativeTasks = computed(() => props.museNativeTasks.filter((m) => nativeTaskStatus(m).expired))

function formatNextRun(mt: MuseNativeTaskOut): string {
  if (!mt.next_run_at_utc) return mt.schedule_key.startsWith('runonce') ? '已触发/无后续排期' : '未排期'
  const targetMs = mt.next_run_at_utc * 1000
  const diffMin = Math.round((targetMs - nowMs.value) / 60000)
  const d = new Date(targetMs)
  const hhmm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
  const md = `${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
  if (diffMin <= 0) return `已过 ${Math.abs(diffMin)} 分钟 (${md} ${hhmm})`
  if (diffMin < 60) return `下次 ${diffMin} 分钟后 (${hhmm})`
  if (diffMin < 1440) return `下次 ${Math.floor(diffMin / 60)} 小时后 (${hhmm})`
  return `下次 ${md} ${hhmm}`
}
</script>

<template>
  <div class="flex-1 overflow-y-auto feishu-scroll p-3 space-y-3 text-xs">
    <ScheduledJobsSection :channel-id="channelId" :agents="agents" :channels="channels" @toast="emit('toast', $event)" />
    <div class="space-y-2">
      <div class="flex items-center justify-between text-[11px] text-[#52525B] px-0.5">
        <span class="font-semibold text-[#111113]">Meta 原生定时 ({{ activeNativeTasks.length }})</span>
        <button class="inline-flex items-center gap-1 min-h-[40px] sm:min-h-0 text-[#52525B] hover:text-[#111113] min-w-0" :disabled="museNativeLoading" @click="emit('refreshMuseTasks')">
          <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': museNativeLoading }" />同步
        </button>
      </div>
      <div v-if="!activeNativeTasks.length && !archivedNativeTasks.length" class="py-6 text-center text-[#8A8A93]">暂无 Meta 原生定时</div>
      <div v-for="mt in activeNativeTasks" :key="mt.agent_id + '-' + mt.job_id" class="p-2.5 rounded-xl border border-[#EAEAEF] bg-white space-y-1.5">
        <div class="flex items-start justify-between gap-2">
          <span class="font-medium text-[#111113] leading-snug break-words">{{ mt.title }}</span>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-medium shrink-0" :class="nativeTaskStatus(mt).cls">{{ nativeTaskStatus(mt).label }}</span>
        </div>
        <div class="flex items-center justify-between text-[11px] text-[#52525B] gap-2">
          <span class="px-1.5 py-0.5 rounded bg-[#F4F4F5] text-[#52525B] font-medium">@{{ mt.agent_handle }}</span>
          <span class="inline-flex items-center gap-1 text-[#8A8A93] truncate"><Clock class="w-3 h-3 shrink-0" />{{ describeScheduleKey(mt.schedule_key) }} · {{ formatNextRun(mt) }}</span>
        </div>
        <div class="flex items-center gap-1.5 pt-0.5 text-[11px]">
          <button :disabled="!!busyKey" class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded border border-[#EAEAEF] bg-white pressable hover:border-[#C7C7D1] hover:text-[#111113] disabled:opacity-50 inline-flex items-center gap-1" @click="control(mt, 'pause')"><Pause class="w-3 h-3" />{{ busyKey === `${mt.agent_id}:${mt.job_id}:pause` ? '暂停中…' : '暂停' }}</button>
          <button :disabled="!!busyKey" class="min-h-[40px] sm:min-h-0 px-2 py-0.5 rounded border border-[#EAEAEF] bg-white pressable hover:border-[#C7C7D1] hover:text-[#111113] disabled:opacity-50" @click="control(mt, 'run')">{{ busyKey === `${mt.agent_id}:${mt.job_id}:run` ? '执行中…' : '立即执行' }}</button>
          <button title="删除" :disabled="!!busyKey" class="ml-auto w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-50 flex items-center justify-center" @click="control(mt, 'delete')"><Trash2 class="w-3 h-3" /></button>
        </div>
      </div>
      <div v-if="archivedNativeTasks.length > 0" class="rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] overflow-hidden">
        <div class="px-2.5 py-1.5 flex items-center justify-between gap-2 text-[11px] text-[#52525B]">
          <button class="flex items-center gap-1 min-h-[40px] hover:text-[#111113]" @click="showArchivedNative = !showArchivedNative">
            <ChevronDown v-if="showArchivedNative" class="w-3 h-3" /><ChevronRight v-else class="w-3 h-3" /><Archive class="w-3 h-3" /><span>已到期 / 已暂停 ({{ archivedNativeTasks.length }})</span>
          </button>
          <button v-if="expiredNativeTasks.length > 0" class="min-h-[40px] text-[10px] text-[#52525B] hover:text-[#111113] hover:underline shrink-0" @click="emit('clearExpiredMuseTasks', expiredNativeTasks.map((m) => ({ agentId: m.agent_id, jobId: m.job_id })))">清理已过期</button>
        </div>
        <div v-if="showArchivedNative" class="px-2.5 pb-2 space-y-1.5 border-t border-[#EAEAEF] pt-2">
          <div v-for="mt in archivedNativeTasks" :key="'a-' + mt.agent_id + '-' + mt.job_id" class="p-2 rounded bg-white border border-[#EAEAEF] space-y-1 opacity-85">
            <div class="flex items-start justify-between gap-1.5"><span class="text-[#52525B] leading-snug break-words">{{ mt.title }}</span><span class="px-1 py-0.5 rounded text-[10px] shrink-0" :class="nativeTaskStatus(mt).cls">{{ nativeTaskStatus(mt).label }}</span></div>
            <div class="flex items-center justify-between text-[10px] text-[#8A8A93]"><span>@{{ mt.agent_handle }} · {{ describeScheduleKey(mt.schedule_key) }} · {{ formatNextRun(mt) }}</span><div class="flex items-center gap-1"><button v-if="!mt.enabled" class="min-h-[40px] px-1 text-[#52525B] hover:text-[#111113] hover:underline inline-flex items-center gap-0.5" @click="control(mt, 'resume')"><Play class="w-2.5 h-2.5" />恢复</button><button title="删除" class="min-h-[40px] min-w-[40px] hover:text-[#111113] flex items-center justify-center" @click="control(mt, 'delete')"><Trash2 class="w-3 h-3" /></button></div></div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
