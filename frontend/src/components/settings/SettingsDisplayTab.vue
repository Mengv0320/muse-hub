<script setup lang="ts">
import { avatarMotionEnabled, setAvatarMotion } from '@/composables/useAvatarMotion'
import { useI18n } from '@/i18n'

const { localePref, setLocale } = useI18n()

function onToggle(event: Event): void {
  setAvatarMotion((event.target as HTMLInputElement).checked)
}

function onLocaleChange(event: Event): void {
  setLocale((event.target as HTMLSelectElement).value as 'auto' | 'zh-CN' | 'en-US')
}
</script>

<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] p-4 space-y-2.5">
    <div class="flex items-center gap-1.5 font-semibold text-[13px] text-[#111113]">{{ $t('common.10402') }}</div>
    <label class="flex items-center justify-between gap-3 cursor-pointer">
      <span>
        <span class="block text-[12px] text-[#111113]">{{ $t('common.10403') }}</span>
        <span class="block text-[11px] text-[#8A8A93]">{{ $t('common.10404') }}</span>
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
  <section class="rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] p-4 space-y-2.5">
    <label class="block font-semibold text-[13px] text-[#111113]" for="settings-language">{{ $t('common.10308') }}</label>
    <select
      id="settings-language"
      :value="localePref"
      class="w-full h-9 rounded-lg border border-[#DEE0E3] bg-white px-2.5 text-[12px] text-[#111113]"
      :aria-label="$t('common.10309')"
      @change="onLocaleChange"
    >
      <option value="auto">{{ $t('common.10304') }}</option>
      <option value="zh-CN">{{ $t('common.10305') }}</option>
      <option value="en-US">{{ $t('common.10306') }}</option>
    </select>
  </section>
</template>
