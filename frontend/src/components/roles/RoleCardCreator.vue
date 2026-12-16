<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { nextTick, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import type { RolePreset } from '@/constants/rolePresets'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; initial?: RolePreset | null; saving?: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'submit', payload: { label: string; role: string; tagline: string; tags: string[]; prompt: string }): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const label = ref('')
const role = ref('')
const tagline = ref('')
const tags = ref('')
const prompt = ref('')
const errorText = ref('')
const labelEl = ref<HTMLInputElement | null>(null)
const promptEl = ref<HTMLTextAreaElement | null>(null)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    const src = props.initial
    label.value = src ? i18nText("roles.0177", { 0: src.label }) : ''
    role.value = src?.role || ''
    tagline.value = src?.tagline || ''
    tags.value = (src?.tags || []).join(',')
    prompt.value = src?.prompt || ''
    errorText.value = ''
  },
)

async function submit() {
  if (props.saving) return
  if (!label.value.trim()) {
    errorText.value = i18nText("roles.0178")
    await nextTick()
    labelEl.value?.focus()
    return
  }
  if (!prompt.value.trim()) {
    errorText.value = i18nText("roles.0179")
    await nextTick()
    promptEl.value?.focus()
    return
  }
  errorText.value = ''
  emit('submit', {
    label: label.value.trim().slice(0, 64),
    role: (role.value.trim() || 'custom').slice(0, 32),
    tagline: tagline.value.trim().slice(0, 255),
    tags: tags.value.split(/[,，\s]+/).map((s) => s.trim()).filter(Boolean).slice(0, 20),
    prompt: prompt.value.trim().slice(0, 20000),
  })
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" ref="dialogRoot" class="fixed inset-0 z-[80] flex items-end sm:items-center justify-center p-0 sm:p-4" role="dialog" aria-modal="true" :aria-label="$t('roles.0180')">
      <div class="absolute inset-0 bg-black/45" @click="emit('close')" />
      <form class="relative w-full sm:max-w-2xl max-h-[92dvh] sm:max-h-[88vh] rounded-t-2xl sm:rounded-2xl bg-white border border-[#EAEAEF] flex flex-col overflow-hidden" @submit.prevent="submit">
        <header class="shrink-0 h-12 px-4 flex items-center justify-between border-b border-[#EAEAEF]">
          <h2 class="text-sm font-semibold text-[#111113]">{{ $t('roles.0180') }}</h2>
          <button type="button" :aria-label="$t('vm.0037')" class="w-10 h-10 rounded-lg hover:bg-[#F4F4F5] flex items-center justify-center" @click="emit('close')" :title="$t('vm.0037')"><X class="w-4 h-4" /></button>
        </header>
        <div class="flex-1 overflow-y-auto feishu-scroll p-4 space-y-3 text-xs">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <input ref="labelEl" v-model="label" required maxlength="64" :aria-label="$t('common.4901')" :placeholder="$t('roles.0238')" :aria-invalid="errorText === $t('roles.0178')" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
            <input v-model="role" maxlength="32" :aria-label="$t('common.4999')" :placeholder="$t('roles.0239')" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
            <input v-model="tags" :aria-label="$t('tasks.0179')" :placeholder="$t('roles.0240')" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
          </div>
          <input v-model="tagline" maxlength="255" :aria-label="$t('common.5098')" :placeholder="$t('common.5098')" class="w-full h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
          <textarea ref="promptEl" v-model="prompt" required rows="6" maxlength="20000" :aria-label="$t('common.5198')" :aria-invalid="errorText === $t('roles.0179')" :placeholder="$t('roles.0241')" class="w-full px-3 py-2 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] resize-none text-[16px] sm:text-xs text-[#111113]" />
          <p v-if="errorText" class="text-xs text-red-600 dark:text-red-400" role="alert">{{ errorText }}</p>
          <p class="text-[11px] text-[#8A8A93]">{{ $t('roles.0181') }}</p>
        </div>
        <footer class="shrink-0 px-4 py-3 border-t border-[#EAEAEF] flex justify-end gap-2 safe-bottom">
          <button type="button" class="h-11 sm:h-10 px-4 rounded-xl border border-[#E4E4E8] text-[#52525B]" @click="emit('close')">{{ $t('agents.0048') }}</button>
          <button type="submit" :disabled="saving" class="h-11 sm:h-10 px-4 rounded-xl bg-[#18181B] text-white font-medium disabled:opacity-50">{{ saving ? $t('agents.0381') : $t('roles.0182') }}</button>
        </footer>
      </form>
    </div>
  </Teleport>
</template>
