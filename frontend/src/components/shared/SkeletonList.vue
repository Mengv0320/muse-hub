<script setup lang="ts">
withDefaults(defineProps<{ rows?: number }>(), { rows: 5 })
</script>

<template>
  <div role="status" aria-label="加载中" class="space-y-2 p-2">
    <div v-for="n in rows" :key="n" class="h-9 rounded-xl bg-[#ECECEF] dark:bg-[#24262E] animate-pulse" />
    <span class="sr-only">加载中...</span>
  </div>
</template>
