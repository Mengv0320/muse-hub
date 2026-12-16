<script setup lang="ts">
defineProps<{ message: string; retrying?: boolean; unsupported?: boolean }>()
const emit = defineEmits<{ (e: 'retry'): void }>()
</script>

<template>
  <div
    class="flex items-start justify-between gap-2 rounded-lg px-3 py-2 text-[11px]"
    :class="unsupported
      ? 'bg-[#F4F4F5] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#C9CDD4]'
      : 'bg-[#FEF2F2] text-[#DC2626] dark:bg-[#2A1A1A]'"
  >
    <span class="min-w-0 break-words">{{ message }}</span>
    <button
      v-if="!unsupported"
      type="button"
      class="shrink-0 underline disabled:opacity-50"
      :disabled="!!retrying"
      @click="emit('retry')"
    >
      {{ retrying ? $t('agents.0571') : $t('agents.0572') }}
    </button>
  </div>
</template>
