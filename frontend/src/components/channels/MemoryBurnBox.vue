<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Flame, CheckSquare, Square, ChevronDown, ChevronRight } from 'lucide-vue-next'
import { channelApi } from '@/api/channels'
import { ApiError } from '@/api/client'
import type { AgentOut, ContextItemOut } from '@/types/muse'

const props = defineProps<{
  channelId: number | null
  pinnedItems: ContextItemOut[]
  hasSummary: boolean
  agents: AgentOut[]
}>()

const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void }>()

const open = ref(false)
const burning = ref(false)
const confirming = ref(false)
const selectedItemIds = ref<number[]>([])
const includeSummary = ref(true)
const selectedAgentIds = ref<number[]>([])
const targetFile = ref<'MEMORY.md' | 'USER.md'>('MEMORY.md')
const backupBeforeBurn = ref(true)

const directAgents = computed(() => props.agents.filter((a) => a.transport === 'muse_direct' && a.has_muse_cookie))

watch([open, () => props.pinnedItems.length, () => directAgents.value.length], () => {
  if (!open.value) { confirming.value = false; return }
  if (selectedItemIds.value.length === 0 && props.pinnedItems.length > 0) {
    selectedItemIds.value = props.pinnedItems.map((i) => i.id)
  }
  if (selectedAgentIds.value.length === 0 && directAgents.value.length > 0) {
    selectedAgentIds.value = directAgents.value.map((a) => a.id)
  }
})

function toggleId(list: number[], id: number): number[] {
  return list.includes(id) ? list.filter((x) => x !== id) : [...list, id]
}

function selectAllItems() {
  selectedItemIds.value = props.pinnedItems.map((i) => i.id)
  includeSummary.value = props.hasSummary
}

function requestBurn() {
  if (!props.channelId || burning.value) return
  if (!selectedItemIds.value.length && !(includeSummary.value && props.hasSummary)) {
    emit('toast', { text: i18nText("chat.0072"), tone: 'error' })
    return
  }
  if (!selectedAgentIds.value.length) {
    emit('toast', { text: i18nText("chat.0073"), tone: 'error' })
    return
  }
  confirming.value = true
}

async function runBurn() {
  if (!props.channelId || burning.value) return
  burning.value = true
  try {
    const res = await channelApi.burnMemory(props.channelId, {
      item_ids: selectedItemIds.value,
      include_summary: includeSummary.value && props.hasSummary,
      agent_ids: selectedAgentIds.value,
      target_file: targetFile.value,
      backup_before_burn: backupBeforeBurn.value,
    })
    const ok = res.burned_agent_ids.length
    const fail = res.failed.length
    const bk = res.backups?.length ? i18nText("chat.0074", { 0: res.backups.length }) : ''
    emit('toast', {
      text: i18nText("chat.0075", { 0: res.item_count, "1": ok, "2": res.target_file, "3": bk }) + (fail ? i18nText("agents.0595", { 0: fail }) : ''),
      tone: fail ? 'info' : 'success',
    })
    confirming.value = false
    open.value = false
  } catch (err) {
    confirming.value = false
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("chat.0076"), tone: 'error' })
  } finally {
    burning.value = false
  }
}
</script>

<template>
  <div v-if="directAgents.length > 0" class="rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] overflow-hidden">
    <button type="button" class="w-full min-h-10 px-3 py-2 flex items-center justify-between gap-2 text-left" @click="open = !open">
      <span class="font-semibold text-[#111113] inline-flex items-center gap-1.5">
        <Flame class="w-3.5 h-3.5 text-[#52525B]" />{{ $t('chat.0077') }}</span>
      <ChevronDown v-if="open" class="w-3.5 h-3.5 text-[#52525B]" />
      <ChevronRight v-else class="w-3.5 h-3.5 text-[#52525B]" />
    </button>

    <div v-if="open" class="px-3 pb-3 pt-1.5 border-t border-[#EAEAEF] space-y-2.5 text-[11px]">
      <div class="flex items-center justify-between gap-2">
        <span class="text-[#52525B] font-medium">{{ $t('chat.0078') }}</span>
        <button type="button" class="min-h-10 sm:min-h-0 text-[#111113] underline underline-offset-2" @click="selectAllItems">{{ $t('chat.0055') }}</button>
      </div>
      <div class="space-y-1 max-h-28 overflow-y-auto feishu-scroll">
        <label v-for="item in pinnedItems" :key="item.id" class="flex items-start gap-1.5 cursor-pointer text-[#111113]">
          <input type="checkbox" :checked="selectedItemIds.includes(item.id)" class="mt-0.5" @change="selectedItemIds = toggleId(selectedItemIds, item.id)" />
          <span class="line-clamp-1">{{ item.content }}</span>
        </label>
        <label v-if="hasSummary" class="flex items-center gap-1.5 cursor-pointer text-[#111113] font-medium">
          <input v-model="includeSummary" type="checkbox" />
          <span>{{ $t('chat.0079') }}</span>
        </label>
        <p v-if="!pinnedItems.length && !hasSummary" class="text-[#8A8A93]">{{ $t('chat.0080') }}</p>
      </div>

      <div class="space-y-1">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[#52525B] font-medium">{{ $t('chat.0081') }}</span>
          <select v-model="targetFile" class="border border-[#EAEAEF] rounded-lg px-1.5 py-0.5 bg-white text-[10px]">
            <option value="MEMORY.md">MEMORY.md</option>
            <option value="USER.md">USER.md</option>
          </select>
        </div>
        <div class="flex flex-wrap gap-1.5">
          <button v-for="a in directAgents" :key="a.id" type="button" class="min-h-10 px-2 py-0.5 rounded-full border inline-flex items-center gap-1 transition" :class="selectedAgentIds.includes(a.id) ? 'bg-[#18181B] border-[#18181B] text-white font-medium' : 'bg-white border-[#EAEAEF] text-[#52525B]'" @click="selectedAgentIds = toggleId(selectedAgentIds, a.id)">
            <CheckSquare v-if="selectedAgentIds.includes(a.id)" class="w-3 h-3" /><Square v-else class="w-3 h-3" />
            {{ a.display_name }}
          </button>
        </div>
      </div>

      <label class="flex items-center gap-1.5 cursor-pointer text-[#52525B]">
        <input v-model="backupBeforeBurn" type="checkbox" />
        <span>{{ $t('chat.0082') }}<code class="px-1 bg-white rounded border border-[#EAEAEF]">your_files/backups/</code></span>
      </label>

      <button v-if="!confirming" type="button" :disabled="burning" class="w-full min-h-10 py-1.5 rounded-lg bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium" @click="requestBurn">
        {{ burning ? $t('chat.0083') : $t('chat.0084', { 0: selectedAgentIds.length, "1": targetFile }) }}
      </button>
      <div v-else class="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-2.5 space-y-1.5">
        <p class="font-medium text-[#DC2626]">{{ $t('chat.0085') }}</p>
        <p class="text-[#52525B] leading-relaxed">{{ $t('chat.0086') }}{{ selectedItemIds.length }}{{ $t('chat.0087') }}{{ includeSummary && hasSummary ? $t('chat.0088') : '' }}{{ $t('chat.0089') }}{{ selectedAgentIds.length }}{{ $t('chat.0090') }}{{ targetFile }}{{ $t('chat.0091') }}</p>
        <div class="flex gap-1.5">
          <button type="button" class="min-h-10 flex-1 rounded-lg border border-[#EAEAEF] bg-white text-[#111113]" @click="confirming = false">{{ $t('chat.0092') }}</button>
          <button type="button" :disabled="burning" class="min-h-10 flex-1 rounded-lg bg-[#18181B] text-white font-medium disabled:opacity-50" @click="runBurn">{{ burning ? $t('chat.0083') : $t('chat.0093') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>
