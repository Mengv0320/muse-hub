<script setup lang="ts">
import { ArrowDown, ArrowUp } from 'lucide-vue-next'

defineProps<{
  showTop: boolean
  showBottom: boolean
  unreadBelow: number
}>()

const emit = defineEmits<{
  (e: 'top'): void
  (e: 'bottom'): void
}>()
</script>

<template>
  <div v-if="showTop || showBottom" class="absolute right-5 bottom-4 flex flex-col items-end gap-2 z-20 pointer-events-none">
    <button
      v-if="showTop"
      type="button"
      :title="$t('common.1801')"
      :aria-label="$t('common.1801')"
      class="pointer-events-auto w-10 h-10 rounded-full bg-white/95 backdrop-blur pressable hover:bg-[#F4F4F5] border border-[#EAEAEF] shadow-[0_6px_18px_rgba(0,0,0,0.08)] text-[#52525B] hover:text-[#111113] flex items-center justify-center animate-popover"
      @click="emit('top')"
    >
      <ArrowUp class="w-4 h-4" />
    </button>
    <button
      v-if="showBottom"
      type="button"
      class="pointer-events-auto h-10 px-3.5 rounded-full shadow-[0_6px_18px_rgba(0,0,0,0.10)] border flex items-center gap-1.5 text-xs font-medium pressable animate-popover"
      :class="unreadBelow > 0 ? 'bg-[#18181B] hover:bg-[#27272A] text-white border-[#18181B]' : 'bg-white/95 hover:bg-[#F4F4F5] text-[#111113] border-[#EAEAEF]'"
      @click="emit('bottom')"
    >
      <ArrowDown class="w-3.5 h-3.5" />
      <span>{{ unreadBelow > 0 ? $t('chat.0149', { 0: unreadBelow }) : $t('chat.0150') }}</span>
    </button>
  </div>
</template>
