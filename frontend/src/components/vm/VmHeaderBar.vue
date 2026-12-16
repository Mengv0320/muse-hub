<script setup lang="ts">
import { ref } from 'vue'
import { ArrowLeft, Bot, ExternalLink, Hand, MessageSquare, Monitor, MoreHorizontal, Power, RefreshCw } from 'lucide-vue-next'
import type { AgentOut, VmScreenStatusOut } from '@/types/muse'

const props = defineProps<{
  agent: AgentOut
  directAgents: AgentOut[]
  session: VmScreenStatusOut | null
  isUserControl: boolean
  busy: boolean
  loading: boolean
  showChatDesktop: boolean
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'switchAgent', agent: AgentOut): void
  (e: 'takeover'): void
  (e: 'release'): void
  (e: 'toggleChat'): void
  (e: 'reconnect'): void
  (e: 'closeBrowser'): void
}>()

const menuOpen = ref(false)

function onSelectAgent(ev: Event) {
  const id = Number((ev.target as HTMLSelectElement).value)
  const target = props.directAgents.find((a) => a.id === id)
  if (target) emit('switchAgent', target)
}

function act(action: () => void) {
  menuOpen.value = false
  action()
}

function openFullscreen() {
  if (props.session?.vnc_url) window.open(props.session.vnc_url, '_blank', 'noopener')
}
</script>

<template>
  <header class="h-12 px-2 sm:px-4 border-b border-[#EAEAEF] bg-white flex items-center justify-between gap-2 shrink-0">
    <div class="flex items-center gap-1.5 min-w-0">
      <button type="button" :title="$t('vm.0227')" class="w-10 h-10 -ml-1 rounded-lg hover:bg-[#F4F4F5] text-[#52525B] inline-flex items-center justify-center shrink-0" @click="emit('close')" :aria-label="$t('vm.0227')">
        <ArrowLeft class="w-4 h-4" />
      </button>
      <div class="w-7 h-7 rounded-lg bg-[#141416] text-[#D4D4D8] hidden sm:flex items-center justify-center shrink-0">
        <Monitor class="w-3.5 h-3.5" />
      </div>
      <span class="text-[13px] font-semibold text-[#111113] shrink-0 hidden lg:inline">Muse VM</span>
      <select
        v-if="directAgents.length > 1"
        :value="agent.id"
        class="h-10 lg:h-8 max-w-[116px] sm:max-w-[220px] text-[13px] sm:text-xs px-1.5 rounded-lg sm:rounded border border-[#EAEAEF] bg-[#F7F7F8] text-[#111113] font-medium truncate"
        @change="onSelectAgent"
      >
        <option v-for="a in directAgents" :key="a.id" :value="a.id">{{ a.display_name }} (@{{ a.handle }})</option>
      </select>
      <span v-else class="text-xs font-mono text-[#52525B] truncate">@{{ agent.handle }}</span>
      <span
        v-if="session?.active"
        class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium shrink-0"
        :class="isUserControl ? 'bg-[#F0FDF4] text-[#166534]' : 'bg-[#F4F4F6] text-[#18181B]'"
      >
        <span class="w-1.5 h-1.5 rounded-full" :class="isUserControl ? 'bg-[#10B981]' : 'bg-[#A1A1AA]'" aria-hidden="true" />
        {{ isUserControl ? $t('vm.0114') : $t('vm.0115') }}
      </span>
    </div>

    <div class="flex items-center gap-1 shrink-0">
      <button
        v-if="session?.active && !isUserControl"
        type="button"
        :disabled="busy"
        class="h-10 lg:h-9 px-2.5 rounded-lg sm:rounded-md bg-[#18181B] hover:bg-[#2A2A2E] disabled:opacity-50 text-white text-xs font-medium inline-flex items-center gap-1 whitespace-nowrap shrink-0"
        @click="emit('takeover')"
      >
        <Hand class="w-3.5 h-3.5 shrink-0" /><span class="sm:hidden">{{ $t('vm.0021') }}</span><span class="hidden sm:inline">{{ $t('vm.0116') }}</span>
      </button>
      <button
        v-if="session?.active && isUserControl"
        type="button"
        :disabled="busy"
        class="h-10 lg:h-9 px-2.5 rounded-lg sm:rounded-md border border-[#EAEAEF] bg-[#F4F4F5] hover:bg-[#EAEAEF] disabled:opacity-50 text-[#111113] text-xs font-medium inline-flex items-center gap-1 whitespace-nowrap shrink-0"
        @click="emit('release')"
      >
        <Bot class="w-3.5 h-3.5 shrink-0" /><span class="sm:hidden">{{ $t('vm.0117') }}</span><span class="hidden sm:inline">{{ $t('vm.0118') }}</span>
      </button>
      <button
        type="button"
        :title="$t('vm.0228')"
        class="hidden lg:inline-flex h-9 px-2.5 rounded-md border text-xs items-center gap-1 transition"
        :class="showChatDesktop ? 'bg-[#F4F4F6] border-[#EAEAEF] text-[#18181B] font-medium' : 'border-[#EAEAEF] text-[#52525B] hover:bg-[#F4F4F5]'"
        @click="emit('toggleChat')"
      >
        <MessageSquare class="w-3.5 h-3.5" />{{ showChatDesktop ? $t('vm.0119') : $t('vm.0120') }}
      </button>
      <div class="relative">
        <button type="button" :title="$t('common.9328')" :aria-label="$t('common.9328')" aria-haspopup="menu" class="w-10 h-10 lg:h-9 rounded-md border border-[#EAEAEF] hover:bg-[#F4F4F5] text-[#52525B] inline-flex items-center justify-center" @click="menuOpen = !menuOpen">
          <MoreHorizontal class="w-4 h-4" />
        </button>
        <div v-if="menuOpen" class="fixed inset-0 z-20" @click="menuOpen = false" />
        <div v-if="menuOpen" class="absolute right-0 top-11 z-30 w-44 bg-white border border-[#EAEAEF] rounded-lg shadow-xl py-1 text-xs">
          <button type="button" class="w-full min-h-[40px] px-3 py-2 text-left text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center gap-2" @click="act(() => emit('reconnect'))">
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />{{ $t('vm.0121') }}</button>
          <button type="button" class="w-full min-h-[40px] px-3 py-2 text-left text-[#111113] hover:bg-[#F4F4F5] inline-flex items-center gap-2" @click="act(openFullscreen)">
            <ExternalLink class="w-3.5 h-3.5" />{{ $t('vm.0036') }}</button>
          <button v-if="session?.active" type="button" class="w-full min-h-[40px] px-3 py-2 text-left text-[#B42318] hover:bg-[#FEF2F2] inline-flex items-center gap-2" @click="act(() => emit('closeBrowser'))">
            <Power class="w-3.5 h-3.5" />{{ $t('vm.0122') }}</button>
        </div>
      </div>
    </div>
  </header>
</template>
