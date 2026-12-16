<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { Download, Eraser, Search, Trash2, UserPlus, Volume2, VolumeX } from 'lucide-vue-next'
import { channelApi } from '@/api/channels'
import type { ChannelOut } from '@/types/muse'

const props = defineProps<{ open: boolean; channel: ChannelOut | null }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toggleSearch'): void
  (e: 'openAddMember'): void
  (e: 'toggleMute'): void
  (e: 'clearChannel'): void
  (e: 'deleteChannel'): void
}>()

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
}
onMounted(() => document.addEventListener('keydown', onKeydown))
onUnmounted(() => document.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div v-if="open && channel" class="absolute right-0 top-[52px] z-50 w-56 rounded-xl bg-white/95 backdrop-blur border border-[#EAEAEF] shadow-[0_16px_40px_rgba(0,0,0,0.12)] py-1.5 text-xs animate-popover">
    <button class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-left text-[#111113] hover:bg-[#F4F4F5]" @click="emit('close'); emit('toggleSearch')">
      <Search class="w-4 h-4 text-[#52525B]" />频道内搜索
    </button>
    <button v-if="channel.channel_type === 'group'" class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-left text-[#111113] hover:bg-[#F4F4F5]" @click="emit('close'); emit('openAddMember')">
      <UserPlus class="w-4 h-4 text-[#52525B]" />群设置 / 邀请成员
    </button>
    <button class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-left text-[#111113] hover:bg-[#F4F4F5]" @click="emit('close'); emit('toggleMute')">
      <VolumeX v-if="channel.is_muted" class="w-4 h-4 text-[#DC2626]" />
      <Volume2 v-else class="w-4 h-4 text-[#52525B]" />
      {{ channel.is_muted ? '恢复发言' : '静音当前频道' }}
    </button>
    <a :href="channelApi.exportUrl(channel.id)" download class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-[#111113] hover:bg-[#F4F4F5]" @click="emit('close')">
      <Download class="w-4 h-4 text-[#52525B]" />导出 Markdown
    </a>
    <div class="my-1 border-t border-[#EAEAEF]" />
    <button class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-left text-[#111113] hover:bg-[#F4F4F5]" @click="emit('close'); emit('clearChannel')">
      <Eraser class="w-4 h-4 text-[#52525B]" />清空聊天记录
    </button>
    <button v-if="channel.channel_type === 'group' && channel.slug !== 'general'" class="w-full min-h-[40px] px-3 flex items-center gap-2.5 text-left text-[#DC2626] hover:bg-[#FEF2F2]" @click="emit('close'); emit('deleteChannel')">
      <Trash2 class="w-4 h-4" />删除自定义群聊
    </button>
  </div>
</template>
