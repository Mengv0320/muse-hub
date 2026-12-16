<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { Brain, FolderOpen, History, Save, RefreshCw, Users, X } from 'lucide-vue-next'
import { workspaceApi } from '@/api/workspace'
import WorkspaceHistoryPane from '@/components/agents/WorkspaceHistoryPane.vue'
import SoulToolsBar from './SoulToolsBar.vue'
import VmFilesBrowserPane from './VmFilesBrowserPane.vue'
import { ApiError } from '@/api/client'
import type { AgentOut } from '@/types/muse'

const PERSONA_FILES = ['SOUL.md', 'IDENTITY.md', 'USER.md', 'AGENTS.md', 'MEMORY.md'] as const

const props = defineProps<{ agent: AgentOut | null }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'saved', msg: string): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => Boolean(props.agent), root: () => dialogRoot.value, dismiss: () => { void closeModal() } })

const tab = ref<'persona' | 'files'>('persona')
const activeFile = ref<string>('SOUL.md')
const filesMap = ref<Record<string, string>>({})
const originalFilesMap = ref<Record<string, string>>({})
const loadingPersona = ref(false)
const saving = ref(false)
const savedFlash = ref(false)
const syncingAll = ref(false)
const errMsg = ref('')
const historyOpen = ref(false)
const personaLoaded = ref(false)
let loadSeq = 0

const personaDirty = computed(() => (filesMap.value[activeFile.value] ?? '') !== (originalFilesMap.value[activeFile.value] ?? ''))

async function loadPersona() {
  const agent = props.agent
  if (!agent) return
  const seq = ++loadSeq
  loadingPersona.value = true
  errMsg.value = ''
  try {
    const res = await workspaceApi.readFiles(agent.id)
    if (seq !== loadSeq || props.agent?.id !== agent.id) return
    filesMap.value = res.files || {}
    originalFilesMap.value = { ...(res.files || {}) }
    personaLoaded.value = true
  } catch (err) {
    if (seq !== loadSeq || props.agent?.id !== agent.id) return
    errMsg.value = err instanceof ApiError ? err.message : i18nText("vm.0187")
  } finally {
    if (seq === loadSeq) loadingPersona.value = false
  }
}

async function saveCurrentFile() {
  if (!props.agent || saving.value) return
  const agentId = props.agent.id
  const file = activeFile.value
  const content = filesMap.value[file] ?? ''
  saving.value = true
  try {
    await workspaceApi.writeFiles(agentId, { [file]: content })
    if (props.agent?.id !== agentId || activeFile.value !== file) return
    originalFilesMap.value = { ...originalFilesMap.value, [file]: content }
    emit('saved', i18nText("vm.0188", { 0: file, "1": props.agent.handle }))
    savedFlash.value = true
    window.setTimeout(() => { savedFlash.value = false }, 1800)
  } catch (err) {
    if (props.agent?.id !== agentId) return
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("vm.0189"), tone: 'error' })
  } finally {
    if (props.agent?.id === agentId) saving.value = false
  }
}

async function onHistoryRestored() {
  historyOpen.value = false
  await loadPersona()
}

async function syncUserToAll() {
  if (syncingAll.value) return
  syncingAll.value = true
  try {
    const res = await workspaceApi.syncUserProfile(filesMap.value['USER.md'] ?? '')
    const ok = res.synced_agent_ids.length
    const failed = res.failed.length
    if (!ok && failed) {
      emit('toast', { text: i18nText("vm.0190", { 0: failed }), tone: 'error' })
    } else if (!ok && !failed) {
      emit('toast', { text: i18nText("vm.0191"), tone: 'error' })
    } else if (failed) {
      emit('toast', { text: i18nText("vm.0192", { 0: ok, "1": failed }), tone: 'error' })
    } else {
      emit('toast', { text: i18nText("vm.0193", { 0: ok }), tone: 'success' })
    }
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("vm.0194"), tone: 'error' })
  } finally {
    syncingAll.value = false
  }
}

async function selectTab(next: 'persona' | 'files') {
  if (tab.value === next) return
  if (personaDirty.value && !await confirmDialog(i18nText("vm.0195"))) return
  tab.value = next
  if (next === 'persona' && !personaLoaded.value) void loadPersona()
}

async function selectFile(name: string) {
  if (name === activeFile.value) return
  if (personaDirty.value && !await confirmDialog(i18nText("vm.0196", { 0: activeFile.value }))) return
  activeFile.value = name
  historyOpen.value = false
}

async function closeModal() {
  if (saving.value || syncingAll.value) return
  if (personaDirty.value && !await confirmDialog(i18nText("vm.0197"))) return
  emit('close')
}

watch(
  () => props.agent?.id,
  (id) => {
    if (!id) return
    tab.value = 'persona'
    activeFile.value = 'SOUL.md'
    historyOpen.value = false
    filesMap.value = {}
    originalFilesMap.value = {}
    personaLoaded.value = false
    errMsg.value = ''
    loadPersona()
  },
  { immediate: true },
)
</script>

<template>
<div v-if="agent" ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('common.10159')" class="fixed inset-0 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-3 z-50 animate-fade" @click.self="closeModal">
    <div class="w-full max-w-[920px] h-[100dvh] sm:h-[86vh] rounded-none sm:rounded-2xl bg-white shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-4 py-3 border-b border-[#EAEAEF] flex items-center justify-between gap-2 shrink-0 flex-wrap">
        <div class="flex items-center gap-2 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#F4F4F6] text-[#18181B] flex items-center justify-center shrink-0"><Brain class="w-4 h-4" /></div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113] truncate">{{ agent.display_name }} (@{{ agent.handle }}{{ $t('vm.0198') }}</h2>
            <p class="text-[11px] text-[#8A8A93] truncate">{{ $t('vm.0199') }}</p>
          </div>
        </div>
        <div class="flex items-center gap-1.5 text-xs shrink-0">
          <button class="px-2.5 py-1.5 rounded-md font-medium inline-flex items-center gap-1" :class="tab === 'persona' ? 'bg-[#F4F4F6] text-[#18181B]' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="selectTab('persona')">
            <Brain class="w-3.5 h-3.5" />{{ $t('vm.0200') }}</button>
          <button class="px-2.5 py-1.5 rounded-md font-medium inline-flex items-center gap-1" :class="tab === 'files' ? 'bg-[#F4F4F6] text-[#18181B]' : 'text-[#52525B] hover:bg-[#F4F4F5]'" @click="selectTab('files')">
            <FolderOpen class="w-3.5 h-3.5" />{{ $t('vm.0201') }}</button>
          <button :title="$t('vm.0238')" :aria-label="$t('vm.0238')" class="p-1.5 rounded-md bg-[#F4F4F5] hover:bg-[#E4E4E7] text-[#52525B]" @click="closeModal"><X class="w-4 h-4" /></button>
        </div>
      </div>

      <!-- Tab 1: 原生灵魂文件读写 -->
      <div v-if="tab === 'persona'" class="flex-1 min-h-0 flex flex-col">
        <div class="px-4 py-2 border-b border-[#EAEAEF] bg-[#FAFAFB] flex items-center gap-1.5 overflow-x-auto shrink-0 text-xs">
          <button
            v-for="name in PERSONA_FILES"
            :key="name"
            class="px-2.5 py-1 rounded-md font-mono shrink-0 border transition"
            :class="activeFile === name ? 'bg-[#18181B] text-white border-[#18181B]' : 'bg-white text-[#52525B] border-[#EAEAEF] hover:border-[#18181B]'"
            @click="selectFile(name)"
          >
            {{ name }}
          </button>
          <button class="ml-auto px-2 py-1 rounded inline-flex items-center gap-1 shrink-0" :class="historyOpen ? 'bg-[#F4F4F6] text-[#18181B]' : 'text-[#18181B] hover:bg-[#F4F4F6]'" @click="historyOpen = !historyOpen">
            <History class="w-3 h-3" />{{ $t('vm.0202') }}</button>
          <button class="px-2 py-1 rounded text-[#18181B] hover:bg-[#F4F4F6] inline-flex items-center gap-1 shrink-0" :disabled="loadingPersona" @click="loadPersona">
            <RefreshCw class="w-3 h-3" :class="{ 'animate-spin': loadingPersona }" />{{ $t('vm.0203') }}</button>
        </div>

        <SoulToolsBar :agent="agent" :file="activeFile" :draft="filesMap[activeFile] ?? ''" :original="originalFilesMap[activeFile] ?? ''" :original-ready="personaLoaded" @toast="emit('toast', $event)" />
        <div v-if="errMsg" class="px-4 py-2 bg-[#FEF2F2] text-[#B42318] text-xs">{{ errMsg }}</div>
        <div v-if="loadingPersona" class="flex-1 flex items-center justify-center text-xs text-[#8A8A93] gap-2">
          <RefreshCw class="w-4 h-4 animate-spin text-[#18181B]" />{{ $t('vm.0204') }}</div>
        <textarea
          v-else-if="!historyOpen"
          v-model="filesMap[activeFile]"
          class="flex-1 w-full p-4 font-mono text-[14px] sm:text-[13px] leading-relaxed text-[#111113] bg-white focus:outline-none resize-none feishu-scroll"
          :placeholder="$t('vm.0205', { 0: activeFile })"
        />

        <div v-else class="flex-1 min-h-0 p-3 bg-[#FAFAFB]">
          <WorkspaceHistoryPane :agent-id="agent.id" :filename="activeFile" @toast="emit('toast', $event)" @restored="onHistoryRestored" />
        </div>
        <div class="px-4 py-2.5 border-t border-[#EAEAEF] bg-[#FAFAFB] flex items-center justify-between gap-2 flex-wrap text-xs shrink-0">
          <span class="text-[#8A8A93]">{{ activeFile }} · {{ (filesMap[activeFile] || '').length }}{{ $t('vm.0096') }}<span v-if="personaDirty" class="text-[#B45309]">{{ $t('vm.0206') }}</span><span v-if="savedFlash" class="text-[#16A34A] dark:text-[#4ADE80]">{{ $t('vm.0207') }}</span></span>
          <div class="flex items-center gap-2">
            <button
              v-if="activeFile === 'USER.md'"
              :disabled="syncingAll || loadingPersona"
              class="px-3 py-1.5 rounded-md border border-[#18181B] text-[#18181B] hover:bg-[#F4F4F6] disabled:opacity-50 font-medium inline-flex items-center gap-1"
              @click="syncUserToAll"
            >
              <Users class="w-3.5 h-3.5" />{{ syncingAll ? $t('roles.0212') : $t('vm.0208') }}
            </button>
            <button
              :disabled="saving || loadingPersona"
              class="px-3.5 py-1.5 rounded-md bg-[#18181B] hover:bg-[#2A2A2E] disabled:opacity-50 text-white font-medium inline-flex items-center gap-1"
              @click="saveCurrentFile"
            >
              <Save class="w-3.5 h-3.5" />{{ saving ? $t('agents.0381') : $t('vm.0209', { 0: activeFile }) }}
            </button>
          </div>
        </div>
      </div>

      <!-- Tab 2: VM 文件浏览器（原生 fs 面板：预览/重命名/新建目录/上传/下载/删除） -->
      <VmFilesBrowserPane v-else :agent="agent" @toast="emit('toast', $event)" />
    </div>
  </div>
</template>
