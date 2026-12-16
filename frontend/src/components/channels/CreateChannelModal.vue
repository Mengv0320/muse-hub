<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { X, UserPlus, UserMinus } from 'lucide-vue-next'
import { channelApi } from '@/api/channels'
import { ApiError } from '@/api/client'
import type { AgentOut, ChannelOut } from '@/types/muse'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { agentRoleLabel, agentStatusMeta, sortAgentsForAssignment } from '@/utils/chatComposer'

const props = defineProps<{ open: boolean; mode: 'create' | 'members'; channel: ChannelOut | null; agents: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'updated', msg: string, selectId?: number): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const slug = ref('')
const name = ref('')
const topic = ref('')
const maxHops = ref(6)
const initialMemberIds = ref<number[]>([])
const loading = ref(false)
const errorMsg = ref('')
const existingNames = ref<string[]>([])
const duplicateName = computed(() => !!name.value.trim() && existingNames.value.includes(name.value.trim()))
const sortedAgents = computed(() => sortAgentsForAssignment(props.agents))
const orderedMemberAgents = computed(() =>
  [...sortedAgents.value].sort((a, b) => Number(isMember(b.id)) - Number(isMember(a.id))),
)

watch(
  () => [props.open, props.mode, props.channel],
  () => {
    errorMsg.value = ''
    if (props.mode === 'members' && props.channel) {
      name.value = props.channel.name
      topic.value = props.channel.topic || ''
      maxHops.value = props.channel.max_hops || 6
    } else {
      slug.value = ''
      name.value = ''
      topic.value = ''
      maxHops.value = 6
      initialMemberIds.value = []
    }
    if (props.open && props.mode === 'create') void loadExistingNames()
  },
)

async function loadExistingNames() {
  try {
    const page = await channelApi.list()
    existingNames.value = (page.items || []).map((c) => c.name)
  } catch { existingNames.value = [] }
}

function toggleInitialMember(id: number) {
  initialMemberIds.value = initialMemberIds.value.includes(id)
    ? initialMemberIds.value.filter((x) => x !== id)
    : [...initialMemberIds.value, id]
}
function selectAllMembers() { initialMemberIds.value = props.agents.map((a) => a.id) }
function clearMembers() { initialMemberIds.value = [] }

async function saveChannelMeta() {
  if (!props.channel) return
  loading.value = true
  errorMsg.value = ''
  try {
    const hops = Math.min(50, Math.max(1, Math.round(Number(maxHops.value) || 6)))
    maxHops.value = hops
    await channelApi.update(props.channel.id, { name: name.value.trim() || props.channel.name, topic: topic.value.trim(), max_hops: hops })
    emit('updated', i18nText("chat.0034", { 0: hops }))
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("chat.0035")
  } finally { loading.value = false }
}

function memberRecord(agentId: number) {
  return props.channel?.members.find((m) => m.agent_id === agentId) || null
}
function isMember(agentId: number): boolean { return Boolean(memberRecord(agentId)) }

async function toggleAutoReply(agent: AgentOut) {
  if (!props.channel) return
  const rec = memberRecord(agent.id)
  if (!rec) return
  loading.value = true
  errorMsg.value = ''
  try {
    await channelApi.updateMember(props.channel.id, agent.id, !rec.auto_reply)
    emit('updated', !rec.auto_reply ? i18nText("chat.0036", { 0: agent.handle }) : i18nText("chat.0037", { 0: agent.handle }))
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("chat.0038")
  } finally { loading.value = false }
}

async function createChannel() {
  loading.value = true
  errorMsg.value = ''
  try {
    const ch = await channelApi.create({ slug: slug.value.trim().toLowerCase(), name: name.value.trim(), topic: topic.value.trim(), max_hops: maxHops.value })
    await Promise.allSettled(initialMemberIds.value.map((aid) => channelApi.addMember(ch.id, aid, true)))
    emit('updated', i18nText("chat.0039", { 0: ch.name, "1": initialMemberIds.value.length ? i18nText("chat.0240", { 0: initialMemberIds.value.length }) : '' }), ch.id)
    emit('close')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("chat.0040")
  } finally { loading.value = false }
}

async function toggleMember(agent: AgentOut) {
  if (!props.channel) return
  loading.value = true
  errorMsg.value = ''
  try {
    if (isMember(agent.id)) {
      await channelApi.removeMember(props.channel.id, agent.id)
      emit('updated', i18nText("chat.0041", { 0: agent.handle, "1": props.channel.name }))
    } else {
      await channelApi.addMember(props.channel.id, agent.id, true)
      emit('updated', i18nText("chat.0042", { 0: agent.handle, "1": props.channel.name }))
    }
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("chat.0043")
  } finally { loading.value = false }
}
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-4 z-50 animate-fade">
    <div class="w-full rounded-2xl bg-white shadow-[0_20px_50px_rgba(0,0,0,0.12)] border border-[#EAEAEF] overflow-hidden animate-popover" :class="mode === 'members' ? 'max-w-lg' : 'max-w-md'">
      <div class="px-5 py-4 border-b border-[#EAEAEF] flex items-center justify-between gap-3">
        <div class="min-w-0">
          <h2 class="text-[15px] font-semibold text-[#111113] truncate">
            {{ mode === 'create' ? $t('chat.0044') : $t('chat.0045', { 0: channel?.name || '' }) }}
          </h2>
          <p v-if="mode === 'members'" class="text-[11px] text-[#8A8A93] mt-0.5">{{ $t('chat.0046') }}{{ channel?.members.length || 0 }} / {{ agents.length }}{{ $t('chat.0047') }}</p>
        </div>
        <button type="button" :title="$t('vm.0037')" :aria-label="$t('common.1183')" class="w-10 h-10 rounded-lg pressable text-[#52525B] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center" @click="emit('close')">
          <X class="w-4 h-4" />
        </button>
      </div>

      <form v-if="mode === 'create'" class="p-5 space-y-3 text-xs" @submit.prevent="createChannel">
        <div class="space-y-1">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0048') }}</label>
          <input v-model="slug" required placeholder="dev-team" class="w-full px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
        </div>
        <div class="space-y-1">
          <label class="text-[#52525B] font-medium">{{ $t('chat.0049') }}</label>
          <input v-model="name" required :placeholder="$t('common.1229')" class="w-full px-3 py-2 rounded-xl border text-[16px] sm:text-[14px] bg-white focus:outline-none focus:border-[#18181B]" :class="duplicateName ? 'border-[#B45309]' : 'border-[#EAEAEF]'" />
          <p v-if="duplicateName" class="text-[11px] text-[#B45309]">{{ $t('chat.0050') }}{{ name.trim() }}{{ $t('chat.0051') }}</p>
        </div>
        <div class="grid grid-cols-3 gap-3">
          <div class="col-span-2 space-y-1">
            <label class="text-[#52525B] font-medium">{{ $t('chat.0052') }}</label>
            <input v-model="topic" :placeholder="$t('common.1276')" class="w-full px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
          </div>
          <div class="space-y-1">
            <label class="text-[#52525B] font-medium">{{ $t('chat.0053') }}</label>
            <input v-model.number="maxHops" type="number" min="1" max="50" class="w-full px-3 py-2 rounded-xl border border-[#EAEAEF] bg-white text-[16px] sm:text-[14px] focus:outline-none focus:border-[#18181B]" />
          </div>
        </div>
        <div v-if="agents.length > 0" class="space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <label class="text-[#52525B] font-medium">{{ $t('chat.0054') }}{{ initialMemberIds.length }}）</label>
            <div class="flex gap-1.5 shrink-0">
              <button type="button" class="min-h-10 px-2 rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] text-[11px] text-[#111113]" @click="selectAllMembers">{{ $t('chat.0055') }}</button>
              <button type="button" class="min-h-10 px-2 rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] text-[11px] text-[#111113]" @click="clearMembers">{{ $t('chat.0056') }}</button>
            </div>
          </div>
          <div class="flex flex-wrap gap-1.5">
            <button v-for="a in sortedAgents" :key="a.id" type="button" class="min-h-10 px-2.5 py-1 rounded-full border text-[11px] transition inline-flex items-center gap-1.5" :class="initialMemberIds.includes(a.id) ? 'bg-[#18181B] border-[#18181B] text-white font-medium' : 'bg-[#FAFAFB] border-[#EAEAEF] text-[#52525B] hover:border-[#18181B]'" @click="toggleInitialMember(a.id)">
              <span class="w-1.5 h-1.5 rounded-full shrink-0" :class="agentStatusMeta(a.status).dotClass" />
              <span>{{ a.display_name }} (@{{ a.handle }})</span>
            </button>
          </div>
        </div>
        <p v-if="errorMsg" class="text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] px-3 py-2 rounded-lg">{{ errorMsg }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="min-h-10 px-3.5 rounded-xl bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113]" @click="emit('close')">{{ $t('agents.0048') }}</button>
          <button type="submit" :disabled="loading" class="min-h-10 px-4 rounded-xl bg-[#18181B] hover:bg-[#27272A] text-white font-medium disabled:opacity-50">{{ $t('chat.0057') }}</button>
        </div>
      </form>

      <div v-else class="p-4 space-y-3 text-xs max-h-[75vh] overflow-y-auto feishu-scroll">
        <form class="p-3 rounded-xl bg-[#FAFAFB] border border-[#EAEAEF] space-y-2.5" @submit.prevent="saveChannelMeta">
          <div class="font-medium text-[#111113]">{{ $t('chat.0058') }}</div>
          <div class="grid grid-cols-3 gap-2">
            <div class="col-span-2 space-y-1">
              <label class="text-[11px] text-[#52525B]">{{ $t('chat.0049') }}</label>
              <input v-model="name" :placeholder="$t('chat.0049')" class="w-full px-2.5 py-1.5 rounded-lg border border-[#EAEAEF] bg-white text-[16px] sm:text-xs focus:outline-none focus:border-[#18181B]" />
            </div>
            <div class="space-y-1">
              <label class="text-[11px] text-[#52525B]">{{ $t('chat.0059') }}</label>
              <input v-model.number="maxHops" type="number" min="1" max="50" class="w-full px-2.5 py-1.5 rounded-lg border border-[#EAEAEF] bg-white text-[16px] sm:text-xs focus:outline-none focus:border-[#18181B]" />
            </div>
          </div>
          <div class="flex items-center gap-1.5 flex-wrap">
            <span class="text-[11px] text-[#8A8A93]">{{ $t('chat.0060') }}</span>
            <button v-for="n in [2, 6, 12, 20, 50]" :key="n" type="button" class="min-h-10 sm:min-h-0 px-2 py-0.5 rounded-full text-[11px] border transition" :class="maxHops === n ? 'bg-[#18181B] border-[#18181B] text-white font-medium' : 'bg-white border-[#EAEAEF] text-[#52525B] hover:border-[#18181B]'" @click="maxHops = n">{{ n }}{{ $t('agents.0160') }}</button>
          </div>
          <div class="flex gap-2">
            <input v-model="topic" :placeholder="$t('chat.0244')" class="flex-1 min-w-0 px-2.5 py-1.5 rounded-lg border border-[#EAEAEF] bg-white text-[16px] sm:text-xs focus:outline-none focus:border-[#18181B]" />
            <button type="submit" :disabled="loading" class="min-h-10 px-3 rounded-xl bg-[#18181B] hover:bg-[#27272A] text-white font-medium shrink-0 disabled:opacity-50">{{ $t('chat.0061') }}</button>
          </div>
        </form>
        <div class="flex items-center justify-between px-0.5">
          <span class="font-medium text-[#52525B]">{{ $t('chat.0062') }}</span>
          <span class="text-[11px] text-[#8A8A93]">{{ channel?.members.length || 0 }}{{ $t('chat.0063') }}</span>
        </div>
        <p v-if="errorMsg" class="text-[#DC2626] bg-[#FEF2F2] border border-[#FECACA] px-3 py-2 rounded-lg">{{ errorMsg }}</p>
        <div v-if="agents.length === 0" class="py-8 text-center text-[#8A8A93]">{{ $t('chat.0064') }}</div>
        <div v-for="a in orderedMemberAgents" :key="a.id" class="flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl border transition" :class="isMember(a.id) ? 'border-[#EAEAEF] bg-white' : 'border-[#F1F1F3] bg-[#FCFCFD]'">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="relative w-8 h-8 rounded-full bg-[#F4F4F5] text-[#52525B] text-[11px] font-semibold flex items-center justify-center shrink-0">
              {{ a.display_name.slice(0, 1).toUpperCase() }}
              <span class="absolute -right-0.5 -bottom-0.5 w-2.5 h-2.5 rounded-full ring-2 ring-white" :class="agentStatusMeta(a.status).dotClass" />
            </span>
            <div class="min-w-0">
              <div class="flex items-center gap-1.5 min-w-0">
                <span class="font-medium text-[#111113] truncate">{{ a.display_name }}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded shrink-0" :class="a.role === 'coordinator' ? 'bg-[#EFF4FF] text-[#3370FF] font-medium' : 'bg-[#F4F4F5] text-[#71717A]'">{{ agentRoleLabel(a.role) }}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded-full shrink-0" :class="isMember(a.id) ? 'bg-[#EBF2EE] text-[#1F4A37]' : 'bg-[#F4F4F5] text-[#8A8A93]'">{{ isMember(a.id) ? $t('chat.0046') : $t('chat.0065') }}</span>
              </div>
              <div class="text-[11px] text-[#8A8A93] truncate mt-0.5">@{{ a.handle }} · {{ agentStatusMeta(a.status).label }}</div>
            </div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <button v-if="isMember(a.id)" :disabled="loading" :title="memberRecord(a.id)?.auto_reply ? $t('chat.0068') : $t('chat.0069')" class="min-h-10 px-2 rounded-lg text-[11px] font-medium border transition" :class="memberRecord(a.id)?.auto_reply ? 'border-[#18181B] bg-[#F4F4F5] text-[#111113]' : 'border-[#EAEAEF] bg-[#FAFAFB] text-[#8A8A93]'" @click="toggleAutoReply(a)">
              {{ memberRecord(a.id)?.auto_reply ? $t('chat.0066') : $t('chat.0067') }}
            </button>
            <button :disabled="loading" class="min-h-10 px-2.5 rounded-lg font-medium inline-flex items-center gap-1 shrink-0 whitespace-nowrap" :class="isMember(a.id) ? 'border border-[#EAEAEF] text-[#52525B] hover:text-[#DC2626] hover:border-[#FECACA]' : 'bg-[#18181B] hover:bg-[#27272A] text-white'" @click="toggleMember(a)">
              <UserMinus v-if="isMember(a.id)" class="w-3.5 h-3.5" /><UserPlus v-else class="w-3.5 h-3.5" />
              {{ isMember(a.id) ? $t('chat.0070') : $t('chat.0071') }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
