<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Users, FileText, Flame, RefreshCw, X, Sparkles } from 'lucide-vue-next'
import { workspaceApi } from '@/api/workspace'
import { ApiError } from '@/api/client'
import type { AgentOut } from '@/types/muse'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; agents: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const DEFAULT_RULES_MD = i18nText("agents.0586")

const activeTab = ref<'USER.md' | 'AGENTS.md'>('USER.md')
const callName = ref('')
const timezone = ref(i18nText("agents.0587"))
const preference = ref(i18nText("agents.0588"))
const userContent = ref('')
const rulesContent = ref(DEFAULT_RULES_MD)
const selectedIds = ref<number[]>([])
const backupBeforeBurn = ref(true)
const loadingSample = ref(false)
const burning = ref(false)
let sampleSeq = 0

const directAgents = computed(() => props.agents.filter((a) => a.transport === 'muse_direct' && a.has_muse_cookie))
const currentContent = computed({
  get: () => (activeTab.value === 'USER.md' ? userContent.value : rulesContent.value),
  set: (v: string) => {
    if (activeTab.value === 'USER.md') userContent.value = v
    else rulesContent.value = v
  },
})

function applyUserTemplate() {
  const name = callName.value.trim() || i18nText("agents.0589")
  userContent.value = `# About Your Human\n\n- **Name:** ${name}\n- **What to call them:** ${name}\n- **Timezone:** ${timezone.value.trim() || 'Asia/Shanghai'}\n- **Preferences:** ${preference.value.trim() || i18nText("agents.0590")}\n`
}

function toggleAgent(id: number) {
  selectedIds.value = selectedIds.value.includes(id)
    ? selectedIds.value.filter((x) => x !== id)
    : [...selectedIds.value, id]
}

async function loadFromFirstVm() {
  const first = directAgents.value[0]
  if (!first || loadingSample.value) return
  const seq = ++sampleSeq
  loadingSample.value = true
  try {
    const res = await workspaceApi.readFiles(first.id)
    if (seq !== sampleSeq) return
    if (res.files?.['USER.md'] && !userContent.value.trim()) userContent.value = res.files['USER.md']
    if (res.files?.['AGENTS.md']?.trim()) rulesContent.value = res.files['AGENTS.md']
    emit('toast', { text: i18nText("agents.0591", { 0: first.handle }), tone: 'info' })
  } catch (err) {
    if (seq !== sampleSeq) return
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("agents.0592"), tone: 'error' })
  } finally {
    if (seq === sampleSeq) loadingSample.value = false
  }
}

async function burnFleetFile() {
  if (burning.value || !selectedIds.value.length) return
  if (!currentContent.value.trim()) {
    emit('toast', { text: i18nText("agents.0593", { 0: activeTab.value }), tone: 'error' })
    return
  }
  burning.value = true
  try {
    const res = await workspaceApi.syncUserProfile(currentContent.value, {
      target_file: activeTab.value,
      backup_before_burn: backupBeforeBurn.value,
      agent_ids: selectedIds.value,
    })
    const bakNote = res.backups?.length ? i18nText("agents.0594", { 0: res.backups.length }) : ''
    const failNote = res.failed.length ? i18nText("agents.0595", { 0: res.failed.length }) : ''
    emit('toast', {
      text: i18nText("agents.0596", { 0: activeTab.value, "1": res.synced_agent_ids.length, "2": bakNote, "3": failNote }),
      tone: res.failed.length ? 'info' : 'success',
    })
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("agents.0597"), tone: 'error' })
  } finally {
    burning.value = false
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) return
    selectedIds.value = directAgents.value.map((a) => a.id)
    if (!userContent.value.trim()) applyUserTemplate()
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="open" ref="dialogRoot" class="fixed inset-0 bg-black/50 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-4 z-50 animate-fade" @click.self="emit('close')">
    <div class="w-full max-w-[760px] h-[100dvh] sm:h-[82vh] rounded-none sm:rounded-2xl bg-white shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-4 py-3 border-b border-[#F1F1F3] flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#F4F4F5] text-[#2563EB] flex items-center justify-center shrink-0"><Users class="w-4 h-4" /></div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113]">{{ $t('agents.0598') }}</h2>
            <p class="text-[11px] text-[#8A8A93] truncate">{{ $t('agents.0599') }}</p>
          </div>
        </div>
        <button :title="$t('vm.0037')" class="h-10 w-10 rounded-lg bg-[#F4F4F5] hover:bg-[#E5E6EB] text-[#52525B] flex items-center justify-center shrink-0 pressable" @click="emit('close')" :aria-label="$t('vm.0037')"><X class="w-4 h-4" /></button>
      </div>

      <div class="px-4 py-2 border-b border-[#F1F1F3] bg-[#F7F7F8] flex items-center justify-between gap-2 flex-wrap text-xs shrink-0">
        <div class="flex items-center gap-1.5">
          <button class="min-h-10 px-3 py-1.5 rounded-md font-medium inline-flex items-center gap-1" :class="activeTab === 'USER.md' ? 'bg-[#18181B] text-white' : 'bg-white border border-[#EAEAEF] text-[#52525B]'" @click="activeTab = 'USER.md'">
            <Users class="w-3.5 h-3.5" />{{ $t('agents.0600') }}</button>
          <button class="min-h-10 px-3 py-1.5 rounded-md font-medium inline-flex items-center gap-1" :class="activeTab === 'AGENTS.md' ? 'bg-[#18181B] text-white' : 'bg-white border border-[#EAEAEF] text-[#52525B]'" @click="activeTab = 'AGENTS.md'">
            <FileText class="w-3.5 h-3.5" />{{ $t('agents.0601') }}</button>
        </div>
        <button :disabled="loadingSample || !directAgents.length" class="min-h-10 px-2.5 py-1 rounded text-[#2563EB] hover:bg-[#F4F4F5] disabled:opacity-40 inline-flex items-center gap-1" @click="loadFromFirstVm">
          <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loadingSample }" />{{ $t('agents.0602') }}</button>
      </div>

      <div v-if="activeTab === 'USER.md'" class="px-4 py-2.5 border-b border-[#F1F1F3] bg-[#F7F7F8] flex flex-wrap items-center gap-2 text-xs shrink-0">
        <input v-model="callName" type="text" :placeholder="$t('agents.0901')" class="min-h-10 w-44 px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]" />
        <input v-model="timezone" type="text" :placeholder="$t('common.0424')" class="min-h-10 w-44 px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]" />
        <input v-model="preference" type="text" :placeholder="$t('common.0448')" class="min-h-10 flex-1 min-w-[160px] px-2.5 py-1.5 rounded-md border border-[#EAEAEF] bg-white focus:outline-none focus:border-[#2563EB]" />
        <button type="button" class="min-h-10 px-2.5 py-1.5 rounded-md bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#2563EB] font-medium inline-flex items-center gap-1 shrink-0" @click="applyUserTemplate">
          <Sparkles class="w-3.5 h-3.5" />{{ $t('agents.0603') }}</button>
      </div>

      <textarea
        v-model="currentContent"
        class="flex-1 w-full p-4 font-mono text-[13px] leading-relaxed text-[#111113] bg-white focus:outline-none resize-none feishu-scroll"
        :placeholder="$t('agents.0604', { 0: activeTab })"
      />

      <div class="px-4 py-3 border-t border-[#F1F1F3] bg-[#F7F7F8] space-y-2.5 text-xs shrink-0">
        <div class="flex items-center gap-1.5 flex-wrap">
          <span class="text-[#52525B] shrink-0 tabular-nums">{{ $t('agents.0605') }}{{ selectedIds.length }}/{{ directAgents.length }}）：</span>
          <span v-if="!directAgents.length" class="text-[#8A8A93]">{{ $t('agents.0606') }}</span>
          <button
            v-for="a in directAgents"
            :key="a.id"
            type="button"
            class="min-h-10 px-3 py-0.5 rounded-full border transition"
            :class="selectedIds.includes(a.id) ? 'bg-[#F4F4F5] border-[#2563EB] text-[#2563EB] font-medium' : 'bg-white border-[#EAEAEF] text-[#8A8A93]'"
            @click="toggleAgent(a.id)"
          >
            @{{ a.handle }}
          </button>
        </div>
        <div class="flex items-center justify-between gap-2 flex-wrap">
          <label class="inline-flex items-center gap-1.5 text-[#52525B] cursor-pointer select-none">
            <input v-model="backupBeforeBurn" type="checkbox" class="rounded accent-[#18181B]" />
            <span>{{ $t('agents.0607') }}</span>
          </label>
          <button
            :disabled="burning || !selectedIds.length"
            class="min-h-10 px-4 py-1.5 rounded-lg bg-[#18181B] hover:bg-[#27272A] disabled:opacity-50 text-white font-medium inline-flex items-center gap-1.5 shadow-sm tabular-nums"
            @click="burnFleetFile"
          >
            <Flame class="w-3.5 h-3.5" />{{ burning ? $t('agents.0608') : $t('agents.0609', { 0: activeTab, "1": selectedIds.length }) }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
