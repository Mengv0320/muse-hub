<!-- 挂载点：FleetControlDrawer「原生能力」Tab；props: agent: AgentOut；emits: toast({text,tone}) -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref, watch } from 'vue'
import { Box, Cloud, Mic } from 'lucide-vue-next'
import type { AgentOut } from '@/types/agents'
import VoiceDictationButton from '@/components/chat/VoiceDictationButton.vue'
import AgentNativeProfilePane from './AgentNativeProfilePane.vue'
import CloudSessionsModal from './CloudSessionsModal.vue'
import FirewallRulesPane from './FirewallRulesPane.vue'
import MuseExtensionsPanel from './MuseExtensionsPanel.vue'
import SpaceRunnerModal from './SpaceRunnerModal.vue'

const props = defineProps<{ agent: AgentOut }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const cloudOpen = ref(false)
const runnerOpen = ref(false)
const transcript = ref('')

function paneToast(payload: { text: string; tone: 'info' | 'success' | 'error' }) {
  emit('toast', payload)
}

function onTranscribed(text: string) {
  transcript.value = text
  emit('toast', { text: i18nText("agents.0580"), tone: 'success' })
}

watch(() => props.agent.id, () => {
  transcript.value = ''
  cloudOpen.value = false
  runnerOpen.value = false
})
</script>

<template>
  <section class="space-y-4">
    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <Mic :size="16" class="text-[#2563EB] dark:text-[#60A5FA]" />
          <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0581') }}</h3>
        </div>
        <VoiceDictationButton :agent-id="agent.id" @transcribed="onTranscribed" @error="paneToast({ text: $event, tone: 'error' })" />
      </div>
      <textarea
        v-model="transcript"
        rows="2"
        readonly
        :placeholder="$t('agents.0886')"
        class="mt-2 w-full resize-none rounded-lg border border-[#EAEAEF] bg-[#F7F7F8] px-3 py-2 text-[12px] text-[#111113] outline-none dark:border-[#2A2A31] dark:bg-[#111113] dark:text-[#E5E6EB]"
      />
      <p class="mt-1 text-[11px] text-[#8A8A93]">{{ $t('agents.0582') }}</p>
    </div>

    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0583') }}</h3>
      <p class="mt-1 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0584') }}</p>
      <div class="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          class="flex min-h-10 items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] hover:border-[#2563EB] hover:text-[#2563EB] dark:border-[#2A2A31] dark:text-[#E5E6EB]"
          @click="cloudOpen = true"
        >
          <Cloud :size="14" />{{ $t('settings.0073') }}</button>
        <button
          type="button"
          class="flex min-h-10 items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] hover:border-[#2563EB] hover:text-[#2563EB] dark:border-[#2A2A31] dark:text-[#E5E6EB]"
          @click="runnerOpen = true"
        >
          <Box :size="14" />{{ $t('agents.0585') }}</button>
      </div>
    </div>

    <FirewallRulesPane :agent-id="agent.id" @toast="paneToast" />

    <MuseExtensionsPanel :agent="agent" @toast="paneToast" />

    <AgentNativeProfilePane :agent-id="agent.id" :agent-status="agent.status" :agent-step="agent.current_step" :agent-progress="agent.progress" />

    <CloudSessionsModal :open="cloudOpen" :agent="agent" @close="cloudOpen = false" @toast="paneToast" />
    <SpaceRunnerModal :open="runnerOpen" :agent="agent" @close="runnerOpen = false" @toast="paneToast" />
  </section>
</template>
