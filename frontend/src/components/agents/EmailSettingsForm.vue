<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Loader2, ShieldCheck } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { nativeExtrasApi, type EmailSettings } from '@/api/nativeExtras'

const props = defineProps<{
  agentId: number
  settings: EmailSettings
}>()

const emit = defineEmits<{
  (e: 'saved', settings: EmailSettings): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const includeSignature = ref(props.settings.include_signature)
const backgroundSync = ref(props.settings.background_sync)
const signature = ref(props.settings.signature || '')
const saving = ref(false)
let saveSeq = 0

watch(() => props.agentId, () => {
  saveSeq += 1
  saving.value = false
})

const dirty = computed(
  () =>
    includeSignature.value !== props.settings.include_signature ||
    backgroundSync.value !== props.settings.background_sync ||
    signature.value !== (props.settings.signature || ''),
)

watch(
  () => props.settings,
  (next) => {
    includeSignature.value = next.include_signature
    backgroundSync.value = next.background_sync
    signature.value = next.signature || ''
  },
)

async function save() {
  if (saving.value || !dirty.value) return
  const agentId = props.agentId
  const seq = ++saveSeq
  saving.value = true
  try {
    const result = await nativeExtrasApi.updateEmailSettings(agentId, {
      include_signature: includeSignature.value,
      background_sync: backgroundSync.value,
      signature: signature.value,
    })
    if (seq !== saveSeq || props.agentId !== agentId) return
    emit('saved', result.settings)
    emit('toast', { text: '邮箱设置已保存', tone: 'success' })
  } catch (err) {
    if (seq !== saveSeq || props.agentId !== agentId) return
    emit('toast', { text: err instanceof ApiError ? err.message : '保存邮箱设置失败', tone: 'error' })
  } finally {
    if (seq === saveSeq) saving.value = false
  }
}
</script>

<template>
  <section class="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-2 text-xs font-semibold text-slate-800 dark:text-slate-200">
        <ShieldCheck class="h-4 w-4 text-[#18181B] dark:text-[#D4D4D8]" />邮件偏好
      </div>
      <span v-if="dirty" class="text-[10px] text-[#B45309] dark:text-[#FFC069]">未保存</span>
    </div>
    <label class="flex items-center justify-between text-[12px] text-slate-500 dark:text-slate-400">
      <span>自动附加签名</span>
      <input v-model="includeSignature" type="checkbox" class="h-4 w-4 accent-[#18181B]" />
    </label>
    <label class="flex items-center justify-between text-[12px] text-slate-500 dark:text-slate-400">
      <span>后台同步邮件</span>
      <input v-model="backgroundSync" type="checkbox" class="h-4 w-4 accent-[#18181B]" />
    </label>
    <div class="space-y-1">
      <p class="text-[10px] font-medium text-slate-400 dark:text-slate-500">签名内容</p>
      <textarea
        v-model="signature"
        rows="4"
        maxlength="2000"
        placeholder="留空则不附加签名"
        class="w-full resize-none rounded-lg border border-slate-200 px-2.5 py-2 text-[12px] leading-5 text-slate-700 outline-none focus:border-[#18181B] dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      />
    </div>
    <button
      :disabled="!dirty || saving"
      class="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#18181B] px-3 py-2 text-[12px] font-medium text-white disabled:opacity-50"
      @click="save"
    >
      <Loader2 v-if="saving" class="h-3.5 w-3.5 animate-spin" />{{ saving ? '保存中...' : '保存邮箱设置' }}
    </button>
  </section>
</template>
