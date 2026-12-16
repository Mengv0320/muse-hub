<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref } from 'vue'
import { ShieldCheck, ChevronDown, ChevronUp } from 'lucide-vue-next'

const props = defineProps<{
  content: string
  time?: string
}>()

const expanded = ref(false)

const body = computed(() => props.content.replace(/^🛡️\s*YOLO\s*\u81ea\u52a8\u653e\u884c[：:]\s*/i, '').trim())

const summary = computed(() => {
  const siteMatch = body.value.match(/Website:\s*([^\s\n]+)/i) || body.value.match(/https?:\/\/([^/\s\n]+)/i)
  if (siteMatch) return i18nText("common.0029", { 0: siteMatch[1] })
  const firstLine = body.value.split('\n')[0]?.trim() || i18nText("common.0030")
  return firstLine.length > 36 ? `${firstLine.slice(0, 36)}…` : firstLine
})
</script>

<template>
  <div class="flex flex-col items-center py-0.5 select-none">
    <button
      type="button"
      :aria-expanded="expanded"
      class="inline-flex items-center gap-1.5 min-h-10 px-3 py-1 rounded-full bg-[#FAFAFB] hover:bg-[#F4F4F5] border border-[#EAEAEF] text-[11px] text-[#111113] transition max-w-full"
      @click="expanded = !expanded"
    >
      <ShieldCheck class="w-3.5 h-3.5 text-[#52525B] shrink-0" />
      <span class="font-medium shrink-0">{{ $t('agents.0038') }}</span>
      <span class="text-[#52525B] truncate max-w-[200px] sm:max-w-[300px]">· {{ summary }}</span>
      <span v-if="time" class="text-[#8A8A93] text-[10px] shrink-0">{{ time }}</span>
      <ChevronUp v-if="expanded" class="w-3 h-3 text-[#8A8A93] shrink-0" />
      <ChevronDown v-else class="w-3 h-3 text-[#8A8A93] shrink-0" />
    </button>
    <div
      v-if="expanded"
      class="mt-1.5 w-full max-w-[440px] px-3 py-2 rounded-lg bg-white border border-[#EAEAEF] shadow-[0_8px_24px_rgba(0,0,0,0.06)] text-[11px] text-[#52525B] whitespace-pre-wrap break-words leading-relaxed text-left select-text"
    >
      {{ body }}
    </div>
  </div>
</template>
