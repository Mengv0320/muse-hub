<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { onMounted, onUnmounted, ref } from 'vue'
import { ChevronUp, ClipboardCopy, ClipboardPaste, CornerDownLeft, Delete, Keyboard, Maximize2, MessageSquare, RefreshCw, X } from 'lucide-vue-next'
import { vmScreenApi } from '@/api/vm-screen'
import { vmMediaOpsApi } from '@/api/vmMediaOps'
import { ApiError } from '@/api/client'

const props = defineProps<{ agentId: number | null; iframeEl: HTMLIFrameElement | null; taskId?: string | null; takeoverId?: string | null }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'refresh'): void
  (e: 'toggleChat'): void
}>()

const clipText = ref('')
const writing = ref(false)
const reading = ref(false)
const expanded = ref(false)
const isDesktop = ref(false)

function syncViewport() {
  isDesktop.value = window.innerWidth >= 1024
}
onMounted(() => {
  syncViewport()
  window.addEventListener('resize', syncViewport)
})
onUnmounted(() => window.removeEventListener('resize', syncViewport))

function rfb(): any {
  const win = props.iframeEl?.contentWindow as any
  const target = win?.UI?.rfb
  return target && typeof target.sendKey === 'function' ? target : null
}

function degrade() {
  emit('toast', { text: i18nText("vm.0127"), tone: 'info' })
}

function sendKey(keysym: number, code: string, down: boolean): boolean {
  const target = rfb()
  if (!target) return false
  target.sendKey(keysym, code, down)
  return true
}

function press(keysym: number, code: string) {
  try {
    if (!sendKey(keysym, code, true)) return degrade()
    sendKey(keysym, code, false)
  } catch {
    degrade()
  }
}

function ctrlV() {
  try {
    if (!sendKey(0xffe3, 'ControlLeft', true)) return degrade()
    sendKey(0x0076, 'KeyV', true)
    sendKey(0x0076, 'KeyV', false)
    sendKey(0xffe3, 'ControlLeft', false)
  } catch {
    degrade()
  }
}

async function writeClip() {
  if (!props.agentId || !clipText.value.trim() || writing.value) return
  writing.value = true
  try {
    const text = clipText.value
    let writtenToVm = false
    if (props.taskId) {
      try {
        await vmMediaOpsApi.pasteClipboard(props.agentId, props.taskId, text, props.takeoverId)
        writtenToVm = true
      } catch (err) {
        if (!(err instanceof ApiError)) throw err
      }
    }
    if (!writtenToVm) await vmScreenApi.clipboard(props.agentId, text)
    clipText.value = ''
    const canPaste = Boolean(rfb())
    emit('toast', { text: canPaste ? i18nText("vm.0128") : i18nText("vm.0129"), tone: 'success' })
    if (canPaste) ctrlV()
  } catch (err) {
    emit('toast', { text: err instanceof ApiError ? err.message : i18nText("vm.0130"), tone: 'error' })
  } finally {
    writing.value = false
  }
}

async function copyClip() {
  if (!props.agentId || reading.value) return
  reading.value = true
  try {
    if (props.taskId) {
      try {
        const res = await vmMediaOpsApi.copyClipboard(props.agentId, props.taskId, props.takeoverId)
        const text = res.text || ''
        try { await navigator.clipboard.writeText(text) } catch { clipText.value = text }
        emit('toast', { text: text ? i18nText("vm.0131") : i18nText("vm.0132"), tone: text ? 'success' : 'info' })
        return
      } catch (err) {
        if (!(err instanceof ApiError)) throw err
      }
    }
    clipText.value = await navigator.clipboard.readText()
    emit('toast', { text: i18nText("vm.0133"), tone: 'info' })
  } catch {
    emit('toast', { text: i18nText("vm.0134"), tone: 'error' })
  } finally {
    reading.value = false
  }
}

async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  } catch {
    emit('toast', { text: i18nText("vm.0135"), tone: 'info' })
  }
}
</script>

<template>
  <div class="shrink-0 border-t border-[#EAEAEF] bg-white safe-bottom">
    <div class="hidden lg:flex items-center justify-between px-3 py-1">
      <button type="button" class="inline-flex items-center gap-1 text-[11px] text-[#52525B] hover:text-[#18181B]" @click="expanded = !expanded">
        <Keyboard class="w-3.5 h-3.5" />{{ $t('vm.0136') }}<ChevronUp class="w-3 h-3" :class="expanded ? '' : 'rotate-180'" />
      </button>
      <span class="text-[10px] text-[#8A8A93]">{{ $t('vm.0137') }}</span>
    </div>
    <div :class="!isDesktop || expanded ? 'flex' : 'hidden'" class="px-2 py-1.5 flex-nowrap overflow-x-auto feishu-scroll items-center gap-1.5">
      <span class="text-[10px] font-medium text-[#8A8A93] shrink-0">{{ $t('vm.0138') }}</span>
      <button type="button" :title="$t('vm.0229')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="press(0xff0d, 'Enter')">
        <CornerDownLeft class="w-3 h-3" />Enter
      </button>
      <button type="button" :title="$t('vm.0230')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="press(0xff1b, 'Escape')">
        <X class="w-3 h-3" />Esc
      </button>
      <button type="button" :title="$t('vm.0231')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="press(0xff08, 'Backspace')">
        <Delete class="w-3 h-3" />{{ $t('vm.0139') }}</button>
      <span class="w-px h-5 bg-[#EAEAEF] shrink-0" aria-hidden="true" />
      <span class="text-[10px] font-medium text-[#8A8A93] shrink-0">{{ $t('vm.0140') }}</span>
      <ClipboardPaste class="w-3.5 h-3.5 text-[#18181B] shrink-0 hidden sm:block" />
      <input
        v-model="clipText"
        type="text"
        :placeholder="$t('vm.0232')"
        class="flex-1 min-w-[132px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] bg-white text-[16px] lg:text-xs focus:outline-none focus:border-[#18181B]"
        @keydown.enter.prevent="writeClip"
      />
      <button type="button" :disabled="writing || !clipText.trim()" class="min-w-[40px] h-10 lg:h-8 px-2.5 rounded bg-[#18181B] hover:bg-[#2A2A2E] disabled:opacity-45 text-white text-[11px] font-medium shrink-0" @click="writeClip">
        {{ writing ? $t('vm.0141') : $t('vm.0142') }}
      </button>
      <button type="button" :disabled="reading" :title="$t('vm.0233')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-45 inline-flex items-center justify-center gap-1 shrink-0" @click="copyClip">
        <ClipboardCopy class="w-3 h-3" />{{ reading ? $t('agents.0621') : $t('vm.0143') }}
      </button>
      <button type="button" :title="$t('vm.0234')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="ctrlV">
        <ClipboardPaste class="w-3 h-3" />Ctrl+V
      </button>
      <span class="w-px h-5 bg-[#EAEAEF] shrink-0" aria-hidden="true" />
      <button type="button" :title="$t('vm.0144')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="toggleFullscreen">
        <Maximize2 class="w-3 h-3" />{{ $t('vm.0144') }}</button>
      <button type="button" :title="$t('common.9601')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center justify-center gap-1 shrink-0" @click="emit('toggleChat')">
        <MessageSquare class="w-3 h-3" />{{ $t('agents.0812') }}</button>
      <button type="button" :title="$t('vm.0145')" class="min-w-[40px] h-10 lg:h-8 px-2 rounded border border-[#EAEAEF] text-[11px] text-[#18181B] hover:bg-[#F4F4F6] inline-flex items-center justify-center gap-1 shrink-0" @click="emit('refresh')">
        <RefreshCw class="w-3 h-3" />{{ $t('vm.0145') }}</button>
    </div>
  </div>
</template>
