<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref } from 'vue'
import { Copy, Check, CheckCircle2 } from 'lucide-vue-next'
import type { AgentCreated } from '@/types/muse'

const props = defineProps<{ created: AgentCreated; handshakeDone: boolean }>()
const emit = defineEmits<{ (e: 'close'): void }>()
const copied = ref(false)
const copyErr = ref('')

async function copyPrompt() {
  copyErr.value = ''
  try {
    await navigator.clipboard.writeText(props.created.bootstrap_prompt)
    copied.value = true
    window.setTimeout(() => (copied.value = false), 2000)
  } catch {
    copyErr.value = i18nText("agents.0694")
  }
}
</script>

<template>
  <div class="p-5 space-y-3 text-xs">
    <div class="p-3 rounded-lg bg-[#F4F4F5] border border-[#F1F1F3] space-y-1.5">
      <div class="flex items-center justify-between">
        <span class="font-medium text-[#111113]">{{ $t('agents.0695') }}</span>
        <button class="inline-flex min-h-10 items-center gap-1 px-2.5 py-1 rounded bg-[#18181B] hover:bg-[#27272A] text-white font-medium" @click="copyPrompt">
          <Check v-if="copied" class="w-3.5 h-3.5" /><Copy v-else class="w-3.5 h-3.5" />
          {{ copied ? $t('agents.0696') : $t('agents.0697') }}
        </button>
      </div>
      <pre class="max-h-56 overflow-y-auto feishu-scroll text-[11px] font-mono text-[#111113] whitespace-pre-wrap select-text leading-relaxed">{{ created.bootstrap_prompt }}</pre>
      <p v-if="copyErr" class="text-[11px] text-[#B45309]">{{ copyErr }}</p>
    </div>

    <div class="flex items-center justify-between pt-1">
      <span v-if="handshakeDone" class="inline-flex items-center gap-1.5 text-[#059669] font-medium">
        <CheckCircle2 class="w-4 h-4" />{{ $t('agents.0698') }}{{ created.handle }}{{ $t('agents.0699') }}</span>
      <span v-else class="inline-flex items-center gap-1.5 text-[#B45309]">
        <span class="w-2 h-2 rounded-full bg-[#D97706] breathe" />{{ $t('agents.0700') }}</span>
      <button class="min-h-10 px-3.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#52525B] hover:bg-[#F4F4F5]" @click="emit('close')">{{ $t('agents.0701') }}</button>
    </div>
  </div>
</template>
