<script setup lang="ts">
defineProps<{ page: number; pages: number }>()
defineEmits<{ (e: 'prev'): void; (e: 'next'): void }>()
</script>

<template>
  <div v-if="pages > 1" class="flex items-center justify-center gap-2 py-2 text-[11px] text-[#8A8A93]">
    <button
      type="button"
      class="min-h-8 px-2 rounded-md border border-[#EAEAEF] bg-white disabled:opacity-40 hover:bg-[#F5F6F7]"
      :disabled="page <= 1"
      @click="$emit('prev')"
    >{{ $t('agents.0505') }}</button>
    <span class="tabular-nums">{{ page }} / {{ pages }}</span>
    <button
      type="button"
      class="min-h-8 px-2 rounded-md border border-[#EAEAEF] bg-white disabled:opacity-40 hover:bg-[#F5F6F7]"
      :disabled="page >= pages"
      @click="$emit('next')"
    >{{ $t('agents.0508') }}</button>
  </div>
</template>
