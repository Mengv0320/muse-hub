<!-- 供 FirewallRulesPane 内嵌；props: inventory:FirewallInventory|null、error:string；无 emits -->
<template>
  <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
    <div class="flex items-start justify-between gap-2">
      <div>
        <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">全量授权资产清单</h4>
        <p class="mt-0.5 text-[11px] text-[#52525B] dark:text-[#A9AEB8]">网关返回的全部授权类别，按类别折叠查看。</p>
      </div>
      <span
        v-if="inventory"
        class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]"
      >
        {{ inventory.total_items }} 项 / {{ inventory.total_permissions }} 授权
      </span>
    </div>

    <p v-if="error" class="mt-3 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">
      {{ error }}
    </p>
    <p v-else-if="!inventory || !inventory.sections.length" class="mt-3 text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">
      暂无授权资产
    </p>
    <div v-else class="mt-3 space-y-2">
      <div
        v-for="(section, index) in inventory.sections"
        :key="section.category || index"
        class="rounded-lg border border-[#F1F1F3] dark:border-[#2A2A31]"
      >
        <button
          type="button"
          class="flex min-h-[40px] w-full items-center justify-between gap-2 px-2.5 py-2 text-left"
          :aria-expanded="isOpen(section.category, index)"
          @click="toggle(section.category, index)"
        >
          <span class="flex min-w-0 items-center gap-1.5">
            <ChevronRight
              :size="13"
              class="shrink-0 text-[#8A8A93] transition-transform dark:text-[#8A8A93]"
              :class="isOpen(section.category, index) ? 'rotate-90' : ''"
            />
            <span class="truncate text-[11px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ section.category }}</span>
          </span>
          <span class="shrink-0 text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ section.entries.length }} 项</span>
        </button>
        <ul v-if="isOpen(section.category, index)" class="space-y-1 border-t border-[#F1F1F3] px-2.5 py-2 dark:border-[#2A2A31]">
          <li v-for="(entry, entryIndex) in section.entries" :key="entry.id || `${entry.label}-${entryIndex}`" class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="truncate text-[11px] text-[#111113] dark:text-[#E5E6EB]">{{ entry.label }}</p>
              <p v-if="entry.description" class="truncate text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">{{ entry.description }}</p>
            </div>
            <span
              v-if="entry.status"
              class="shrink-0 rounded px-1.5 py-0.5 text-[10px]"
              :class="entry.status === 'granted'
                ? 'bg-[#ECFDF5] text-[#059669] dark:bg-[#223A2A] dark:text-[#34D399]'
                : 'bg-[#F4F4F5] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]'"
            >
              {{ statusLabel(entry.status) }}
            </span>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ChevronRight } from 'lucide-vue-next'
import type { FirewallInventory } from '@/api/firewallNative'

defineProps<{ inventory: FirewallInventory | null; error: string }>()

const open = ref<Record<string, boolean>>({})
const statusLabels: Record<string, string> = { granted: '已授权', denied: '已拒绝', pending: '待确认', ask: '询问' }

function statusLabel(status: string): string {
  return statusLabels[status] || status
}

function isOpen(category: string, index: number): boolean {
  return open.value[category] ?? index === 0
}

function toggle(category: string, index: number): void {
  open.value = { ...open.value, [category]: !isOpen(category, index) }
}
</script>
