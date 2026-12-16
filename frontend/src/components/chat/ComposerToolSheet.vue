<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { AtSign, ClipboardList, Eraser, ImagePlus, Lock, MessageCircle, X } from 'lucide-vue-next'

const props = defineProps<{ open: boolean; isGroup: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'action', action: 'mention' | 'upload' | 'secret' | 'discuss' | 'task' | 'clear'): void
}>()

const tools = [
  { key: 'mention' as const, label: i18nText("chat.0173"), icon: AtSign },
  { key: 'upload' as const, label: i18nText("chat.0174"), icon: ImagePlus },
  { key: 'secret' as const, label: i18nText("chat.0175"), icon: Lock },
  { key: 'discuss' as const, label: i18nText("chat.0176"), icon: MessageCircle },
  { key: 'task' as const, label: i18nText("chat.0177"), icon: ClipboardList },
  { key: 'clear' as const, label: i18nText("chat.0178"), icon: Eraser },
]

const sheetRef = ref<HTMLElement | null>(null)
let lastFocused: HTMLElement | null = null

const visibleTools = computed(() =>
  props.isGroup ? tools : tools.filter((tool) => tool.key !== 'mention' && tool.key !== 'discuss'),
)

function pick(action: (typeof tools)[number]['key']) {
  emit('action', action)
  emit('close')
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
}

watch(() => props.open, async (open) => {
  if (typeof window === 'undefined') return
  if (open) {
    lastFocused = document.activeElement as HTMLElement | null
    window.addEventListener('keydown', onKeydown)
    await nextTick()
    sheetRef.value?.querySelector<HTMLElement>('button')?.focus()
  } else {
    window.removeEventListener('keydown', onKeydown)
    lastFocused?.focus()
    lastFocused = null
  }
})

onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="sm:hidden fixed inset-0 z-[70]">
      <div class="absolute inset-0 bg-black/30 backdrop-blur-[1px]" @click="emit('close')" />
      <div ref="sheetRef" class="absolute inset-x-0 bottom-0 rounded-t-2xl bg-white border-t border-[#EAEAEF] shadow-2xl p-4 pb-[max(16px,env(safe-area-inset-bottom))] animate-popover">
        <div class="flex items-center justify-between mb-3">
          <h3 class="text-sm font-semibold text-[#111113]">{{ $t('chat.0179') }}</h3>
          <button type="button" :title="$t('vm.0037')" :aria-label="$t('common.2494')" class="w-10 h-10 rounded-lg pressable text-[#52525B] hover:bg-[#F4F4F5] flex items-center justify-center" @click="emit('close')">
            <X class="w-4 h-4" />
          </button>
        </div>
        <div class="grid grid-cols-3 gap-2">
          <button
            v-for="tool in visibleTools"
            :key="tool.key"
            type="button"
            class="min-h-[72px] rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] hover:bg-[#F4F4F5] pressable flex flex-col items-center justify-center gap-1.5 text-[12px] text-[#111113]"
            @click="pick(tool.key)"
          >
            <component :is="tool.icon" class="w-5 h-5 text-[#52525B]" />
            <span>{{ tool.label }}</span>
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
