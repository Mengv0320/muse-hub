<!-- 挂载点：AgentNativeProfilePane 运维区；props: agentId/disabled；emits: toast(message) -->
<template>
  <section
    class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]"
  >
    <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0346') }}</h3>
    <p class="mt-1 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0347') }}</p>
    <div class="mt-3 grid gap-2 sm:grid-cols-2">
      <button
        type="button"
        class="flex h-11 min-h-10 items-center justify-center gap-2 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] transition hover:border-[#2563EB] hover:text-[#2563EB] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA] dark:hover:text-[#60A5FA]"
        :disabled="disabled || busy !== ''"
        @click="exportDyi"
      >
        <Loader2 v-if="busy === 'dyi'" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <Archive v-else class="h-4 w-4" aria-hidden="true" />
        <span>{{ $t('agents.0348') }}</span>
      </button>
      <button
        type="button"
        class="flex h-11 min-h-10 items-center justify-center gap-2 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] transition hover:border-[#EF4444] hover:text-[#DC2626] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#F87171] dark:hover:text-[#F87171]"
        :disabled="disabled || busy !== ''"
        @click="buildBugReport"
      >
        <Loader2 v-if="busy === 'report'" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <Bug v-else class="h-4 w-4" aria-hidden="true" />
        <span>{{ $t('agents.0349') }}</span>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { Archive, Bug, Loader2 } from 'lucide-vue-next'
import { downloadBugReport, downloadDyiExport } from '@/api/voiceAvatarDiag'

const props = withDefaults(defineProps<{ agentId: number; disabled?: boolean }>(), {
  disabled: false,
})
const emit = defineEmits<{ (e: 'toast', message: string): void }>()
const busy = ref<'' | 'dyi' | 'report'>('')

async function exportDyi(): Promise<void> {
  if (!await confirmDialog(i18nText("agents.0342"))) return
  busy.value = 'dyi'
  try {
    const name = await downloadDyiExport(props.agentId)
    emit('toast', i18nText("agents.0343", { 0: name }))
  } catch (error) {
    emit('toast', error instanceof Error ? error.message : i18nText("settings.0104"))
  } finally {
    busy.value = ''
  }
}

async function buildBugReport(): Promise<void> {
  if (!await confirmDialog(i18nText("agents.0344"))) return
  busy.value = 'report'
  try {
    const name = await downloadBugReport(props.agentId)
    emit('toast', i18nText("agents.0343", { 0: name }))
  } catch (error) {
    emit('toast', error instanceof Error ? error.message : i18nText("agents.0345"))
  } finally {
    busy.value = ''
  }
}
</script>
