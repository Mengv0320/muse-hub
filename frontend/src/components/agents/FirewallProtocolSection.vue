<!-- 供 FirewallRulesPane 内嵌；props: protocols:FirewallProtocol[]、busy:boolean；emits: save({key,mode}) -->
<template>
  <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
    <div class="flex items-start justify-between gap-2">
      <div>
        <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0405') }}</h4>
        <p class="mt-0.5 text-[11px] text-[#52525B] dark:text-[#A9AEB8]">{{ $t('agents.0406') }}</p>
      </div>
      <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]">
        {{ protocols.length }}{{ $t('agents.0402') }}</span>
    </div>

    <p v-if="!protocols.length" class="mt-3 text-[11px] text-[#8A8A93] dark:text-[#8A8A93]">{{ $t('agents.0407') }}</p>
    <ul v-else class="mt-3 space-y-2">
      <li
        v-for="protocol in protocols"
        :key="protocol.key"
        class="rounded-lg border border-[#F1F1F3] px-2.5 py-2 dark:border-[#2A2A31]"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="min-w-0">
            <p class="truncate text-[11px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ protocol.title }}</p>
            <p class="mt-0.5 truncate text-[10px] text-[#8A8A93] dark:text-[#8A8A93]">
              <span v-if="protocol.ports.length">{{ $t('agents.0408') }}{{ protocol.ports.join(' / ') }}</span>
              <span v-if="protocol.description">· {{ protocol.description }}</span>
            </p>
          </div>
          <div class="flex shrink-0 gap-1">
            <button
              v-for="mode in optionsOf(protocol)"
              :key="mode"
              type="button"
              class="min-h-[40px] rounded-lg px-2.5 text-[10px] font-medium disabled:opacity-50 sm:min-h-[30px]"
              :class="
                protocol.mode === mode
                  ? 'bg-[#18181B] text-white'
                  : 'bg-[#F4F4F5] text-[#52525B] hover:bg-[#EAEAEF] dark:bg-[#1E1F24] dark:text-[#A9AEB8] dark:hover:bg-[#2A2A31]'
              "
              :disabled="busy"
              :aria-pressed="protocol.mode === mode"
              @click="pick(protocol.key, mode)"
            >
              {{ modeLabel(mode) }}
            </button>
          </div>
        </div>

        <div
          v-if="pending && pending.key === protocol.key"
          class="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#FEF3C7] px-2.5 py-1.5 dark:bg-[#2B2417]"
        >
          <p class="text-[10px] text-[#B45309] dark:text-[#FCD34D]">{{ $t('agents.0409') }}{{ protocol.title }}{{ $t('agents.0410') }}{{ modeLabel(pending.mode) }}」？
          </p>
          <div class="flex gap-1">
            <button
              type="button"
              class="min-h-[40px] rounded-lg bg-[#DC2626] px-2.5 text-[10px] font-medium text-white disabled:opacity-50 sm:min-h-[28px]"
              :disabled="busy"
              @click="confirm"
            >{{ $t('agents.0411') }}</button>
            <button
              type="button"
              class="min-h-[40px] rounded-lg border border-[#EAEAEF] px-2.5 text-[10px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8] sm:min-h-[28px]"
              @click="pending = null"
            >{{ $t('agents.0048') }}</button>
          </div>
        </div>
      </li>
    </ul>
  </div>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref } from 'vue'
import type { FirewallProtocol } from '@/api/firewallNative'

defineProps<{ protocols: FirewallProtocol[]; busy: boolean }>()
const emit = defineEmits<{ (e: 'save', payload: { key: string; mode: string }): void }>()

const pending = ref<{ key: string; mode: string } | null>(null)
const labels: Record<string, string> = { deny: i18nText("agents.0403"), ask: i18nText("agents.0396"), allow: i18nText("agents.0404") }

function modeLabel(mode: string): string {
  return labels[mode] || mode
}

function optionsOf(protocol: FirewallProtocol): string[] {
  return protocol.mode_options.length ? protocol.mode_options : [protocol.mode]
}

function pick(key: string, mode: string): void {
  pending.value = { key, mode }
}

function confirm(): void {
  if (!pending.value) return
  emit('save', { ...pending.value })
  pending.value = null
}
</script>
