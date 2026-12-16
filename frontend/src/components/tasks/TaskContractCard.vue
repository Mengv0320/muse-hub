<script setup lang="ts">
import { ref, watch } from 'vue'
import { ThumbsDown, ThumbsUp } from 'lucide-vue-next'
import type { TaskOut } from '@/types/tasks'

const props = defineProps<{ task: TaskOut }>()
const emit = defineEmits<{
  (e: 'review', payload: { taskId: number; action: 'approve' | 'reject'; note: string; checked: number[] }): void
}>()

const checked = ref<number[]>([])
const note = ref('')
const submitting = ref(false)

watch(
  () => props.task.id,
  () => {
    checked.value = []
    note.value = ''
    submitting.value = false
  },
)

function safeArtifactUrl(url: string): string | null {
  if (!url || /[\u0000-\u001F\u007F]/.test(url)) return null
  if (url.startsWith('/')) return url.startsWith('/api/media/') ? url : null
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? url : null
  } catch {
    return null
  }
}

function submit(action: 'approve' | 'reject') {
  if (submitting.value) return
  submitting.value = true
  emit('review', { taskId: props.task.id, action, note: note.value.trim(), checked: checked.value })
  window.setTimeout(() => { submitting.value = false }, 1500)
}
</script>

<template>
  <div
    v-if="task.expected_output || task.acceptance_criteria.length || task.artifacts.length || task.status === 'waiting_human'"
    class="rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] p-2.5 space-y-2"
  >
    <p class="text-[11px] font-semibold text-[#111113]">{{ $t('tasks.0358') }}</p>
    <div v-if="task.expected_output">
      <p class="text-[10px] text-[#8A8A93] mb-0.5">{{ $t('tasks.0168') }}</p>
      <p class="text-[11px] text-[#52525B] leading-relaxed whitespace-pre-wrap break-words">{{ task.expected_output }}</p>
    </div>
    <div v-if="task.acceptance_criteria.length && task.status !== 'waiting_human'">
      <p class="text-[10px] text-[#8A8A93] mb-1">{{ $t('tasks.0169') }}</p>
      <ul class="space-y-1">
        <li v-for="(item, index) in task.acceptance_criteria" :key="index" class="flex gap-1.5 text-[11px] text-[#52525B] leading-snug">
          <span class="mt-1 w-1 h-1 rounded-full bg-[#A1A1AA] shrink-0" />
          <span class="break-words">{{ item }}</span>
        </li>
      </ul>
    </div>
    <div v-if="task.artifacts.length">
      <p class="text-[10px] text-[#8A8A93] mb-1">{{ $t('tasks.0359') }}{{ task.artifacts.length }}）</p>
      <div class="space-y-1">
        <template v-for="item in task.artifacts" :key="item.url">
          <a v-if="safeArtifactUrl(item.url)" :href="safeArtifactUrl(item.url) || undefined" target="_blank" rel="noopener noreferrer" class="block text-[11px] text-[#111113] underline underline-offset-2 truncate hover:text-[#52525B]">{{ item.name }} · {{ item.kind }}</a>
          <span v-else class="block text-[11px] text-[#8A8A93] truncate">{{ item.name }} · {{ item.kind }}{{ $t('tasks.0360') }}</span>
        </template>
      </div>
    </div>
    <div v-if="task.status === 'waiting_human'" class="pt-2 border-t border-[#EAEAEF] space-y-1.5">
      <p class="text-[10px] font-semibold text-[#111113]">{{ $t('tasks.0361') }}</p>
      <label v-for="(item, index) in task.acceptance_criteria" :key="index" class="flex items-start gap-1.5 text-[11px] text-[#52525B] leading-snug cursor-pointer">
        <input v-model="checked" type="checkbox" :value="index" class="mt-0.5" />
        <span class="break-words">{{ item }}</span>
      </label>
      <p v-if="!task.acceptance_criteria.length" class="text-[11px] text-[#8A8A93]">{{ $t('tasks.0362') }}</p>
      <textarea v-model="note" rows="2" :placeholder="$t('tasks.0396')" class="w-full text-[16px] sm:text-[11px] border border-[#EAEAEF] rounded-lg px-2 py-1.5 bg-white text-[#111113] outline-none resize-none focus:border-[#C7C7D1]" />
      <div class="flex items-center gap-1.5">
        <button :disabled="submitting" class="min-h-[40px] px-3 rounded-lg bg-[#18181B] hover:bg-[#27272A] text-white text-[11px] font-medium inline-flex items-center gap-1 disabled:opacity-50 disabled:cursor-not-allowed" @click="submit('approve')">
          <ThumbsUp class="w-3 h-3" />{{ $t('tasks.0363') }}</button>
        <button :disabled="submitting || !note.trim()" class="min-h-[40px] px-3 rounded-lg border border-[#EAEAEF] text-[#52525B] hover:bg-[#F4F4F5] text-[11px] font-medium inline-flex items-center gap-1 disabled:opacity-50 disabled:cursor-not-allowed" @click="submit('reject')">
          <ThumbsDown class="w-3 h-3" />{{ $t('tasks.0364') }}</button>
      </div>
    </div>
  </div>
</template>
