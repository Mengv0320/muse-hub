<script setup lang="ts">
import { MessageSquare, Bot, ShieldCheck, MoreHorizontal, Radar } from 'lucide-vue-next'
import type { NavSection } from '@/types/navigation'
import { useVisualViewport } from '@/composables/useVisualViewport'

defineProps<{
  activeNav: NavSection
  totalUnread: number
  pendingCount: number
  agentCount: number
  wsConnected: boolean
}>()

defineEmits<{
  (e: 'selectNav', section: NavSection): void
  (e: 'openMore'): void
  (e: 'logout'): void
}>()

const { keyboardOpen } = useVisualViewport()
</script>

<template>
  <nav
    class="md:hidden shrink-0 bg-white/95 backdrop-blur-md border-t border-[#EAEAEF] safe-bottom select-none z-20"
    :class="keyboardOpen ? 'hidden' : ''"
    :aria-hidden="keyboardOpen"
    aria-label="底部主导航"
  >
    <div class="grid grid-cols-5 h-[56px] text-[10px] text-[#8A8A93]">
      <button
        type="button"
        aria-label="消息"
        :aria-current="activeNav === 'chat' ? 'page' : undefined"
        class="relative flex flex-col items-center justify-center gap-0.5 pressable"
        :class="activeNav === 'chat' ? 'text-[#111113] font-semibold' : ''"
        @click="$emit('selectNav', 'chat')"
      >
        <div class="relative w-9 h-7 rounded-full flex items-center justify-center transition-colors" :class="activeNav === 'chat' ? 'bg-[#F1F1F3]' : ''">
          <MessageSquare class="w-[18px] h-[18px]" :stroke-width="activeNav === 'chat' ? 2.1 : 1.7" />
          <span v-if="totalUnread > 0" class="absolute -top-1 -right-2 min-w-[15px] h-[15px] px-1 rounded-full bg-[#EF4444] text-white text-[9px] leading-[15px] text-center font-semibold">
            {{ totalUnread > 99 ? '99+' : totalUnread }}
          </span>
        </div>
        <span>消息</span>
      </button>

      <button
        type="button"
        aria-label="总览"
        :aria-current="activeNav === 'overview' ? 'page' : undefined"
        class="relative flex flex-col items-center justify-center gap-0.5 pressable"
        :class="activeNav === 'overview' ? 'text-[#111113] font-semibold' : ''"
        @click="$emit('selectNav', 'overview')"
      >
        <div class="relative w-9 h-7 rounded-full flex items-center justify-center transition-colors" :class="activeNav === 'overview' ? 'bg-[#F1F1F3]' : ''">
          <Radar class="w-[18px] h-[18px]" :stroke-width="activeNav === 'overview' ? 2.1 : 1.7" />
        </div>
        <span>总览</span>
      </button>

      <button
        type="button"
        aria-label="军团"
        :aria-current="activeNav === 'agents' ? 'page' : undefined"
        class="relative flex flex-col items-center justify-center gap-0.5 pressable"
        :class="activeNav === 'agents' ? 'text-[#111113] font-semibold' : ''"
        @click="$emit('selectNav', 'agents')"
      >
        <div class="relative w-9 h-7 rounded-full flex items-center justify-center transition-colors" :class="activeNav === 'agents' ? 'bg-[#F1F1F3]' : ''">
          <Bot class="w-[18px] h-[18px]" :stroke-width="activeNav === 'agents' ? 2.1 : 1.7" />
          <span v-if="agentCount > 0" class="absolute -top-1 -right-2 min-w-[15px] h-[15px] px-1 rounded-full bg-[#E4E4E8] text-[#52525B] text-[9px] leading-[15px] text-center font-medium">
            {{ agentCount }}
          </span>
        </div>
        <span>军团</span>
      </button>

      <button
        type="button"
        aria-label="审批"
        :aria-current="activeNav === 'approvals' ? 'page' : undefined"
        class="relative flex flex-col items-center justify-center gap-0.5 pressable"
        :class="activeNav === 'approvals' ? 'text-[#111113] font-semibold' : ''"
        @click="$emit('selectNav', 'approvals')"
      >
        <div class="relative w-9 h-7 rounded-full flex items-center justify-center transition-colors" :class="activeNav === 'approvals' ? 'bg-[#F1F1F3]' : ''">
          <ShieldCheck class="w-[18px] h-[18px]" :stroke-width="activeNav === 'approvals' ? 2.1 : 1.7" />
          <span v-if="pendingCount > 0" class="absolute -top-1 -right-2 min-w-[15px] h-[15px] px-1 rounded-full bg-[#D97706] text-white text-[9px] leading-[15px] text-center font-semibold">
            {{ pendingCount }}
          </span>
        </div>
        <span>审批</span>
      </button>

      <button
        type="button"
        data-more-trigger
        aria-label="更多"
        aria-haspopup="dialog"
        class="relative flex flex-col items-center justify-center gap-0.5 text-[#8A8A93] active:bg-[#F1F1F3] pressable"
        title="更多"
        @click="$emit('openMore')"
      >
        <div class="relative w-9 h-7 flex items-center justify-center">
          <MoreHorizontal class="w-[18px] h-[18px]" :stroke-width="1.7" />
          <span v-if="!wsConnected" class="absolute top-1 right-2.5 w-2 h-2 rounded-full bg-[#F59E0B] ring-1 ring-white" title="实时连接已断开" />
        </div>
        <span>更多</span>
      </button>
    </div>
  </nav>
</template>
