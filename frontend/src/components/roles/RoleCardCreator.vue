<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import type { RolePreset } from '@/constants/rolePresets'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; initial?: RolePreset | null; saving?: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'submit', payload: { label: string; role: string; tagline: string; tags: string[]; prompt: string }): void
}>()

const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const label = ref('')
const role = ref('')
const tagline = ref('')
const tags = ref('')
const prompt = ref('')
const errorText = ref('')
const labelEl = ref<HTMLInputElement | null>(null)
const promptEl = ref<HTMLTextAreaElement | null>(null)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    const src = props.initial
    label.value = src ? `${src.label} 副本` : ''
    role.value = src?.role || ''
    tagline.value = src?.tagline || ''
    tags.value = (src?.tags || []).join(',')
    prompt.value = src?.prompt || ''
    errorText.value = ''
  },
)

async function submit() {
  if (props.saving) return
  if (!label.value.trim()) {
    errorText.value = '请填写角色卡名称'
    await nextTick()
    labelEl.value?.focus()
    return
  }
  if (!prompt.value.trim()) {
    errorText.value = '请填写角色提示词'
    await nextTick()
    promptEl.value?.focus()
    return
  }
  errorText.value = ''
  emit('submit', {
    label: label.value.trim().slice(0, 64),
    role: (role.value.trim() || 'custom').slice(0, 32),
    tagline: tagline.value.trim().slice(0, 255),
    tags: tags.value.split(/[,，\s]+/).map((s) => s.trim()).filter(Boolean).slice(0, 20),
    prompt: prompt.value.trim().slice(0, 20000),
  })
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" ref="dialogRoot" class="fixed inset-0 z-[80] flex items-end sm:items-center justify-center p-0 sm:p-4" role="dialog" aria-modal="true" aria-label="新建角色卡模板">
      <div class="absolute inset-0 bg-black/45" @click="emit('close')" />
      <form class="relative w-full sm:max-w-2xl max-h-[92dvh] sm:max-h-[88vh] rounded-t-2xl sm:rounded-2xl bg-white border border-[#EAEAEF] flex flex-col overflow-hidden" @submit.prevent="submit">
        <header class="shrink-0 h-12 px-4 flex items-center justify-between border-b border-[#EAEAEF]">
          <h2 class="text-sm font-semibold text-[#111113]">新建角色卡模板</h2>
          <button type="button" aria-label="关闭" class="w-10 h-10 rounded-lg hover:bg-[#F4F4F5] flex items-center justify-center" @click="emit('close')" title="关闭"><X class="w-4 h-4" /></button>
        </header>
        <div class="flex-1 overflow-y-auto feishu-scroll p-4 space-y-3 text-xs">
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <input ref="labelEl" v-model="label" required maxlength="64" aria-label="角色卡名称" placeholder="角色卡名称（如 金融情报官）" :aria-invalid="errorText === '请填写角色卡名称'" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
            <input v-model="role" maxlength="32" aria-label="角色标识" placeholder="角色标识（如 finance）" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
            <input v-model="tags" aria-label="能力标签" placeholder="能力标签（逗号分隔）" class="h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
          </div>
          <input v-model="tagline" maxlength="255" aria-label="一句话定位简介" placeholder="一句话定位简介" class="w-full h-11 sm:h-10 px-3 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] text-[16px] sm:text-xs text-[#111113]" />
          <textarea ref="promptEl" v-model="prompt" required rows="6" maxlength="20000" aria-label="角色提示词" :aria-invalid="errorText === '请填写角色提示词'" placeholder="按《角色剧情提示词规范》填写：人设身份、背景与剧情、语气与表达、关系与称呼、目标与动机、行为准则、拒绝与升级、输出规范、协作..." class="w-full px-3 py-2 rounded-xl border border-[#E4E4E8] focus:outline-none focus:border-[#C7C7D1] resize-none text-[16px] sm:text-xs text-[#111113]" />
          <p v-if="errorText" class="text-xs text-red-600 dark:text-red-400" role="alert">{{ errorText }}</p>
          <p class="text-[11px] text-[#8A8A93]">编写提示词参考《角色剧情提示词规范》（docs/26-role-story-prompt-spec.md）；保存后全端同步，可在任意设备继续使用。</p>
        </div>
        <footer class="shrink-0 px-4 py-3 border-t border-[#EAEAEF] flex justify-end gap-2 safe-bottom">
          <button type="button" class="h-11 sm:h-10 px-4 rounded-xl border border-[#E4E4E8] text-[#52525B]" @click="emit('close')">取消</button>
          <button type="submit" :disabled="saving" class="h-11 sm:h-10 px-4 rounded-xl bg-[#18181B] text-white font-medium disabled:opacity-50">{{ saving ? '保存中...' : '保存角色卡' }}</button>
        </footer>
      </form>
    </div>
  </Teleport>
</template>
