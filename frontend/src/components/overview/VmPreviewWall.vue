<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onMounted, ref } from 'vue'
import { useVisibilityPoll } from '@/composables/useVisibilityPoll'
import { Monitor, MonitorOff, MousePointerClick, RefreshCw } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { vmMediaOpsApi, type VmPreviewItem } from '@/api/vmMediaOps'
import type { AgentOut } from '@/types/muse'

const props = defineProps<{ agents?: AgentOut[] }>()
const emit = defineEmits<{ (e: 'takeover', item: VmPreviewItem): void }>()

const items = ref<VmPreviewItem[]>([])
const failed = ref(0)
const loading = ref(false)
const error = ref('')
const updatedAt = ref('')

const allowed = computed(() => (props.agents ? new Set(props.agents.map((a) => a.id)) : null))
const visible = computed(() =>
  allowed.value ? items.value.filter((item) => allowed.value?.has(item.agent_id)) : items.value,
)

function titleOf(item: VmPreviewItem): string {
  return item.page_title || item.domain || i18nText("tasks.0061")
}

async function load(silent = false) {
  if (!silent) loading.value = true
  try {
    const res = await vmMediaOpsApi.getVmPreviews()
    items.value = res.items
    failed.value = res.failed.length
    error.value = ''
    updatedAt.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : i18nText("tasks.0062")
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
useVisibilityPoll(() => load(true), 15000)
</script>

<template>
  <section class="rounded-2xl border border-[#EAEAEF] bg-white overflow-hidden">
    <div class="px-4 py-3 flex items-center gap-2.5 border-b border-[#F1F1F3]">
      <Monitor class="w-4 h-4 text-[#6E6E77] shrink-0" />
      <div class="min-w-0 flex items-center gap-2">
        <h3 class="text-[13px] font-semibold text-[#111113]">{{ $t('tasks.0063') }}</h3>
        <span class="text-[11px] text-[#8A8A93]">
          {{ visible.length }}{{ $t('tasks.0064') }}<span v-if="updatedAt"> · {{ updatedAt }}</span>
          <span v-if="failed" class="text-[#D97706]"> · {{ failed }}{{ $t('tasks.0008') }}</span>
        </span>
      </div>
      <button
        class="ml-auto w-7 h-7 rounded-lg text-[#8A8A93] hover:text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-40 flex items-center justify-center pressable"
        :disabled="loading"
        :title="$t('common.4243')"
        @click="load()"
       :aria-label="$t('common.4243')">
        <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': loading }" />
      </button>
    </div>

    <div v-if="error" class="px-4 py-2 text-[11px] text-[#DC2626] bg-[#FEF2F2]">{{ error }}</div>

    <div v-if="!visible.length" class="px-4 py-3.5 flex items-center gap-2 text-[11.5px] text-[#8A8A93]">
      <MonitorOff class="w-3.5 h-3.5 shrink-0" />
      <span>{{ $t('tasks.0065') }}</span>
    </div>

    <div v-else class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3 p-4">
      <article
        v-for="item in visible"
        :key="`${item.agent_id}-${item.browser_task_id}`"
        class="rounded-xl border border-[#EAEAEF] bg-white overflow-hidden hover:border-[#D0D0D8] hover:shadow-[0_4px_16px_rgba(0,0,0,0.05)] transition-[border-color,box-shadow]"
      >
        <div class="relative aspect-video bg-[#111113] overflow-hidden">
          <img
            v-if="item.preview_url"
            :src="item.preview_url"
            :alt="titleOf(item)"
            class="w-full h-full object-cover"
            loading="lazy"
            referrerpolicy="no-referrer"
          />
          <div v-else class="absolute inset-0 flex items-center justify-center text-white/30">
            <Monitor class="w-9 h-9" />
          </div>
          <span class="absolute top-2 left-2 px-2 py-0.5 rounded-full bg-black/55 backdrop-blur-sm text-white text-[10px] font-medium">
            @{{ item.handle }}
          </span>
          <span class="absolute top-2 right-2 px-2 py-0.5 rounded-full bg-black/55 backdrop-blur-sm text-white text-[10px] tabular-nums">
            {{ item.step_count }}{{ $t('tasks.0066') }}</span>
        </div>
        <div class="p-3 space-y-2">
          <p class="text-xs font-semibold text-[#111113] truncate" :title="titleOf(item)">{{ titleOf(item) }}</p>
          <div class="flex items-center justify-between gap-2 text-[10px]">
            <span class="text-[#8A8A93] truncate">{{ item.domain || $t('tasks.0067') }}</span>
            <span
              class="shrink-0 font-medium"
              :class="item.display_status.includes($t('agents.0829')) ? 'text-amber-600' : 'text-[#18181B]'"
            >{{ item.display_status }}</span>
          </div>
          <button
            class="w-full h-8 rounded-lg bg-[#F4F4F6] hover:bg-[#E4E4E8] text-[#18181B] text-[11px] font-medium pressable inline-flex items-center justify-center gap-1"
            @click="emit('takeover', item)"
          >
            <MousePointerClick class="w-3.5 h-3.5" />{{ $t('tasks.0068') }}</button>
        </div>
      </article>
    </div>
  </section>
</template>
