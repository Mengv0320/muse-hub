<!-- 挂载点：AgentNativeProfilePane 运维区；props: agentId/disabled；emits: toast(message) -->
<template>
  <section
    class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]"
  >
    <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">归档与诊断</h3>
    <p class="mt-1 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">
      导出会打包该 Agent 的个人数据；诊断日志包需在 VM 内生成，耗时较长。
    </p>
    <div class="mt-3 grid gap-2 sm:grid-cols-2">
      <button
        type="button"
        class="flex h-11 min-h-10 items-center justify-center gap-2 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] transition hover:border-[#2563EB] hover:text-[#2563EB] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA] dark:hover:text-[#60A5FA]"
        :disabled="disabled || busy !== ''"
        @click="exportDyi"
      >
        <Loader2 v-if="busy === 'dyi'" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <Archive v-else class="h-4 w-4" aria-hidden="true" />
        <span>导出个人数据归档</span>
      </button>
      <button
        type="button"
        class="flex h-11 min-h-10 items-center justify-center gap-2 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] transition hover:border-[#EF4444] hover:text-[#DC2626] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#F87171] dark:hover:text-[#F87171]"
        :disabled="disabled || busy !== ''"
        @click="buildBugReport"
      >
        <Loader2 v-if="busy === 'report'" class="h-4 w-4 animate-spin" aria-hidden="true" />
        <Bug v-else class="h-4 w-4" aria-hidden="true" />
        <span>生成 VM 诊断日志包</span>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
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
  if (!await confirmDialog('确认导出该 Agent 的个人数据归档（DYI）？')) return
  busy.value = 'dyi'
  try {
    const name = await downloadDyiExport(props.agentId)
    emit('toast', `已开始下载 ${name}`)
  } catch (error) {
    emit('toast', error instanceof Error ? error.message : 'DYI 导出失败')
  } finally {
    busy.value = ''
  }
}

async function buildBugReport(): Promise<void> {
  if (!await confirmDialog('确认在 VM 内生成诊断日志包？可能需要数分钟。')) return
  busy.value = 'report'
  try {
    const name = await downloadBugReport(props.agentId)
    emit('toast', `已开始下载 ${name}`)
  } catch (error) {
    emit('toast', error instanceof Error ? error.message : '诊断日志包生成失败')
  } finally {
    busy.value = ''
  }
}
</script>
