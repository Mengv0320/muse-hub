<script setup lang="ts">
import { avatarMotionEnabled, setAvatarMotion } from '@/composables/useAvatarMotion'

function onToggle(event: Event): void {
  setAvatarMotion((event.target as HTMLInputElement).checked)
}
</script>

<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] p-4 space-y-2.5">
    <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]">界面与动效</div>
    <label class="flex items-center justify-between gap-3 cursor-pointer">
      <span>
        <span class="block text-[12px] text-[#111113]">成员列表与聊天头像动效</span>
        <span class="block text-[11px] text-[#8A8A93]">开启后头像播放 Muse 原生的 status.idle 动画；关闭后只显示静态头像。</span>
      </span>
      <input
        :checked="avatarMotionEnabled"
        type="checkbox"
        data-testid="avatar-motion-toggle"
        class="h-4 w-4 accent-[#18181B]"
        @change="onToggle"
      />
    </label>
  </section>
</template>
