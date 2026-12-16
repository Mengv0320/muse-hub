<!-- 挂载点：AgentNativeProfilePane 渠道区；props: channels/updatedMs/error；emits: refresh() -->
<template>
  <section
    class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]"
  >
    <header class="flex items-center justify-between gap-3">
      <div>
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0296') }}</h3>
        <p class="text-[12px] text-[#52525B] dark:text-[#A1A1AA]">
          {{ channels.length }}{{ $t('agents.0297') }}{{ updatedLabel }}
        </p>
      </div>
      <button
        type="button"
        class="flex h-10 min-h-10 min-w-10 items-center justify-center rounded-lg border border-[#EAEAEF] text-[#111113] transition hover:border-[#2563EB] hover:text-[#2563EB] dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA] dark:hover:text-[#60A5FA]"
        :aria-label="$t('common.0169')"
        @click="emit('refresh')"
       :title="$t('common.0169')">
        <RefreshCw class="h-4 w-4" aria-hidden="true" />
      </button>
    </header>

    <p
      v-if="error"
      class="mt-3 rounded-lg bg-[#EF4444]/10 px-3 py-2 text-[12px] text-[#DC2626] dark:bg-[#EF4444]/15 dark:text-[#F87171]"
    >
      {{ error }}
    </p>

    <ul v-else-if="channels.length" class="mt-3 divide-y divide-[#EAEAEF] dark:divide-[#2A2A31]">
      <li
        v-for="channel in channels"
        :key="channel.provider"
        class="flex items-center justify-between gap-3 py-2.5"
      >
        <div class="min-w-0">
          <p class="truncate text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">
            {{ channel.label || channel.provider }}
          </p>
          <p class="truncate text-[11px] text-[#52525B] dark:text-[#A1A1AA]">
            {{ channel.detail || channel.status || $t('agents.0298') }}
          </p>
        </div>
        <div class="flex shrink-0 items-center gap-1.5">
          <span
            class="rounded-[4px] px-1.5 py-0.5 text-[11px]"
            :class="statusClass(channel)"
          >
            {{ statusText(channel) }}
          </span>
          <span
            class="rounded-[4px] px-1.5 py-0.5 text-[11px]"
            :class="
              channel.enabled
                ? 'bg-[#18181B]/10 text-[#2563EB] dark:bg-[#60A5FA]/15 dark:text-[#60A5FA]'
                : 'bg-[#EAEAEF] text-[#52525B] dark:bg-[#2A2A31] dark:text-[#A1A1AA]'
            "
          >
            {{ channel.enabled ? $t('agents.0299') : $t('agents.0300') }}
          </span>
        </div>
      </li>
    </ul>
    <p v-else class="mt-3 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0301') }}</p>
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import type { ChannelStatusRow } from '@/api/voiceAvatarDiag'

const props = defineProps<{
  channels: ChannelStatusRow[]
  updatedMs?: number | null
  error?: string
}>()
const emit = defineEmits<{ (e: 'refresh'): void }>()

const updatedLabel = computed(() => {
  if (!props.updatedMs) return i18nText("agents.0284")
  return i18nText("agents.0292", { 0: new Date(props.updatedMs).toLocaleString('zh-CN', { hour12: false }) })
})

function statusText(channel: ChannelStatusRow): string {
  if (channel.running) return i18nText("agents.0293")
  if (channel.linked) return i18nText("agents.0294")
  return i18nText("agents.0295")
}

function statusClass(channel: ChannelStatusRow): string {
  if (channel.running) {
    return 'bg-[#18181B]/10 text-[#2563EB] dark:bg-[#60A5FA]/15 dark:text-[#60A5FA]'
  }
  if (channel.linked) {
    return 'bg-[#10B981]/10 text-[#059669] dark:bg-[#10B981]/15 dark:text-[#34D399]'
  }
  return 'bg-[#EAEAEF] text-[#52525B] dark:bg-[#2A2A31] dark:text-[#A1A1AA]'
}
</script>
