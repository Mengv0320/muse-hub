<script setup lang="ts">
import { AlertCircle, CheckCircle2, Info } from 'lucide-vue-next'

defineProps<{ toasts: Array<{ id: number; text: string; tone: 'info' | 'success' | 'error' }> }>()

const icons = { info: Info, success: CheckCircle2, error: AlertCircle }
const tones = {
  info: 'bg-[#18181B] text-white',
  success: 'bg-white text-[#111113] border border-[#EAEAEF]',
  error: 'bg-[#FEF2F2] text-[#DC2626] border border-[#FECACA]',
}
</script>

<template>
  <div
    class="fixed top-[max(1rem,env(safe-area-inset-top))] left-1/2 -translate-x-1/2 z-[100] flex flex-col items-center gap-2 px-3 w-full max-w-[calc(100vw-1.5rem)] sm:max-w-sm pointer-events-none"
    role="status"
    aria-live="polite"
    aria-atomic="true"
  >
    <div
      v-for="t in toasts"
      :key="t.id"
      class="flex items-start gap-2 px-3.5 py-2.5 rounded-xl text-xs leading-relaxed shadow-[0_12px_32px_rgba(0,0,0,0.14)] max-w-full"
      :class="tones[t.tone]"
    >
      <component :is="icons[t.tone]" class="w-4 h-4 shrink-0 mt-[1px]" aria-hidden="true" />
      <span class="break-words min-w-0">{{ t.text }}</span>
    </div>
  </div>
</template>
