<script setup lang="ts">
withDefaults(defineProps<{ rows?: number }>(), { rows: 5 })
</script>

<template>
  <div role="status" :aria-label="$t('agents.0487')" class="space-y-2 p-2">
    <div v-for="n in rows" :key="n" class="h-9 rounded-xl bg-[#ECECEF] dark:bg-[#24262E] animate-pulse" />
    <span class="sr-only">{{ $t('common.0028') }}</span>
  </div>
</template>
