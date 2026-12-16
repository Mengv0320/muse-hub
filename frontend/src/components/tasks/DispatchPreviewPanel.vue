<script setup lang="ts">
import { computed } from 'vue'
import { BadgeCheck, Gauge, Sparkles } from 'lucide-vue-next'
import type { DispatchCandidateOut, DispatchPreviewOut } from '@/types/muse'
import { agentRoleLabel } from '@/utils/chatComposer'

const props = defineProps<{
  preview: DispatchPreviewOut | null
  loading: boolean
  selectedId: string
}>()

const emit = defineEmits<{
  (e: 'preview'): void
  (e: 'choose', agentId: number): void
}>()

const visibleCandidates = computed(() => (props.preview?.candidates ?? []).slice(0, 5))
const recommended = computed(() =>
  props.preview?.candidates.find((item) => item.agent_id === props.preview?.recommended_agent_id) ?? null,
)
const recommendedRisks = computed(() => (recommended.value ? candidateRisks(recommended.value) : []))

function quotaText(candidate: DispatchCandidateOut) {
  if (candidate.transport !== 'muse_direct') return '不占 Muse 额度'
  if (candidate.quota_remaining_percent === null) return '额度未知'
  return `剩余 ${candidate.quota_remaining_percent}%`
}

function statusText(status: string) {
  const labels: Record<string, string> = {
    idle: '空闲', thinking: '待命', working: '执行中', discussing: '讨论中',
    waiting_human: '等待人工', auth_expired: '凭据失效', offline: '离线',
  }
  return labels[status] || status
}

function candidateRisks(candidate: DispatchCandidateOut): string[] {
  const risks: string[] = []
  if (!candidate.eligible) risks.push('当前不可接单')
  if (candidate.status === 'auth_expired') risks.push('登录凭据失效，需重新登录后再派单')
  else if (candidate.status === 'offline') risks.push('当前离线，无法立即接单')
  else if (candidate.status !== 'idle' && candidate.status !== 'thinking') risks.push(`当前${statusText(candidate.status)}，接单可能延迟`)
  if (candidate.transport === 'muse_direct' && candidate.quota_remaining_percent !== null) {
    if (candidate.quota_remaining_percent < 20) risks.push(`Muse 剩余额度偏低（${candidate.quota_remaining_percent}%）`)
  }
  if (candidate.quota_stale) risks.push('额度快照偏旧，建议刷新额度')
  return risks
}
</script>

<template>
  <div class="rounded-2xl border border-[#EAEAEF] bg-white p-3 space-y-2">
    <div class="flex items-center justify-between gap-2">
      <div class="min-w-0">
        <p class="text-xs font-semibold text-[#111113] flex items-center gap-1">
          <Sparkles class="w-3.5 h-3.5 text-[#111113]" />智能派单
        </p>
        <p class="mt-0.5 text-[10px] text-[#8A8A93]">按能力标签、在线状态、队列长度和 Muse 剩余额度综合评分</p>
      </div>
      <button
        type="button"
        :disabled="loading"
        class="min-h-[40px] sm:min-h-0 shrink-0 px-2.5 py-1.5 rounded-lg border border-[#EAEAEF] bg-white text-[#111113] text-xs font-medium pressable hover:bg-[#F4F4F5] disabled:opacity-50"
        @click="emit('preview')"
      >{{ loading ? '评分中...' : '推荐执行者' }}</button>
    </div>

    <div v-if="recommended" class="rounded-lg bg-[#F7F7F8] border border-[#EAEAEF] px-3 py-2 flex items-start justify-between gap-2">
      <div class="min-w-0">
        <p class="text-xs font-semibold text-[#111113] flex items-center gap-1">
          <BadgeCheck class="w-3.5 h-3.5 text-[#111113]" />推荐 @{{ recommended.handle }}
        </p>
        <p class="mt-0.5 text-[10px] text-[#8A8A93] truncate">{{ recommended.reasons.join(' · ') }}</p>
        <div v-if="recommendedRisks.length" class="mt-1 flex flex-wrap gap-1">
          <span v-for="risk in recommendedRisks" :key="risk" class="px-1.5 py-0.5 rounded bg-white border border-[#EAEAEF] text-[10px] text-[#52525B]">{{ risk }}</span>
        </div>
      </div>
      <span class="text-xs font-mono text-[#111113] shrink-0">{{ recommended.score }}</span>
    </div>

    <div v-if="visibleCandidates.length" class="space-y-1.5">
      <button
        v-for="candidate in visibleCandidates"
        :key="candidate.agent_id"
        type="button"
        :disabled="!candidate.eligible"
        class="w-full min-h-[40px] text-left rounded-lg border px-2.5 py-2 pressable transition-colors"
        :class="String(candidate.agent_id) === selectedId
          ? 'border-[#18181B] bg-[#F4F4F5]'
          : candidate.eligible ? 'border-[#EAEAEF] bg-white hover:border-[#C7C7D1]' : 'border-[#EAEAEF] bg-[#F7F7F8] opacity-60'"
        @click="emit('choose', candidate.agent_id)"
      >
        <div class="flex items-center justify-between gap-2">
          <div class="min-w-0 flex items-center gap-1.5">
            <p class="text-xs font-medium text-[#111113] truncate">@{{ candidate.handle }} · {{ candidate.display_name }}</p>
            <span class="px-1.5 py-0.5 rounded text-[9px] shrink-0" :class="candidate.role === 'coordinator' ? 'bg-[#EFF4FF] text-[#3370FF] font-medium' : 'bg-[#F4F4F5] text-[#71717A]'">{{ agentRoleLabel(candidate.role) }}</span>
          </div>
          <span class="text-[10px] font-mono text-[#52525B] shrink-0">{{ candidate.score }} 分</span>
        </div>
        <div class="mt-1 flex items-center gap-2 text-[10px] text-[#8A8A93] flex-wrap">
          <span>{{ statusText(candidate.status) }}</span>
          <span class="inline-flex items-center gap-0.5"><Gauge class="w-3 h-3" />{{ quotaText(candidate) }}</span>
          <span v-if="candidate.queued_runs">负载 {{ candidate.queued_runs }}</span>
          <span v-if="candidate.quota_stale" class="text-[#52525B]">额度快照偏旧</span>
        </div>
        <p v-if="candidateRisks(candidate).length" class="mt-1 text-[10px] text-[#52525B] truncate">{{ candidateRisks(candidate).join('；') }}</p>
      </button>
    </div>
  </div>
</template>
