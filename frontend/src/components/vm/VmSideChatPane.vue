<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { Send, Square, Sparkles, RefreshCw } from 'lucide-vue-next'
import MessageBubble from '@/components/chat/MessageBubble.vue'
import FeishuCard from '@/components/shared/FeishuCard.vue'
import YoloNoticePill from '@/components/shared/YoloNoticePill.vue'
import { channelApi } from '@/api/channels'
import { interactionApi } from '@/api/interactions'
import { messageApi } from '@/api/messages'
import { useWsStore, type WsChannelEvent } from '@/stores/ws'
import { ApiError } from '@/api/client'
import { formatChatTime } from '@/utils/chatTime'
import type { AgentOut, InteractionOut, MessageOut } from '@/types/muse'

const props = defineProps<{
  agent: AgentOut
  isUserControl: boolean
  ownerName: string
}>()

const emit = defineEmits<{
  (e: 'releaseBeforeSend'): Promise<void> | void
  (e: 'previewImage', url: string): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const dmChannelId = ref<number | null>(null)
const messages = ref<MessageOut[]>([])
const interactions = ref<InteractionOut[]>([])
const interactionByMsg = computed(() => new Map(interactions.value.map((i) => [i.message_id, i])))
const loading = ref(false)
const sending = ref(false)
const draft = ref('')
const autoRelease = ref(true)
const quickChips = ['截当前页面图', '汇报卡在哪一步', '继续下一步']
const listRef = ref<HTMLElement | null>(null)
let unsubWs: (() => void) | null = null

function scrollBottom(smooth = false) {
  nextTick(() => {
    if (!listRef.value) return
    listRef.value.scrollTo({ top: listRef.value.scrollHeight, behavior: smooth ? 'smooth' : 'auto' })
  })
}

async function loadDm(agentId: number) {
  loading.value = true
  messages.value = []
  try {
    const ch = await channelApi.getOrCreateDm(agentId)
    dmChannelId.value = ch.id
    useWsStore().subscribe(ch.id)
    const [res, interRes] = await Promise.all([
      channelApi.listMessages(ch.id, 1, 40),
      interactionApi.list(undefined, ch.id, 1, 50),
    ])
    messages.value = res.items
    interactions.value = interRes.items
    scrollBottom(false)
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '加载 1v1 会话失败', tone: 'error' })
  } finally {
    loading.value = false
  }
}

function handleWs(ev: WsChannelEvent) {
  if (!dmChannelId.value || ev.channel_id !== dmChannelId.value) return
  if (ev.kind === 'message.created') {
    const msg = ev.payload as unknown as MessageOut
    if (!messages.value.some((m) => m.id === msg.id)) {
      messages.value.push(msg)
      scrollBottom(true)
    }
    if (msg.msg_type === 'approval') {
      interactionApi.list(undefined, dmChannelId.value, 1, 50).then((r) => (interactions.value = r.items)).catch(() => {})
    }
  } else if (ev.kind === 'interaction.resolved') {
    interactionApi.list(undefined, dmChannelId.value, 1, 50).then((r) => (interactions.value = r.items)).catch(() => {})
  } else if (ev.kind === 'message.updated') {
    const msg = ev.payload as unknown as MessageOut
    const idx = messages.value.findIndex((m) => m.id === msg.id)
    if (idx !== -1) messages.value[idx] = msg
  } else if (ev.kind === 'message.deleted') {
    const id = Number(ev.payload.id || ev.payload.message_id)
    messages.value = messages.value.filter((m) => m.id !== id)
  } else if (ev.kind === 'channel.cleared') {
    messages.value = []
  }
}

async function sendCommand() {
  const text = draft.value.trim()
  if (!text || !dmChannelId.value || sending.value) return
  sending.value = true
  try {
    if (props.isUserControl && autoRelease.value) {
      await emit('releaseBeforeSend')
    }
    const created = await channelApi.postMessage(dmChannelId.value, text, 'chat')
    if (!messages.value.some((m) => m.id === created.id)) messages.value.push(created)
    draft.value = ''
    scrollBottom(true)
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '发送指令失败', tone: 'error' })
  } finally {
    sending.value = false
  }
}

function sendQuick(text: string) {
  if (sending.value || !dmChannelId.value) return
  draft.value = text
  void sendCommand()
}

async function onChoose(payload: { messageId: number; option: string; widgetId?: string | null }) {
  try {
    const updated = await messageApi.choose(payload.messageId, payload.option, payload.widgetId)
    const idx = messages.value.findIndex((m) => m.id === updated.id)
    if (idx !== -1) messages.value[idx] = updated
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '提交选项失败', tone: 'error' })
  }
}

async function onRespondApproval(payload: { id: number; action: 'approve' | 'reject' | 'continue' | 'decide'; choice_id?: string; note?: string; pin?: string }) {
  try {
    const updated = await interactionApi.respond(payload.id, {
      action: payload.action, choice_id: payload.choice_id, note: payload.note, pin: payload.pin,
    })
    const idx = interactions.value.findIndex((i) => i.id === updated.id)
    if (idx !== -1) interactions.value[idx] = updated
    emit('toast', { text: '已提交审批决定', tone: 'success' })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : '提交审批失败', tone: 'error' })
  }
}

async function stopGen() {
  if (!dmChannelId.value) return
  await channelApi.stopGenerating(dmChannelId.value, props.agent.id).catch(() => {})
}

unsubWs = useWsStore().onEvent(handleWs)
onUnmounted(() => { if (unsubWs) unsubWs() })

watch(() => props.agent.id, (id) => { if (id) loadDm(id) }, { immediate: true })
</script>

<template>
  <aside class="w-full lg:w-[360px] shrink-0 bg-[#FAFAFB] border-l border-[#EAEAEF] flex flex-col min-h-0 h-full">
    <div class="px-3.5 py-2.5 bg-white border-b border-[#EAEAEF] flex items-center justify-between gap-2 shrink-0 text-xs">
      <div class="flex items-center gap-1.5 min-w-0">
        <Sparkles class="w-3.5 h-3.5 text-[#18181B] shrink-0" />
        <span class="font-semibold text-[#111113] truncate">本服 1v1 实时指挥 · @{{ agent.handle }}</span>
      </div>
      <button title="刷新消息" class="p-1 rounded hover:bg-[#F4F4F5] text-[#52525B]" :disabled="loading" @click="loadDm(agent.id)" aria-label="刷新消息">
        <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />
      </button>
    </div>

    <div ref="listRef" class="flex-1 overflow-y-auto feishu-scroll px-3 py-3 space-y-3.5 min-h-0">
      <div v-if="loading && messages.length === 0" class="py-10 text-center text-xs text-[#8A8A93]">加载 1v1 对话中...</div>
      <div v-else-if="messages.length === 0" class="py-10 text-center text-xs text-[#8A8A93] space-y-1">
        <p class="font-medium text-[#52525B]">可直接向 @{{ agent.handle }} 下达远程指令</p>
        <p class="text-[11px]">发完指令，左侧虚拟机浏览器会实时执行</p>
      </div>

      <template v-for="msg in messages" :key="msg.id">
        <YoloNoticePill v-if="msg.content.startsWith('🛡️ YOLO 自动放行')" :content="msg.content" :time="formatChatTime(msg.created_at)" />
        <div v-else-if="msg.sender_type === 'system' && msg.msg_type !== 'secret_receipt'" class="text-center text-[11px] text-[#8A8A93]">
          <span class="inline-block px-2.5 py-0.5 rounded-full bg-[#F4F4F5]">{{ msg.content }}</span>
        </div>
        <div v-else class="flex flex-col gap-0.5" :class="msg.sender_type === 'human' ? 'items-end' : 'items-start'">
          <div class="text-[11px] text-[#8A8A93] px-1">
            {{ msg.sender_type === 'human' ? ownerName : agent.display_name }} · {{ formatChatTime(msg.created_at) }}
          </div>
          <FeishuCard v-if="msg.msg_type === 'approval' && interactionByMsg.get(msg.id)" :interaction="interactionByMsg.get(msg.id)" @respond="onRespondApproval" />
          <MessageBubble
            v-else
            :msg="msg"
            @quote="draft = `> ${$event.content.slice(0, 40)}\n${draft}`"
            @delete="messageApi.remove($event).catch(() => {})"
            @choose="onChoose"
            @preview-image="emit('previewImage', $event)"
            @retry="dmChannelId && channelApi.retryMessage(dmChannelId, $event.messageId, $event.agentId).catch(() => {})"
          />
        </div>
      </template>
    </div>

    <div class="p-2.5 bg-white border-t border-[#EAEAEF] space-y-1.5 shrink-0 text-xs">
      <div v-if="agent.status === 'working' || agent.status === 'thinking'" class="flex items-center justify-between gap-2 px-2.5 py-1 rounded-md bg-[#F4F4F6] text-[#18181B] text-[11px]">
        <span class="truncate">{{ agent.current_step || '正在思考与操作 VM...' }}</span>
        <button class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-white text-[#B42318] shrink-0" @click="stopGen">
          <Square class="w-2.5 h-2.5 fill-current" />停止
        </button>
      </div>
      <label v-if="isUserControl" class="flex items-center gap-1.5 text-[11px] text-[#166534] px-0.5 cursor-pointer">
        <input v-model="autoRelease" type="checkbox" />发送指令时自动交还控制权给 Muse
      </label>
      <div class="flex items-center gap-1 overflow-x-auto pb-0.5">
        <button
          v-for="chip in quickChips"
          :key="chip"
          type="button"
          :disabled="sending || !dmChannelId"
          class="h-7 px-2 rounded-full border border-[#EAEAEF] bg-[#F7F7F8] text-[#18181B] text-[11px] whitespace-nowrap shrink-0 hover:bg-[#F4F4F6] disabled:opacity-45"
          @click="sendQuick(chip)"
        >
          {{ chip }}
        </button>
      </div>
      <div class="flex items-end gap-1.5">
        <textarea
          v-model="draft"
          rows="2"
          :placeholder="`指挥 @${agent.handle} 操作左侧浏览器（Enter 发送）...`"
          class="flex-1 min-w-0 px-2.5 py-1.5 rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] focus:bg-white focus:outline-none focus:border-[#18181B] resize-none text-[16px] sm:text-xs leading-relaxed"
          @keydown.enter.exact.prevent="sendCommand"
        />
        <button
          title="发送指令"
          aria-label="发送指令"
          :disabled="sending || !draft.trim() || !dmChannelId"
          class="w-9 h-9 rounded-lg bg-[#18181B] hover:bg-[#2A2A2E] disabled:opacity-45 text-white flex items-center justify-center shrink-0 transition"
          @click="sendCommand"
        >
          <Send class="w-4 h-4" />
        </button>
      </div>
    </div>
  </aside>
</template>
