<script setup lang="ts">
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
  props.total > 0 ? `第 ${props.cursor + 1} / 共 ${props.total} 条` : '0 条匹配',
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
        placeholder="搜索本频道消息或发送者（Enter 下一条 / Esc 关闭）..."
        class="flex-1 min-w-0 bg-transparent text-[#111113] placeholder:text-[#8A8A93] focus:outline-none"
        @input="onInput"
        @keydown.enter.exact.prevent="step(1)"
        @keydown.shift.enter.prevent="step(-1)"
        @keydown.esc.prevent="emit('close')"
      />
      <span v-if="draft.trim()" class="text-[11px] text-[#52525B] tabular-nums shrink-0">{{ position }}</span>
      <div class="flex items-center gap-0.5 shrink-0">
        <button type="button" title="上一条" :disabled="total === 0" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] disabled:opacity-40 text-[#52525B]" @click="step(-1)" aria-label="上一条">
          <ChevronUp class="w-3.5 h-3.5" />
        </button>
        <button type="button" title="下一条" :disabled="total === 0" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] disabled:opacity-40 text-[#52525B]" @click="step(1)" aria-label="下一条">
          <ChevronDown class="w-3.5 h-3.5" />
        </button>
        <button type="button" title="关闭搜索" class="w-10 h-10 sm:w-8 sm:h-8 rounded-lg pressable flex items-center justify-center hover:bg-[#ECECEF] text-[#8A8A93]" @click="emit('close')" aria-label="关闭搜索">
          <X class="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
    <p v-if="draft.trim() && total === 0" class="mt-1.5 pl-5 text-[11px] text-[#8A8A93]">
      没有匹配「{{ draft.trim() }}」的消息，换个更短的关键词试试。
    </p>
  </div>
</template>
