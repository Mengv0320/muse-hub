<script setup lang="ts">
import { computed } from 'vue'
import { Mic, X } from 'lucide-vue-next'

const props = defineProps<{
  state: 'idle' | 'requesting' | 'recording' | 'uploading'
  seconds: number
}>()

defineEmits<{ (e: 'cancel'): void }>()

const clock = computed(() => {
  const minutes = String(Math.floor(props.seconds / 60)).padStart(2, '0')
  return `${minutes}:${String(props.seconds % 60).padStart(2, '0')}`
})
</script>

<template>
  <div v-if="state === 'recording'" class="flex items-center gap-2 border-b border-[#FFD6D4] bg-[#FFF5F5] px-3 py-1 text-xs text-[#B42318] dark:border-[#5A2A28] dark:bg-[#2A1B1A] dark:text-[#FFB4AE]" role="status" aria-live="polite">
    <span class="relative flex h-2 w-2 shrink-0">
      <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#F54A45] opacity-60" />
      <span class="relative inline-flex h-2 w-2 rounded-full bg-[#F54A45]" />
    </span>
    <Mic class="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
    <span class="min-w-0 flex-1 truncate">{{ $t('chat.0162') }}<span class="tabular-nums">{{ clock }}</span>{{ $t('chat.0163') }}</span>
    <button type="button" class="flex h-10 shrink-0 items-center gap-1 rounded-lg px-2.5 text-xs font-medium text-[#646A73] hover:bg-white/70 dark:text-[#C9CDD4] dark:hover:bg-white/10" :aria-label="$t('common.2039')" @click="$emit('cancel')">
      <X class="h-3.5 w-3.5" aria-hidden="true" />{{ $t('agents.0048') }}</button>
  </div>
</template>
