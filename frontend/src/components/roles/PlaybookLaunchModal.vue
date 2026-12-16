<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ArrowDown, X } from 'lucide-vue-next'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { roleMeta } from '@/constants/workflowIcons'
import type { ChannelOut } from '@/types/channels'
import type { PlaybookOut } from '@/types/tasks'
import type { AgentOut } from '@/types/agents'
import { playbookCoverage, stepCandidateCount } from './rolePlaybookCoverage'

const props = defineProps<{ book: PlaybookOut | null; channels: ChannelOut[]; agents?: AgentOut[]; submitting: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'confirm', payload: { channelId: number; topic: string }): void
  (e: 'openRoles', tag: string): void
}>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => Boolean(props.book), root: () => dialogRoot.value, dismiss: () => { if (!props.submitting) emit('close') } })

const channelId = ref(0)
const topic = ref('')
const errorText = ref('')
const topicEl = ref<HTMLInputElement | null>(null)
const groupChannels = computed(() => props.channels.filter((c) => c.channel_type !== 'dm'))
const options = computed(() => (groupChannels.value.length ? groupChannels.value : props.channels))
const preview = computed(() => (props.book?.steps || []).map((s, i) => `${topic.value.trim() || '主题'} · 步骤${i + 1} ${s.title}`))
const channelAgents = computed(() => {
  const channel = props.channels.find((c) => c.id === channelId.value)
  const memberIds = new Set((channel?.members ?? []).map((member) => member.agent_id))
  return (props.agents ?? []).filter((agent) => memberIds.has(agent.id))
})
const coverage = computed(() => (props.book ? playbookCoverage(props.book, channelAgents.value) : null))
const missingLabels = computed(() => (coverage.value?.missing ?? []).map((tag) => roleMeta(tag).label).join('、'))
const coverageBlocked = computed(() => !!coverage.value && !coverage.value.ready)

watch(() => props.book, (book) => {
  if (!book) return
  channelId.value = options.value[0]?.id ?? 0
  topic.value = ''
  errorText.value = ''
})

async function submit() {
  if (props.submitting) return
  if (coverageBlocked.value) {
    errorText.value = `当前频道缺少 ${missingLabels.value || '可派成员'}，请先到角色库补角色`
    return
  }
  if (!channelId.value) {
    errorText.value = '请选择目标频道'
    return
  }
  if (!topic.value.trim()) {
    errorText.value = '请填写任务主题'
    await nextTick()
    topicEl.value?.focus()
    return
  }
  errorText.value = ''
  emit('confirm', { channelId: channelId.value, topic: topic.value.trim() })
}
</script>

<template>
<div v-if="book" ref="dialogRoot" class="fixed inset-0 z-50 bg-black/40 backdrop-blur-[2px] flex items-end sm:items-center justify-center p-0 sm:p-4 animate-fade" @click.self="!submitting && emit('close')">
    <div class="w-full sm:w-[460px] max-h-[92dvh] overflow-hidden bg-white rounded-t-2xl sm:rounded-2xl border border-[#EAEAEF] shadow-2xl flex flex-col animate-popover" role="dialog" aria-modal="true" aria-label="启动协作剧本">
      <header class="h-12 px-4 flex items-center justify-between border-b border-[#EAEAEF] shrink-0">
        <p class="text-[13px] font-semibold text-[#111113] truncate">启动「{{ book.name }}」</p>
<button type="button" aria-label="关闭" class="w-10 h-10 rounded-lg hover:bg-[#F4F4F5] text-[#52525B] flex items-center justify-center" @click="!submitting && emit('close')" title="关闭"><X class="w-4 h-4" /></button>
      </header>
      <div class="p-4 space-y-3 overflow-y-auto feishu-scroll text-xs">
        <label class="block space-y-1 text-[11px] text-[#52525B]">
          <span>目标频道（建议选择包含对应角色成员的群聊）</span>
          <select v-model.number="channelId" class="w-full h-11 sm:h-10 px-2.5 rounded-xl border border-[#E4E4E8] bg-white text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]">
            <option v-if="!options.length" :value="0">暂无可用频道</option>
            <option v-for="c in options" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </label>
        <label class="block space-y-1 text-[11px] text-[#52525B]">
          <span>任务主题</span>
          <input ref="topicEl" v-model="topic" maxlength="200" placeholder="例如：支付回调幂等修复" :aria-invalid="errorText === '请填写任务主题'" class="w-full h-11 sm:h-10 px-2.5 rounded-xl border border-[#E4E4E8] text-[16px] sm:text-xs text-[#111113] outline-none focus:border-[#C7C7D1]" @keydown.enter="submit" />
        </label>
        <p v-if="errorText" class="text-[11px] text-red-600 dark:text-red-400" role="alert">{{ errorText }}</p>
        <div class="rounded-xl border border-[#EAEAEF] bg-[#F7F7F8] p-3 space-y-1.5">
          <p class="text-[11px] font-medium text-[#52525B]">将按顺序创建 {{ book.steps.length }} 个任务，上一步完成后自动唤醒下一步</p>
          <p v-if="coverage && !coverage.ready" class="text-[11px] text-amber-700" data-testid="playbook-coverage-warning">
            当前频道缺 {{ missingLabels || '可派成员' }}。
            <button type="button" class="underline" @click="emit('openRoles', coverage.missing[0] ?? '')">去角色库补角色</button>
          </p>
          <template v-for="(title, index) in preview" :key="index">
            <div class="flex items-center gap-2 text-[11px]">
              <span class="px-1.5 py-0.5 rounded-md shrink-0 bg-[#F4F4F5] text-[#52525B]">{{ roleMeta(book.steps[index].required_tags[0]).label }}</span>
              <span class="text-[#111113] truncate">{{ title }}</span>
              <span class="ml-auto shrink-0 text-[10px] text-[#8A8A93]">{{ stepCandidateCount(book.steps[index], channelAgents) }} 人可接</span>
            </div>
            <ArrowDown v-if="index < preview.length - 1" class="w-3 h-3 text-[#8A8A93] ml-3" />
          </template>
        </div>
      </div>
      <footer class="px-4 py-3 border-t border-[#EAEAEF] flex items-center gap-2 shrink-0 safe-bottom">
<button type="button" class="flex-1 h-11 sm:h-10 rounded-xl border border-[#E4E4E8] text-xs text-[#52525B] hover:bg-[#F4F4F5]" @click="!submitting && emit('close')">取消</button>
        <button type="button" data-testid="playbook-launch-submit" :disabled="submitting || coverageBlocked" :title="coverageBlocked ? '当前频道缺少对应角色成员，请先到角色库补角色' : undefined" class="flex-1 h-11 sm:h-10 rounded-xl bg-[#18181B] hover:bg-[#27272A] text-white text-xs font-medium disabled:opacity-50" @click="submit">{{ submitting ? '创建中...' : '创建任务链' }}</button>
      </footer>
    </div>
  </div>
</template>
