<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Search, ChevronUp, ChevronDown, X } from 'lucide-vue-next'

const props = defineProps<{
  modelValue: string
  total: number
  cursor: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: string): void
  (e: 'step', delta: number): void
  (e: 'close'): void
}>()

const inputRef = ref<HTMLInputElement | null>(null)
const draft = ref(props.modelValue)
let timer: ReturnType<typeof setTimeout> | null = null

watch(() => props.modelValue, (value) => {
  if (value !== draft.value) draft.value = value
})

onMounted(() => inputRef.value?.focus())

onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
})

function onInput(event: Event): void {
  draft.value = (event.target as HTMLInputElement).value
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => emit('update:modelValue', draft.value), 140)
}

function step(delta: number): void {
  emit('step', delta)
}

const position = computed(() =>
  props.total > 0 ? i18nText("chat.0151", { 0: props.cursor + 1, "1": props.total }) : i18nText("chat.0152"),
)
</script>

<template>
  <div class="px-3 sm:px-4 py-2 border-b border-[#EAEAEF] bg-[#FAFAFB] text-xs shrink-0 animate-fade">
    <div class="flex items-center gap-2">
      <Search class="w-3.5 h-3.5 text-[#52525B] shrink-0" />
      <input
        ref="inputRef"
        :value="draft"
        type="text"
        :placeholder="$t('chat.0243')"
        class="flex-1 min-w-0 bg-transparent text-[#111113] placeholder:text-[#8A8A93] focus:outline-none"
        @input="onInput"
        @keydown.enter.exact.prevent="step(1)"
        @keydown.shift.enter.prevent="step(-1)"
        @keydown.esc.prevent="emit('close')"
      />
      <span v-if="draft.trim()" class="text-[11px] text-[#52525B] tabular-nums shrink-0">{{ position }}</span>
      <div class="flex items-center gap-0.5 shrink-0">
        <button type="button" :title="$t('common.1859')" :disabled="total === 0" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] disabled:opacity-40 text-[#52525B]" @click="step(-1)" :aria-label="$t('common.1859')">
          <ChevronUp class="w-3.5 h-3.5" />
        </button>
        <button type="button" :title="$t('common.1918')" :disabled="total === 0" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] disabled:opacity-40 text-[#52525B]" @click="step(1)" :aria-label="$t('common.1918')">
          <ChevronDown class="w-3.5 h-3.5" />
        </button>
        <button type="button" :title="$t('common.1978')" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] text-[#8A8A93]" @click="emit('close')" :aria-label="$t('common.1978')">
          <X class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
    <p v-if="draft.trim() && total === 0" class="mt-1.5 pl-5 text-[11px] text-[#8A8A93]">{{ $t('chat.0153') }}{{ draft.trim() }}{{ $t('chat.0154') }}</p>
  </div>
</template>
