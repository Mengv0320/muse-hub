<script setup lang="ts">
import { ref } from 'vue'
import { UserX } from 'lucide-vue-next'
import type { EmailOwner } from '@/api/nativeExtras'

const props = defineProps<{ owners: EmailOwner[]; revoking: string }>()
const emit = defineEmits<{ revoke: [owner: EmailOwner] }>()

const confirmRevoke = ref('')

function requestRevoke(owner: EmailOwner) {
  confirmRevoke.value = confirmRevoke.value === owner.id ? '' : owner.id
}

function confirm(owner: EmailOwner) {
  confirmRevoke.value = ''
  emit('revoke', owner)
}

function formatDate(value?: string | null): string {
  if (!value) return '时间未知'
  const parsed = new Date(value)
  return Number.isNaN(parsed.getTime()) ? '时间未知' : parsed.toLocaleDateString('zh-CN')
}
</script>

<template>
  <section class="space-y-2">
    <div class="flex items-center justify-between">
      <h3 class="text-xs font-semibold text-slate-800 dark:text-slate-200">授权邮箱</h3>
      <span class="text-[10px] text-slate-400 dark:text-slate-500">{{ props.owners.length }} 个</span>
    </div>
    <p v-if="!props.owners.length" class="rounded-xl border border-dashed border-slate-200 px-4 py-5 text-center text-[11px] text-slate-400 dark:border-slate-700 dark:text-slate-500">
      暂无额外授权邮箱
    </p>
    <div
      v-for="owner in props.owners"
      :key="owner.id"
      class="rounded-xl border border-slate-200 px-3 py-2.5 dark:border-slate-800"
    >
      <div class="flex items-center justify-between gap-2">
        <div class="min-w-0">
          <p class="truncate text-[12px] font-medium text-slate-800 dark:text-slate-200">{{ owner.email_address }}</p>
          <p class="text-[10px] text-slate-400 dark:text-slate-500">授权于 {{ formatDate(owner.created_at) }}</p>
        </div>
        <button
          class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[#FDECEC] px-2 py-1 text-[11px] text-[#D83931] hover:bg-[#FDECEC] dark:border-[#4A2626] dark:text-[#FF8A80] dark:hover:bg-[#4A2626]"
          :disabled="props.revoking === owner.id"
          @click="requestRevoke(owner)"
        >
          <UserX class="h-3 w-3" />撤销
        </button>
      </div>
      <div v-if="confirmRevoke === owner.id" class="mt-2 flex items-center justify-between rounded-lg bg-[#FFF7E6] px-2.5 py-2 dark:bg-[#3D2E14]">
        <span class="text-[10px] text-[#AD6800] dark:text-[#FFC069]">确认撤销该邮箱的访问授权？</span>
        <span class="flex items-center gap-1.5">
          <button
            class="rounded-md bg-[#D83931] px-2 py-1 text-[10px] font-medium text-white disabled:opacity-50"
            :disabled="props.revoking === owner.id"
            @click="confirm(owner)"
          >确认撤销</button>
          <button class="rounded-md px-1.5 py-1 text-[10px] text-slate-500 dark:text-slate-400" @click="confirmRevoke = ''">取消</button>
        </span>
      </div>
    </div>
  </section>
</template>
