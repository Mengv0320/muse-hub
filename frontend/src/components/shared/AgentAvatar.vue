<template>
  <span class="inline-flex shrink-0 items-center justify-center overflow-hidden" :class="toneClass">
    <video
      v-if="videoUrl"
      :src="videoUrl"
      data-testid="agent-avatar-video"
      class="h-full w-full object-cover"
      autoplay
      loop
      muted
      playsinline
      aria-hidden="true"
    ></video>
    <img
      v-else-if="previewUrl"
      :src="previewUrl"
      data-testid="agent-avatar-image"
      class="h-full w-full object-cover"
      alt=""
      aria-hidden="true"
    />
    <span v-else aria-hidden="true">{{ initials }}</span>
  </span>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { avatarThumbnail, avatarVideo, type AvatarState } from '@/api/voiceAvatarDiag'
import { loadAgentAvatar } from '@/composables/useAgentAvatars'
import { avatarMotionEnabled } from '@/composables/useAvatarMotion'
import type { AgentStatus } from '@/types/agents'
import { avatarSceneAssetId, resolveAvatarScene } from '@/utils/avatarScene'

const props = withDefaults(defineProps<{
  agentId: number
  name?: string
  toneClass?: string
  agentStatus?: AgentStatus | null
  agentStep?: string | null
  agentProgress?: number | null
}>(), {
  name: '',
  toneClass: '',
  agentStatus: null,
  agentStep: null,
  agentProgress: null,
})

const avatar = ref<AvatarState | null>(null)
const previewUrl = ref('')
const videoUrl = ref('')
let requestSeq = 0
let mediaSeq = 0

const initials = computed(() => (props.name || '?').trim().slice(0, 2).toUpperCase())
const previewAsset = computed(
  () =>
    avatar.value?.assets.find((a) => (a.id === 'portrait.base' || a.id === 'status.idle') && a.preview_path) ??
    avatar.value?.assets.find((a) => a.preview_path),
)
const scene = computed(() => resolveAvatarScene(props.agentStatus, props.agentStep, props.agentProgress))
const videoAsset = computed(
  () =>
    avatar.value?.assets.find((a) => a.id === avatarSceneAssetId(scene.value) && a.video_path) ??
    avatar.value?.assets.find((a) => a.id === 'status.idle' && a.video_path) ??
    avatar.value?.assets.find((a) => a.video_path),
)

function releaseMedia(): void {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  if (videoUrl.value) URL.revokeObjectURL(videoUrl.value)
  previewUrl.value = ''
  videoUrl.value = ''
}

async function refreshMedia(): Promise<void> {
  const seq = ++mediaSeq
  releaseMedia()
  const p = previewAsset.value
  const v = videoAsset.value
  if (p?.preview_path) {
    try {
      const blob = await avatarThumbnail(props.agentId, p.preview_path)
      if (seq === mediaSeq) previewUrl.value = URL.createObjectURL(blob)
    } catch { /* fall back to initials */ }
  }
  if (!avatarMotionEnabled.value || !v?.video_path) return
  try {
    const blob = await avatarVideo(props.agentId, v.video_path)
    if (seq === mediaSeq) videoUrl.value = URL.createObjectURL(blob)
  } catch { /* keep the still preview */ }
}

async function load(): Promise<void> {
  const seq = ++requestSeq
  avatar.value = null
  mediaSeq += 1
  releaseMedia()
  const next = await loadAgentAvatar(props.agentId)
  if (seq !== requestSeq || !next) return
  avatar.value = next
  await refreshMedia()
}

watch(() => props.agentId, load, { immediate: true })
watch(avatarMotionEnabled, refreshMedia)
watch(scene, () => { if (avatar.value) void refreshMedia() })
onBeforeUnmount(() => {
  requestSeq += 1
  mediaSeq += 1
  releaseMedia()
})
</script>
