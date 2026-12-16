<script setup lang="ts">
import { ref } from 'vue'
import { Sparkles, X } from 'lucide-vue-next'

const emit = defineEmits<{ (e: 'insert', text: string): void }>()

const SNIPPETS = [
  { label: '汇报进度与卡点', text: '请汇报当前进度：已完成、进行中、阻塞点、下一步计划。' },
  { label: '截图发群里', text: '请截取当前页面并发送到本频道，并附一句说明。' },
  { label: '整理成表格结论', text: '请把以上内容整理成表格，并给出结论与后续建议。' },
  { label: '代码审计与风险清单', text: '请做一次代码审计，按「位置 / 风险等级 / 影响 / 修复建议」输出风险清单。' },
]

const open = ref(false)
const anchor = ref({ bottom: 0, left: 0 })
const triggerRef = ref<HTMLButtonElement | null>(null)

function toggle() {
  open.value = !open.value
  if (!open.value || !triggerRef.value) return
  const rect = triggerRef.value.getBoundingClientRect()
  anchor.value = { bottom: window.innerHeight - rect.top + 8, left: Math.max(8, Math.min(rect.right - 256, window.innerWidth - 264)) }
}
function pick(text: string) {
  emit('insert', text)
  open.value = false
}
</script>

<template>
  <div class="ml-auto shrink-0">
    <button
      ref="triggerRef"
      type="button"
      title="常用指令模板"
      class="w-10 h-10 sm:w-8 sm:h-8 rounded-xl pressable text-[#6E6E77] hover:bg-black/[0.06] hover:text-[#111113] flex items-center justify-center"
      :aria-expanded="open"
      @click="toggle"
     aria-label="常用指令模板">
      <Sparkles class="w-4 h-4" />
    </button>
    <Teleport to="body">
      <div v-if="open" class="fixed inset-0 z-[55]" @click="open = false" />
      <div
        v-if="open"
        class="fixed z-[60] w-64 rounded-2xl bg-white/95 backdrop-blur border border-[#E4E4E8] shadow-[0_10px_30px_rgba(0,0,0,0.08)] p-1.5 text-xs animate-popover"
        :style="{ bottom: anchor.bottom + 'px', left: anchor.left + 'px' }"
      >
        <div class="px-2.5 py-1.5 text-[11px] font-medium text-[#8A8A93] flex items-center justify-between">
          <span>常用指令 · 点击插入</span>
          <button type="button" title="关闭" class="w-7 h-7 rounded-lg pressable text-[#8A8A93] hover:bg-[#F4F4F5] flex items-center justify-center" @click="open = false" aria-label="关闭">
            <X class="w-3.5 h-3.5" />
          </button>
        </div>
        <button
          v-for="snippet in SNIPPETS"
          :key="snippet.label"
          type="button"
          class="w-full min-h-[38px] px-2.5 py-2 rounded-xl text-left pressable hover:bg-[#F4F4F5] text-[#111113]"
          @click="pick(snippet.text)"
        >
          <div class="font-medium">{{ snippet.label }}</div>
          <div class="text-[11px] text-[#8A8A93] truncate">{{ snippet.text }}</div>
        </button>
      </div>
    </Teleport>
  </div>
</template>
