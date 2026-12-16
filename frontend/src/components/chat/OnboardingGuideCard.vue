<script setup lang="ts">
import { computed } from 'vue'
import { Bot, Globe, MessageSquare, Monitor, Sparkles, CheckCircle2, ArrowRight } from 'lucide-vue-next'
import type { AgentOut } from '@/types/muse'

const props = defineProps<{
  agents: AgentOut[]
}>()

const emit = defineEmits<{
  (e: 'addAgent'): void
  (e: 'openVm'): void
  (e: 'goRoles'): void
}>()

const hasAgent = computed(() => props.agents.length > 0)
const hasOnline = computed(() =>
  props.agents.some((a) => !['offline', 'pending_handshake', 'auth_expired'].includes(a.status)),
)
</script>

<template>
  <div class="max-w-xl mx-auto my-6 sm:my-10 rounded-2xl bg-white border border-[#E8E8EC] overflow-hidden">
    <div class="px-5 py-4 border-b border-[#F1F1F3]">
      <div class="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#6E6E77] mb-1">
        <Sparkles class="w-3.5 h-3.5 text-[#111113]" />{{ $t('chat.0210') }}</div>
      <h2 class="text-[16px] font-semibold text-[#111113] tracking-[-0.01em]">{{ $t('chat.0211') }}</h2>
      <p class="text-xs text-[#6E6E77] mt-1">{{ $t('chat.0212') }}</p>
    </div>

    <div class="divide-y divide-[#F1F1F3] text-xs">
      <div class="px-5 py-3.5 flex items-center justify-between gap-3">
        <div class="flex items-start gap-3 min-w-0">
          <CheckCircle2 v-if="hasAgent" class="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
          <div v-else class="w-5 h-5 rounded-full bg-[#F1F1F3] text-[#111113] text-[11px] font-semibold flex items-center justify-center shrink-0 mt-0.5">1</div>
          <div class="space-y-0.5">
            <div class="font-medium text-[#111113] text-[13px]">{{ $t('chat.0213') }}</div>
            <p class="text-[#6E6E77] leading-relaxed">{{ $t('chat.0214') }}</p>
          </div>
        </div>
        <button class="h-8 px-3 rounded-xl bg-[#18181B] hover:bg-[#27272A] text-white font-medium inline-flex items-center gap-1.5 shrink-0 pressable" @click="emit('addAgent')">
          <Bot class="w-3.5 h-3.5" />{{ hasAgent ? $t('chat.0215') : $t('chat.0216') }}
        </button>
      </div>

      <div class="px-5 py-3.5 flex items-center justify-between gap-3">
        <div class="flex items-start gap-3 min-w-0">
          <CheckCircle2 v-if="hasOnline" class="w-4 h-4 text-[#10B981] shrink-0 mt-0.5" />
          <div v-else class="w-5 h-5 rounded-full bg-[#F1F1F3] text-[#111113] text-[11px] font-semibold flex items-center justify-center shrink-0 mt-0.5">2</div>
          <div class="space-y-0.5">
            <div class="font-medium text-[#111113] text-[13px]">{{ $t('chat.0217') }}</div>
            <p class="text-[#6E6E77] leading-relaxed">{{ $t('chat.0218') }}<code class="px-1 rounded bg-[#F1F1F3] text-[#111113]">SOUL.md</code>。</p>
          </div>
        </div>
        <button class="h-8 px-3 rounded-xl bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113] font-medium inline-flex items-center gap-1.5 shrink-0 pressable" @click="emit('goRoles')">
          <Globe class="w-3.5 h-3.5" />{{ $t('chat.0219') }}</button>
      </div>

      <div class="px-5 py-3.5 flex items-center justify-between gap-3">
        <div class="flex items-start gap-3 min-w-0">
          <div class="w-5 h-5 rounded-full bg-[#F1F1F3] text-[#111113] text-[11px] font-semibold flex items-center justify-center shrink-0 mt-0.5">3</div>
          <div class="space-y-0.5">
            <div class="font-medium text-[#111113] text-[13px]">{{ $t('chat.0220') }}</div>
            <p class="text-[#6E6E77] leading-relaxed">{{ $t('chat.0221') }}<code class="px-1 rounded bg-[#F1F1F3] text-[#111113]">{{ $t('chat.0222') }}</code>{{ $t('chat.0223') }}<code class="px-1 rounded bg-[#F1F1F3] text-[#111113]">/</code>{{ $t('chat.0224') }}</p>
          </div>
        </div>
        <button v-if="hasOnline" class="h-8 px-3 rounded-xl bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#111113] font-medium inline-flex items-center gap-1 shrink-0 pressable" @click="emit('openVm')">
          <Monitor class="w-3.5 h-3.5" />{{ $t('agents.0070') }}<ArrowRight class="w-3 h-3" />
        </button>
        <span v-else class="px-2.5 py-1 rounded-lg bg-[#F4F4F5] text-[#8A8A93] inline-flex items-center gap-1 shrink-0">
          <MessageSquare class="w-3 h-3" />{{ $t('agents.0499') }}</span>
      </div>
    </div>
  </div>
</template>
