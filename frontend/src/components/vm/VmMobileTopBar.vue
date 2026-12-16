<script setup lang="ts">
import { ChevronLeft, SlidersHorizontal } from 'lucide-vue-next'
import type { AgentOut } from '@/types/muse'

defineProps<{ agent: AgentOut; active: boolean; isUserControl: boolean }>()
const emit = defineEmits<{ close: []; openTools: [] }>()
</script>

<template>
  <header class="lg:hidden shrink-0 bg-[#0B0F17] text-white" style="padding-top: max(env(safe-area-inset-top, 0px), 8px)">
    <div class="h-12 px-2.5 flex items-center gap-2">
      <button class="w-9 h-9 rounded-full flex items-center justify-center text-white/75 active:bg-white/10" :aria-label="$t('vm.0037')" @click="emit('close')" :title="$t('vm.0037')">
        <ChevronLeft class="w-5 h-5" />
      </button>
      <div class="min-w-0 flex-1">
        <p class="text-[13px] font-semibold leading-tight truncate">{{ agent.display_name }}</p>
        <p class="text-[10px] leading-tight text-white/45 truncate">
          @{{ agent.handle }} · {{ active ? (isUserControl ? $t('vm.0155') : $t('vm.0156')) : $t('vm.0157') }}
        </p>
      </div>
      <span class="w-2 h-2 rounded-full shrink-0" :class="active ? (isUserControl ? 'bg-[#00B96B]' : 'bg-[#60A5FA] animate-pulse') : 'bg-white/30'" />
      <button class="w-9 h-9 rounded-full flex items-center justify-center text-white/75 active:bg-white/10" :aria-label="$t('vm.0146')" @click="emit('openTools')" :title="$t('vm.0146')">
        <SlidersHorizontal class="w-[18px] h-[18px]" />
      </button>
    </div>
  </header>
</template>
