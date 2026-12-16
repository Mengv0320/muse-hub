<!-- 挂载点：AgentNativeProfilePane 身份区；props: agentId/identity/avatar/busy；emits: toast(message) -->
<template>
  <section
    class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]"
  >
    <header class="flex items-start justify-between gap-3">
      <div class="flex items-center gap-3">
        <video
          v-if="mainVideoUrl"
          ref="videoEl"
          :src="mainVideoUrl"
          :poster="mainPreviewUrl || undefined"
          :style="mainPreviewUrl ? { backgroundImage: `url(${mainPreviewUrl})`, backgroundSize: 'cover', backgroundPosition: 'center' } : undefined"
          data-testid="avatar-main-video"
          class="h-11 w-11 shrink-0 rounded-full object-cover"
          autoplay
          loop
          muted
          playsinline
          aria-hidden="true"
        ></video>
        <img
          v-else-if="mainPreviewUrl"
          :src="mainPreviewUrl"
          alt=""
          aria-hidden="true"
          data-testid="avatar-main-preview"
          class="h-11 w-11 shrink-0 rounded-full object-cover"
        />
        <div
          v-else
          class="flex h-11 w-11 items-center justify-center rounded-full bg-[#18181B]/10 text-[15px] font-semibold text-[#2563EB] dark:bg-[#60A5FA]/15 dark:text-[#60A5FA]"
          aria-hidden="true"
        >
          {{ initial }}
        </div>
        <div>
          <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0279') }}</h3>
          <p class="text-[12px] text-[#52525B] dark:text-[#A1A1AA]">
            {{ identity.name || $t('agents.0280') }}
            <span v-if="identity.tagline">· {{ identity.tagline }}</span>
          </p>
        </div>
      </div>
      <button
        type="button"
        class="flex h-10 min-h-10 items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#111113] transition hover:border-[#2563EB] hover:text-[#2563EB] disabled:cursor-not-allowed disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#E5E6EB] dark:hover:border-[#60A5FA] dark:hover:text-[#60A5FA]"
        :disabled="busy"
        @click="playIntro"
      >
        <Square v-if="speaking" class="h-4 w-4" aria-hidden="true" />
        <Volume2 v-else class="h-4 w-4" aria-hidden="true" />
        <span>{{ speaking ? $t('agents.0281') : $t('agents.0282') }}</span>
      </button>
    </header>

    <p
      v-if="identity.description"
      class="mt-3 text-[12px] leading-5 text-[#111113] dark:text-[#E5E6EB]"
    >
      {{ identity.description }}
    </p>

    <dl class="mt-3 grid grid-cols-2 gap-2 text-[12px]">
      <div class="rounded-lg bg-[#F4F4F5] px-2.5 py-2 dark:bg-[#111113]">
        <dt class="text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0283') }}</dt>
        <dd class="mt-0.5 font-medium text-[#111113] dark:text-[#E5E6EB]">
          {{ avatar.revision === null ? $t('agents.0284') : $t('agents.0285', { 0: avatar.revision }) }}
        </dd>
      </div>
      <div class="rounded-lg bg-[#F4F4F5] px-2.5 py-2 dark:bg-[#111113]">
        <dt class="text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0286') }}</dt>
        <dd class="mt-0.5 truncate font-medium text-[#111113] dark:text-[#E5E6EB]">
          {{ avatar.display_id || avatar.active_id || $t('agents.0092') }}
        </dd>
      </div>
    </dl>

    <p class="mt-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0258') }}{{ avatar.asset_count ?? avatar.assets.length }}{{ $t('agents.0287') }}<template v-if="avatar.ready_asset_count !== undefined">· {{ avatar.ready_asset_count }}{{ $t('agents.0288') }}</template>
    </p>

    <div v-if="previews.size" class="mt-2 flex gap-2 overflow-x-auto">
      <img
        v-for="[id, url] in [...previews]"
        :key="id"
        :src="url"
        alt=""
        class="h-16 w-16 shrink-0 rounded-lg object-cover"
      />
    </div>

    <div v-if="avatar.features.length" class="mt-3 flex flex-wrap gap-1.5">
      <span
        v-for="feature in avatar.features"
        :key="feature"
        class="rounded-[4px] bg-[#18181B]/10 px-1.5 py-0.5 text-[11px] text-[#2563EB] dark:bg-[#60A5FA]/15 dark:text-[#60A5FA]"
      >
        {{ feature }}
      </span>
    </div>

    <ul v-if="avatar.assets.length" class="mt-3 space-y-1.5">
      <li
        v-for="asset in avatar.assets"
        :key="asset.id"
        class="flex items-center justify-between gap-2 rounded-lg border border-[#EAEAEF] px-2.5 py-2 text-[12px] dark:border-[#2A2A31]"
      >
        <span class="truncate text-[#111113] dark:text-[#E5E6EB]">
          {{ asset.name || asset.id }}
          <span v-if="asset.family" class="text-[11px] text-[#8A8A93]">· {{ asset.family }}</span>
        </span>
        <span class="flex shrink-0 items-center gap-1.5">
          <span class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ asset.kind || $t('agents.0289') }}</span>
          <span
            v-if="asset.selected"
            class="rounded-[4px] bg-[#10B981]/10 px-1.5 py-0.5 text-[11px] text-[#059669] dark:bg-[#10B981]/15 dark:text-[#34D399]"
          >{{ $t('agents.0290') }}</span>
        </span>
      </li>
    </ul>
    <p v-else class="mt-3 text-[12px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0291') }}</p>
  </section>
</template>

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { Square, Volume2 } from 'lucide-vue-next'
import type { AgentStatus } from '@/types/agents'
import { avatarMotionEnabled } from '@/composables/useAvatarMotion'
import { avatarSceneAssetId, resolveAvatarScene } from '@/utils/avatarScene'
import {
  avatarThumbnail,
  avatarVideo,
  isAbortError,
  playAudioBlob,
  speakText,
  speechErrorMessage,
  SpeakError,
  type AvatarState,
  type NativeIdentity,
  type SpeechPlayback,
} from '@/api/voiceAvatarDiag'

const props = withDefaults(
  defineProps<{ agentId: number; identity: NativeIdentity; avatar: AvatarState; busy?: boolean; agentStatus?: AgentStatus | null; agentStep?: string | null; agentProgress?: number | null }>(),
  { busy: false, agentStatus: null, agentStep: null, agentProgress: null },
)
const emit = defineEmits<{ (e: 'toast', message: string): void }>()

const speaking = ref(false)
const initial = computed(() => (props.identity.name || 'M').slice(0, 1).toUpperCase())
const previews = ref<Map<string, string>>(new Map())
const mainVideoUrl = ref('')
const videoEl = ref<HTMLVideoElement | null>(null)
let videoRequest = 0
const avatarScene = computed(() => resolveAvatarScene(props.agentStatus, props.agentStep, props.agentProgress))
const mainPreviewUrl = computed(() => {
  const preferred = props.avatar.assets.find(
    (asset) => (asset.id === 'portrait.base' || asset.id === 'status.idle') && previews.value.has(asset.id),
  )
  if (preferred) return previews.value.get(preferred.id) ?? ''
  return previews.value.values().next().value ?? ''
})
let playback: SpeechPlayback | null = null
let abortController: AbortController | null = null

/** Abort the request and release the audio element, listeners and object URL. */
function stopIntro(): void {
  abortController?.abort()
  abortController = null
  playback?.stop()
  playback = null
  speaking.value = false
}

function clearPreviews(): void {
  for (const url of previews.value.values()) URL.revokeObjectURL(url)
  previews.value = new Map()
}

function clearMainVideo(): void {
  if (mainVideoUrl.value) URL.revokeObjectURL(mainVideoUrl.value)
  mainVideoUrl.value = ''
}

async function loadMainVideo(): Promise<void> {
  const request = ++videoRequest
  if (!avatarMotionEnabled.value) return
  const asset =
    props.avatar.assets.find((item) => item.id === avatarSceneAssetId(avatarScene.value) && item.video_path) ??
    props.avatar.assets.find((item) => item.id === 'status.idle' && item.video_path) ??
    props.avatar.assets.find((item) => item.video_path)
  if (!asset?.video_path) {
    clearMainVideo()
    return
  }
  try {
    const blob = await avatarVideo(props.agentId, asset.video_path)
    if (request !== videoRequest) return
    const nextVideo = URL.createObjectURL(blob)
    const previousVideo = mainVideoUrl.value
    mainVideoUrl.value = nextVideo
    if (previousVideo) URL.revokeObjectURL(previousVideo)
    await nextTick()
    const playback = videoEl.value?.play()
    if (playback) void playback.catch(() => {})
  } catch {
    // Keep the still preview when the animation cannot be loaded.
  }
}

async function loadPreviews(): Promise<void> {
  clearPreviews()
  const preferred = ['portrait.base', 'status.idle']
  const ordered = [...props.avatar.assets].sort(
    (a, b) => (preferred.indexOf(a.id) + 1 || 99) - (preferred.indexOf(b.id) + 1 || 99),
  )
  for (const asset of ordered) {
    if (!asset.preview_path) continue
    try {
      const blob = await avatarThumbnail(props.agentId, asset.preview_path)
      previews.value.set(asset.id, URL.createObjectURL(blob))
    } catch {
      // A missing thumbnail should not hide the rest of the identity card.
    }
  }
}

async function playIntro(): Promise<void> {
  if (speaking.value) {
    stopIntro()
    return
  }
  const intro = [props.identity.name, props.identity.tagline, props.identity.description]
    .map((part) => part.trim())
    .filter(Boolean)
    .join('，')
  if (!intro) {
    emit('toast', i18nText("agents.0277"))
    return
  }
  const controller = new AbortController()
  abortController = controller
  speaking.value = true
  try {
    const blob = await speakText(props.agentId, intro.slice(0, 1200), undefined, controller.signal)
    if (controller.signal.aborted) return
    const current = playAudioBlob(blob, controller.signal)
    playback = current
    emit('toast', i18nText("agents.0278"))
    await current.finished
  } catch (error) {
    if (isAbortError(error) || (error instanceof SpeakError && error.code === 'cancelled')) return
    emit('toast', speechErrorMessage(error))
  } finally {
    if (!controller.signal.aborted) {
      playback = null
      abortController = null
      speaking.value = false
    }
  }
}

watch(() => props.agentId, stopIntro)
watch(() => props.avatar.assets.map((asset) => asset.preview_path || '').join('|'), loadPreviews, {
  immediate: true,
})
watch(
  () => props.avatar.assets.map((asset) => `${asset.id}:${asset.video_path ?? ''}`).join('|'),
  loadMainVideo,
  { immediate: true },
)
watch(avatarScene, () => void loadMainVideo())
watch(avatarMotionEnabled, (enabled) => {
  if (enabled) void loadMainVideo()
  else clearMainVideo()
})
onUnmounted(() => {
  stopIntro()
  clearPreviews()
  clearMainVideo()
})
</script>
