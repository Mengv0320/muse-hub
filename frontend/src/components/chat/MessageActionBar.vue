<script setup lang="ts">
import { ref } from 'vue'
import { Copy, Check, Reply, Trash2, Pin, MoreHorizontal, ClipboardList } from 'lucide-vue-next'
import type { MessageOut } from '@/types/muse'

const props = defineProps<{ msg: MessageOut; isHuman: boolean }>()
const emit = defineEmits<{
  (e: 'quote', msg: MessageOut): void
  (e: 'pinMemory', msg: MessageOut): void
  (e: 'delete', msgId: number): void
  (e: 'createTask', msg: MessageOut): void
}>()

const copied = ref(false)
const open = ref(false)

async function copyFull() {
  await navigator.clipboard.writeText(props.msg.content).catch(() => {})
  copied.value = true
  window.setTimeout(() => (copied.value = false), 1500)
}
</script>

<template>
  <button
    type="button"
    :aria-label="$t('common.2633')"
    class="lg:hidden h-10 w-10 -my-1 rounded-lg text-[#8A8A93] hover:bg-[#F1F1F3] hover:text-[#111113] text-[11px] inline-flex items-center justify-center gap-0.5 pressable"
    :aria-expanded="open"
    @click="open = !open"
   :title="$t('common.2633')">
    <MoreHorizontal class="w-3.5 h-3.5" />
  </button>
  <div
    data-testid="message-actions"
    class="items-center gap-0.5 p-0.5 rounded-xl bg-[#FAFAFB]/90 border border-[#ECECEF] text-[#6E6E77] z-10"
    :class="open ? 'flex' : 'hidden lg:flex'"
  >
    <button type="button" :title="$t('common.2704')" :aria-label="$t('common.2704')" class="w-10 h-10 lg:w-7 lg:h-7 rounded-lg pressable hover:bg-[#F1F1F3] hover:text-[#111113] flex items-center justify-center" @click="copyFull">
      <Check v-if="copied" class="w-3.5 h-3.5 text-[#10B981]" /><Copy v-else class="w-3.5 h-3.5" />
    </button>
    <button type="button" :title="$t('common.2776')" :aria-label="$t('common.2776')" class="w-10 h-10 lg:w-7 lg:h-7 rounded-lg pressable hover:bg-[#F1F1F3] hover:text-[#111113] flex items-center justify-center" @click="emit('quote', msg)">
      <Reply class="w-3.5 h-3.5" />
    </button>
    <button type="button" :title="$t('common.2849')" :aria-label="$t('common.2849')" class="w-10 h-10 lg:w-7 lg:h-7 rounded-lg pressable hover:bg-[#F1F1F3] hover:text-[#111113] flex items-center justify-center" @click="emit('pinMemory', msg)">
      <Pin class="w-3.5 h-3.5" />
    </button>
    <button type="button" :title="$t('common.2923')" :aria-label="$t('common.2923')" class="w-10 h-10 lg:w-7 lg:h-7 rounded-lg pressable hover:bg-[#F1F1F3] hover:text-[#111113] flex items-center justify-center" @click="emit('createTask', msg)">
      <ClipboardList class="w-3.5 h-3.5" />
    </button>
    <button type="button" :title="$t('common.2998')" :aria-label="$t('common.2998')" class="w-10 h-10 lg:w-7 lg:h-7 rounded-lg pressable hover:bg-[#FEF2F2] hover:text-[#DC2626] flex items-center justify-center" @click="emit('delete', msg.id)">
      <Trash2 class="w-3.5 h-3.5" />
    </button>
  </div>
</template>
