<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { confirmState, resolveConfirm } from '@/composables/useConfirm'
import { useOverlayLayer } from './overlayLayer'

const dialogRoot = ref<HTMLElement | null>(null)
const cancelButton = ref<HTMLButtonElement | null>(null)

useOverlayLayer({
  isOpen: () => confirmState.open,
  root: () => dialogRoot.value,
  dismiss: () => resolveConfirm(false),
})

watch(
  () => confirmState.open,
  async (open) => {
    if (!open) return
    await nextTick()
    cancelButton.value?.focus()
  },
)
</script>

<template>
  <div v-if="confirmState.open" ref="dialogRoot" class="fixed inset-0 z-[100] flex items-center justify-center bg-black/40 p-4 backdrop-blur-[2px] animate-fade" @click.self="resolveConfirm(false)">
    <div role="alertdialog" aria-modal="true" aria-labelledby="confirm-dialog-title" aria-describedby="confirm-dialog-message" class="w-full max-w-[400px] rounded-2xl border border-[#EAEAEF] bg-white p-5 shadow-[0_20px_50px_rgba(0,0,0,0.15)] animate-popover">
      <h2 id="confirm-dialog-title" class="text-[15px] font-semibold text-[#111113]">{{ confirmState.title }}</h2>
      <p id="confirm-dialog-message" class="mt-2 whitespace-pre-wrap break-words text-[13px] leading-5 text-[#52525B]">{{ confirmState.message }}</p>
      <div class="mt-5 flex justify-end gap-2">
        <button ref="cancelButton" type="button" class="h-9 rounded-lg bg-[#F4F4F5] px-4 text-sm text-[#52525B] hover:bg-[#EAEAEF] pressable" @click="resolveConfirm(false)">{{ confirmState.cancelText }}</button>
        <button type="button" :class="confirmState.danger ? 'bg-red-600 hover:bg-red-700' : 'bg-[#111113] hover:bg-black'" class="h-9 rounded-lg px-4 text-sm font-medium text-white pressable" @click="resolveConfirm(true)">{{ confirmState.confirmText }}</button>
      </div>
    </div>
  </div>
</template>
