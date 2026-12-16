<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Download, X } from 'lucide-vue-next'

const props = defineProps<{
  imageUrl: string | null
  video: { url: string; filename: string } | null
}>()
const emit = defineEmits<{ (e: 'close'): void }>()

const zoomed = ref(false)
const activeUrl = computed(() => props.video?.url ?? props.imageUrl ?? '')
const downloadName = computed(() => props.video?.filename ?? 'image')

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div
      v-if="imageUrl || video"
      class="fixed inset-0 z-[80] bg-black/85 backdrop-blur-sm flex items-center justify-center p-4 overflow-hidden animate-fade"
      @click.self="emit('close')"
    >
      <div class="absolute top-4 right-4 flex items-center gap-2 z-10">
        <a
          :href="activeUrl"
          :download="downloadName"
          target="_blank"
          rel="noopener"
          :title="$t('common.0889')"
          class="w-10 h-10 rounded-full bg-white/15 hover:bg-white/25 text-white flex items-center justify-center pressable"
        >
          <Download class="w-5 h-5" />
        </a>
        <button
          type="button"
          :title="$t('vm.0037')"
          class="w-10 h-10 rounded-full bg-white/15 hover:bg-white/25 text-white flex items-center justify-center pressable"
          @click="emit('close')"
         :aria-label="$t('vm.0037')">
          <X class="w-5 h-5" />
        </button>
      </div>

      <video
        v-if="video"
        :src="video.url"
        controls
        autoplay
        playsinline
        class="max-w-[92vw] max-h-[82vh] rounded-xl bg-black shadow-2xl"
        @click.stop
      />
      <img
        v-else-if="imageUrl"
        :src="imageUrl"
        :alt="downloadName"
        class="max-w-[92vw] max-h-[82vh] object-contain rounded-xl shadow-2xl transition-transform duration-200"
        :class="zoomed ? 'scale-150 cursor-zoom-out' : 'scale-100 cursor-zoom-in'"
        @click.stop="zoomed = !zoomed"
      />

      <p v-if="video" class="absolute bottom-4 left-1/2 -translate-x-1/2 max-w-[80vw] truncate text-xs text-white/80">
        {{ video.filename }}
      </p>
    </div>
  </Teleport>
</template>
