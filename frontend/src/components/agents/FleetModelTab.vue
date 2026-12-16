<script setup lang="ts">
import { computed } from 'vue'
import { Loader2 } from 'lucide-vue-next'
import type { FleetModel } from '@/api/fleetControl'

const props = defineProps<{ model: FleetModel | null; error?: string | null; busy: string; pending: string; retrying?: boolean }>()
const emit = defineEmits<{
  (e: 'update:pending', value: string): void
  (e: 'save'): void
  (e: 'retry'): void
}>()

const dirty = computed(
  () => !!props.model && !!props.pending.trim() && props.pending.trim() !== (props.model.selected || ''),
)
function cancel(): void {
  emit('update:pending', props.model?.selected || '')
}
</script>

<template>
  <div class="space-y-3">
    <div class="rounded-xl border border-[#F1F1F3] bg-[#F7F7F8] p-3 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <p class="text-[11px] text-[#8A8A93]">已生效模型</p>
      <p class="mt-1 break-all text-[14px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ model?.display_name || '未读取到' }}</p>
      <p class="mt-0.5 break-all font-mono text-[11px] text-[#8A8A93]">
        {{ model?.selected }}<template v-if="model?.default"> · 默认 {{ model.default }}</template>
      </p>
      <p v-if="error" class="mt-1 flex items-start justify-between gap-2 text-[11px] text-[#DC2626]">
        <span class="min-w-0 break-words">{{ error }}</span>
        <button type="button" class="shrink-0 underline disabled:opacity-50" :disabled="!!retrying" @click="emit('retry')">{{ retrying ? '重试中…' : '单独重试' }}</button>
      </p>
    </div>

    <div v-if="dirty" class="flex items-center gap-2 rounded-xl border border-[#D97706]/50 bg-[#FEF3C7] px-3 py-2 dark:bg-[#2B2417]">
      <div class="min-w-0 flex-1">
        <p class="text-[11px] text-[#B45309]">待保存（尚未生效）</p>
        <p class="break-all font-mono text-[11px] text-[#52525B] dark:text-[#C9CDD4]">{{ pending }}</p>
      </div>
      <button type="button" class="min-h-10 shrink-0 rounded-md bg-[#18181B] px-2.5 py-1 text-[11px] text-white disabled:opacity-50" :disabled="!!busy" @click="emit('save')">
        <Loader2 v-if="busy === 'model'" class="mr-1 inline h-3 w-3 animate-spin" />保存
      </button>
      <button type="button" class="min-h-10 shrink-0 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#34343C] dark:text-[#C9CDD4]" :disabled="!!busy" @click="cancel">还原</button>
    </div>

    <div v-if="model?.available?.length" class="space-y-1.5">
      <p class="text-[11px] text-[#8A8A93]">该账号可用模型（{{ model.available.length }}）</p>
      <button
        v-for="opt in model.available"
        :key="opt.id"
        type="button"
        :disabled="!!busy || opt.id === model.selected"
        class="flex min-h-10 w-full items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left disabled:cursor-default"
        :class="opt.id === model.selected ? 'border-[#2563EB] bg-[#F4F4F5] dark:bg-[#1E2430]' : 'border-[#F1F1F3] hover:border-[#2563EB]/60 dark:border-[#2A2A31]'"
        @click="emit('update:pending', opt.id)"
      >
        <span class="min-w-0 flex-1">
          <span class="block truncate text-[13px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ opt.display_name }}<span v-if="opt.preview" class="ml-1.5 rounded bg-[#FEF3C7] px-1 text-[10px] text-[#B45309]">预览</span></span>
          <span class="block truncate font-mono text-[10px] text-[#8A8A93]">{{ opt.id }}<template v-if="opt.context_window_tokens"> · {{ Math.round(opt.context_window_tokens / 1000) }}K 上下文</template></span>
        </span>
        <span v-if="opt.id === model.selected" class="shrink-0 text-[11px] font-medium text-[#2563EB]">使用中</span>
        <span v-else-if="dirty && opt.id === pending" class="shrink-0 text-[11px] font-medium text-[#B45309]">待保存</span>
        <Loader2 v-else-if="busy === 'model' && pending === opt.id" class="h-3.5 w-3.5 shrink-0 animate-spin text-[#2563EB]" />
      </button>
      <p v-if="model.available.length === 1" class="text-[11px] text-[#8A8A93]">Meta 目前只给这个账号开放了 {{ model.available[0].display_name }}，暂无其他模型可切换。</p>
    </div>
    <p v-else-if="model && !error" class="text-[11px] text-[#8A8A93]">该账号没有返回可用模型。</p>
  </div>
</template>
