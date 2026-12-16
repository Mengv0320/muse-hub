<script setup lang="ts">
import type { TaskOut } from '@/types/tasks'

defineProps<{ task: TaskOut }>()

function savedText(value?: string): string {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}
</script>

<template>
  <div v-if="task.checkpoint?.summary" class="rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] p-2.5 space-y-1.5" data-testid="task-checkpoint">
    <div class="flex items-center gap-2">
      <p class="text-[11px] font-semibold text-[#111113]">{{ $t('tasks.0355') }}</p>
      <span v-if="(task.attempt_count || 0) > 1" class="text-[10px] text-[#8A8A93]">{{ $t('tasks.0356') }} {{ task.attempt_count }} {{ $t('tasks.0357') }}</span>
      <span v-if="savedText(task.checkpoint.saved_at)" class="ml-auto text-[10px] text-[#8A8A93]">{{ savedText(task.checkpoint.saved_at) }}</span>
    </div>
    <p class="text-[11px] text-[#52525B] leading-relaxed whitespace-pre-wrap break-words">{{ task.checkpoint.summary }}</p>
  </div>
</template>
