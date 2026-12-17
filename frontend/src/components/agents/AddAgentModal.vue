<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, reactive, ref, toRefs, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { X, Globe, Trash2, Eye, Sparkles, Cpu, ChevronDown } from 'lucide-vue-next'
import { agentApi } from '@/api/agents'
import { ApiError } from '@/api/client'
import { getRolePresets, type RolePreset } from '@/constants/rolePresets'
import HandshakePromptCard from '@/components/agents/HandshakePromptCard.vue'
import HostedLlmSettingsPane from '@/components/agents/HostedLlmSettingsPane.vue'
import MuseDirectSessionSettings from '@/components/agents/MuseDirectSessionSettings.vue'
import type { AgentCreated, AgentOut, AgentTransport, ChannelOut } from '@/types/muse'
import { cleanCookie, useAgentCredentialForm } from './agentCredentialForm'
import { AGENT_HANDLE_RE, createAgentFormDefaults, normalizeAgentHandle, randomMuseHandle } from '@/composables/agentFormDefaults'
const props = defineProps<{ open: boolean; editingAgent: AgentOut | null; latestHandshakedAgentId: number | null; activeChannelId?: number | null; channels: ChannelOut[] }>()

const emit = defineEmits<{ (e: 'close'): void; (e: 'saved', msg: string): void; (e: 'openCloudLogin', agent: AgentOut): void }>()

const { handle, displayName, role, transport, modelId, llmBaseUrl, llmApiKey, systemPrompt, museCookie, museProxyUrl, museSessionId, sessionMode, proactiveTarget, proactiveChannelId, approvalPolicy } = toRefs(reactive(createAgentFormDefaults()))
const showDevModes = ref(false)
const selectedPresetKey = ref('')
const rolePresets = computed(() => getRolePresets())
const promptPreviewText = ref('')
const previewLoading = ref(false)
const { onCookiePaste, proxyError } = useAgentCredentialForm(museCookie, museProxyUrl)

const submitting = ref(false)
const errorMsg = ref('')
const createdResult = ref<AgentCreated | null>(null)
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!submitting.value) emit('close') } })

function genRandomHandle() {
  handle.value = randomMuseHandle()
  errorMsg.value = ''
}

const isHandshakeDone = computed(
  () => createdResult.value !== null && props.latestHandshakedAgentId === createdResult.value.id,
)

function applyPreset(preset: RolePreset) {
  selectedPresetKey.value = preset.key
  role.value = preset.role
  systemPrompt.value = preset.prompt
  if (!displayName.value.trim()) displayName.value = preset.defaultName
}

async function loadPromptPreview() {
  if (!props.editingAgent) return
  if (promptPreviewText.value) {
    promptPreviewText.value = ''
    return
  }
  previewLoading.value = true
  try {
    const res = await agentApi.promptPreview(props.editingAgent.id, props.activeChannelId || undefined)
    promptPreviewText.value = res.prompt
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("agents.0001")
  } finally {
    previewLoading.value = false
  }
}

async function removeCurrentAgent() {
  if (!props.editingAgent || submitting.value) return
  if (!await confirmDialog(i18nText("agents.0002", { 0: props.editingAgent.handle }))) return
  submitting.value = true
  try {
    await agentApi.remove(props.editingAgent.id)
    emit('saved', i18nText("agents.0003", { 0: props.editingAgent.handle }))
    emit('close')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : i18nText("agents.0004")
  } finally {
    submitting.value = false
  }
}

watch(() => [props.open, props.editingAgent], () => {
  errorMsg.value = ''; createdResult.value = null; showDevModes.value = false; selectedPresetKey.value = ''; promptPreviewText.value = ''
  const a = props.editingAgent
  handle.value = a?.handle ?? ''; displayName.value = a?.display_name ?? ''; role.value = a?.role || 'worker'; systemPrompt.value = a?.system_prompt || ''; transport.value = a?.transport ?? 'muse_direct'; modelId.value = a?.model_id || 'gpt-4o-mini'; llmBaseUrl.value = a?.llm_base_url || ''; llmApiKey.value = ''
  museCookie.value = ''; museProxyUrl.value = a?.muse_proxy_url || ''; museSessionId.value = a?.muse_session_id || ''; sessionMode.value = a?.session_mode || 'side_chat'; proactiveTarget.value = a?.proactive_target || 'dm'; proactiveChannelId.value = a?.proactive_channel_id ?? null; approvalPolicy.value = a?.approval_policy ?? 'manual'
})

async function submit() {
  errorMsg.value = ''
  if (proxyError.value) { errorMsg.value = proxyError.value; return }
  submitting.value = true
  try {
    if (props.editingAgent) {
      await agentApi.update(props.editingAgent.id, {
        display_name: displayName.value.trim() || props.editingAgent.display_name,
        role: role.value.trim() || props.editingAgent.role,
        system_prompt: systemPrompt.value.trim(),
        ...(props.editingAgent.transport === 'hosted' ? {
          model_id: modelId.value.trim() || 'default',
          llm_base_url: llmBaseUrl.value.trim() || null,
          ...(llmApiKey.value.trim() ? { llm_api_key: llmApiKey.value.trim() } : {}),
        } : {}),
        ...(props.editingAgent.transport === 'muse_direct' ? {
          session_mode: sessionMode.value,
          proactive_target: proactiveTarget.value,
          proactive_channel_id: proactiveTarget.value === 'selected' ? proactiveChannelId.value : null,
          muse_session_id: museSessionId.value.trim() || null,
        } : {}),
      })
      if (props.editingAgent.transport === 'muse_direct') {
        const body: Record<string, unknown> = {
          muse_proxy_url: museProxyUrl.value.trim() || null,
          muse_session_id: museSessionId.value.trim() || null,
          session_mode: sessionMode.value,
          proactive_target: proactiveTarget.value,
          proactive_channel_id: proactiveTarget.value === 'selected' ? proactiveChannelId.value : null,
          approval_policy: approvalPolicy.value,
        }
        if (cleanCookie(museCookie.value)) body.muse_cookie = cleanCookie(museCookie.value)
        await agentApi.updateMuseCredentials(props.editingAgent.id, body)
      }
      emit('saved', i18nText("agents.0005", { 0: props.editingAgent.handle }))
      emit('close')
      return
    }

    const rawHandle = handle.value.trim()
    const cleanHandle = rawHandle ? normalizeAgentHandle(rawHandle) : randomMuseHandle()
    if (!AGENT_HANDLE_RE.test(cleanHandle)) {
      errorMsg.value = i18nText("agents.0006")
      submitting.value = false
      return
    }
    handle.value = cleanHandle
    const payload: Record<string, unknown> = {
      handle: cleanHandle,
      display_name: displayName.value.trim() || cleanHandle,
      role: role.value.trim() || 'worker',
      transport: transport.value,
      system_prompt: systemPrompt.value.trim(),
      capabilities: ['chat', 'coding'],
    }
    if (transport.value === 'hosted') {
      payload.model_id = modelId.value.trim() || 'default'
      payload.llm_base_url = llmBaseUrl.value.trim() || null
      if (llmApiKey.value.trim()) payload.llm_api_key = llmApiKey.value.trim()
    } else if (transport.value === 'muse_direct') {
      payload.muse_cookie = cleanCookie(museCookie.value) || null
      payload.muse_proxy_url = museProxyUrl.value.trim() || null
      payload.muse_session_id = museSessionId.value.trim() || null
      payload.session_mode = sessionMode.value
      payload.proactive_target = proactiveTarget.value
      payload.proactive_channel_id = proactiveTarget.value === 'selected' ? proactiveChannelId.value : null
      payload.approval_policy = approvalPolicy.value
    }

    const res = await agentApi.create(payload)
    emit('saved', i18nText("agents.0007", { 0: res.handle }))
    if (transport.value.startsWith('external_')) createdResult.value = res
    else if (transport.value === 'muse_direct' && !cleanCookie(museCookie.value)) { emit('close'); emit('openCloudLogin', res) }
    else emit('close')
  } catch (err) { errorMsg.value = err instanceof ApiError ? err.message : i18nText("agents.0008") } finally { submitting.value = false }
}
</script>

<template>
  <div v-if="open" ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('common.0149')" class="fixed inset-0 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-3 z-50 animate-fade" @click.self="!submitting && emit('close')">
    <div class="w-full max-w-lg max-h-[92dvh] rounded-2xl bg-white shadow-2xl border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-5 py-3.5 border-b border-[#F1F1F3] flex items-center justify-between shrink-0">
        <div>
          <h2 class="text-[15px] font-semibold text-[#111113]">{{ editingAgent ? $t('agents.0009', { 0: editingAgent.handle }) : createdResult ? $t('agents.0010') : $t('agents.0011') }}</h2>
          <p class="text-xs text-[#8A8A93] mt-0.5">{{ editingAgent ? $t('agents.0012') : $t('agents.0013') }}</p>
        </div>
        <button type="button" :title="$t('vm.0037')" class="min-h-10 min-w-10 rounded-lg pressable text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] flex items-center justify-center" @click="!submitting && emit('close')" :aria-label="$t('vm.0037')"><X class="w-4 h-4" /></button>
      </div>
      <HandshakePromptCard v-if="createdResult" :created="createdResult" :handshake-done="isHandshakeDone" @close="emit('close')" />
      <form v-else class="min-h-0 flex-1 overflow-y-auto p-5 space-y-3 text-xs feishu-scroll" @submit.prevent="submit">
        <div v-if="!editingAgent" class="grid grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="block text-[#52525B] font-medium">{{ $t('agents.0014') }}</label>
            <div class="relative">
              <input v-model="handle" :placeholder="$t('agents.0891')" class="min-h-10 w-full pr-20 px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" />
              <button type="button" class="absolute right-1.5 top-1/2 -translate-y-1/2 inline-flex shrink-0 whitespace-nowrap min-h-10 items-center px-1 text-[11px] text-[#2563EB] hover:underline sm:min-h-0" @click="genRandomHandle">{{ $t('agents.0015') }}</button>
            </div>
          </div>
          <div class="space-y-1">
            <label class="text-[#52525B] font-medium">{{ $t('agents.0016') }}</label>
            <input v-model="displayName" required :placeholder="$t('agents.0892')" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" />
          </div>
        </div>
        <div v-else class="grid grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="text-[#52525B] font-medium">{{ $t('agents.0016') }}</label>
            <input v-model="displayName" required :placeholder="$t('agents.0893')" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" />
          </div>
          <div class="space-y-1">
            <label class="text-[#52525B] font-medium">{{ $t('agents.0017') }}</label>
            <input v-model="role" :placeholder="$t('agents.0894')" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" />
          </div>
        </div>

        <div v-if="!editingAgent" class="space-y-2">
          <label class="text-[#52525B] font-medium">{{ $t('agents.0018') }}</label>
          <div class="grid grid-cols-2 gap-2.5">
            <button type="button" class="p-2.5 rounded-lg border text-left transition space-y-1" :class="transport === 'muse_direct' ? 'border-[#2563EB] bg-[#F4F4F5]/70 ring-1 ring-[#18181B]' : 'border-[#EAEAEF] hover:bg-[#F7F7F8]'" @click="transport = 'muse_direct'">
              <div class="flex items-center gap-1.5 font-semibold text-[#111113]"><Sparkles class="w-3.5 h-3.5 text-[#2563EB]" />{{ $t('agents.0019') }}</div>
              <div class="text-[11px] text-[#52525B]">{{ $t('agents.0020') }}</div>
            </button>
            <button type="button" class="p-2.5 rounded-lg border text-left transition space-y-1" :class="transport === 'hosted' ? 'border-[#2563EB] bg-[#F4F4F5]/70 ring-1 ring-[#18181B]' : 'border-[#EAEAEF] hover:bg-[#F7F7F8]'" @click="transport = 'hosted'">
              <div class="flex items-center gap-1.5 font-semibold text-[#111113]"><Cpu class="w-3.5 h-3.5 text-[#10B981]" />{{ $t('agents.0904') }}</div>
              <div class="text-[11px] text-[#52525B]">{{ $t('agents.0905') }}</div>
            </button>
          </div>
          <button type="button" class="inline-flex min-h-10 items-center gap-1 text-[11px] text-[#8A8A93] hover:text-[#2563EB] sm:min-h-0" @click="showDevModes = !showDevModes">
            <ChevronDown class="w-3 h-3 transition-transform" :class="{ 'rotate-180': showDevModes }" />{{ $t('agents.0023') }}</button>
          <div v-if="showDevModes" class="grid grid-cols-2 gap-2 pt-0.5">
            <button type="button" class="min-h-10 px-2.5 py-1.5 rounded-md border text-[11px] sm:min-h-0" :class="transport === 'external_poll' ? 'border-[#2563EB] bg-[#F4F4F5] text-[#2563EB] font-medium' : 'border-[#EAEAEF] text-[#52525B]'" @click="transport = 'external_poll'">{{ $t('agents.0024') }}</button>
            <button type="button" class="min-h-10 px-2.5 py-1.5 rounded-md border text-[11px] sm:min-h-0" :class="transport === 'external_mcp' ? 'border-[#2563EB] bg-[#F4F4F5] text-[#2563EB] font-medium' : 'border-[#EAEAEF] text-[#52525B]'" @click="transport = 'external_mcp'">{{ $t('agents.0025') }}</button>
          </div>
        </div>

        <template v-if="transport === 'muse_direct'">
          <div v-if="editingAgent" class="p-3 rounded-lg bg-[#F4F4F5] border border-[#D4D4D8] flex items-center justify-between gap-2">
            <div>
              <p class="font-medium text-[#111113]">{{ $t('agents.0026') }}</p>
              <p class="text-[11px] text-[#52525B] mt-0.5">{{ $t('agents.0027') }}</p>
            </div>
            <button type="button" class="inline-flex min-h-10 items-center gap-1.5 px-3 py-1.5 rounded-md bg-[#18181B] hover:bg-[#27272A] text-white font-medium shrink-0 sm:min-h-0" @click="emit('close'); emit('openCloudLogin', editingAgent)">
              <Globe class="w-3.5 h-3.5" />{{ $t('agents.0028') }}</button>
          </div>
          <div class="space-y-1">
            <label class="text-[#52525B] font-medium">hatch_sess Cookie（{{ editingAgent ? $t('agents.0029') : $t('agents.0030') }}{{ $t('agents.0031') }}</label>
            <input v-model="museCookie" type="password" :placeholder="editingAgent ? $t('agents.0032') : $t('agents.0033')" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" @paste="onCookiePaste" />
            <p class="text-[11px] text-[#8A8A93]">{{ $t('agents.0034') }}</p>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div class="space-y-1">
              <label class="text-[#52525B] font-medium">{{ $t('agents.0035') }}</label>
              <input v-model="museProxyUrl" :placeholder="$t('agents.0895')" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB]" />
              <p v-if="proxyError" class="text-[11px] text-[#B91C1C]">{{ proxyError }}</p>
            </div>
            <div class="space-y-1">
              <label class="text-[#52525B] font-medium">{{ $t('agents.0036') }}</label>
              <select v-model="approvalPolicy" class="min-h-10 w-full px-3 py-2 rounded-md border border-[#EAEAEF] bg-white">
                <option value="manual">{{ $t('agents.0037') }}</option>
                <option value="yolo">{{ $t('agents.0038') }}</option>
              </select>
            </div>
          </div>
          <MuseDirectSessionSettings :agent-id="editingAgent?.id ?? null" :channels="channels" v-model:session-mode="sessionMode" v-model:proactive-target="proactiveTarget" v-model:proactive-channel-id="proactiveChannelId" v-model:muse-session-id="museSessionId" />
        </template>

        <HostedLlmSettingsPane v-else-if="transport === 'hosted'" v-model:base-url="llmBaseUrl" v-model:api-key="llmApiKey" v-model:model-id="modelId" :has-saved-key="!!editingAgent?.has_llm_api_key" :agent-id="editingAgent?.id ?? null" />

        <div class="space-y-1.5">
          <div class="flex items-center justify-between gap-2">
            <label class="text-[#52525B] font-medium">{{ $t('agents.0040') }}</label>
            <button v-if="editingAgent" type="button" :disabled="previewLoading" class="inline-flex min-h-10 items-center gap-1 text-[11px] text-[#2563EB] hover:underline sm:min-h-0" @click="loadPromptPreview">
              <Eye class="w-3 h-3" />{{ promptPreviewText ? $t('agents.0041') : $t('agents.0042') }}
            </button>
          </div>
          <div class="flex flex-wrap gap-1.5">
            <button v-for="p in rolePresets" :key="p.key" type="button" class="min-h-10 px-2 py-0.5 rounded-full text-[11px] border transition sm:min-h-0" :class="selectedPresetKey === p.key ? 'bg-[#18181B] border-[#2563EB] text-white font-medium shadow-sm' : 'border-[#EAEAEF] bg-[#F4F4F5] text-[#2563EB] hover:bg-[#EAEAEF]'" @click="applyPreset(p)">
              {{ p.label }}
            </button>
          </div>
          <p v-if="selectedPresetKey" class="text-[11px] text-[#B45309]">{{ $t('agents.0043') }}{{ editingAgent ? $t('agents.0044') : $t('agents.0045') }}{{ $t('agents.0046') }}</p>
          <textarea v-model="systemPrompt" rows="2" :placeholder="$t('agents.0897')" class="w-full px-3 py-2 rounded-md border border-[#EAEAEF] focus:outline-none focus:border-[#2563EB] resize-none" />
          <pre v-if="promptPreviewText" class="max-h-32 overflow-y-auto feishu-scroll p-2.5 rounded-md bg-[#F4F4F5] border border-[#E4E4E8] text-[11px] font-mono text-[#52525B] whitespace-pre-wrap">{{ promptPreviewText }}</pre>
        </div>

        <p v-if="errorMsg" class="text-[#EF4444] bg-[#FEF2F2] px-3 py-2 rounded-md">{{ errorMsg }}</p>

        <div class="sticky bottom-0 z-10 -mx-5 -mb-5 flex items-center justify-between gap-2 border-t border-[#F1F1F3] bg-white px-5 py-3">
          <button v-if="editingAgent" type="button" :disabled="submitting" class="inline-flex min-h-10 items-center gap-1 px-2.5 py-1.5 rounded-md text-[#EF4444] hover:bg-[#FEF2F2]" @click="removeCurrentAgent">
            <Trash2 class="w-3.5 h-3.5" />{{ $t('agents.0047') }}</button>
          <span v-else />
          <div class="flex gap-2">
            <button type="button" class="min-h-10 px-3.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#52525B] hover:bg-[#F4F4F5]" @click="!submitting && emit('close')">{{ $t('agents.0048') }}</button>
            <button type="submit" :disabled="submitting" class="min-h-10 px-4 py-1.5 rounded-md bg-[#18181B] hover:bg-[#27272A] disabled:opacity-60 text-white font-medium">
              {{ submitting ? $t('agents.0049') : editingAgent ? $t('agents.0044') : (transport === 'muse_direct' && !cleanCookie(museCookie)) ? $t('agents.0050') : $t('agents.0051') }}
            </button>
          </div>
        </div>
      </form>
    </div>
  </div>
</template>
