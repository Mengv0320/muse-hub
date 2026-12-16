<!-- 供「审批中心」外发邮件/消息类审批的「修改后放行」按钮挂载；props: agentId:number, approvalId:string, open:boolean；emits: close() / saved({approved}) / toast({text,tone}) -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      ref="dialogRoot"
      class="fixed inset-0 z-50 flex animate-fade items-end justify-center bg-black/40 backdrop-blur-[2px] sm:items-center sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label="修改后放行"
      @click.self="!saving && emit('close')"
    >
      <div
        class="flex h-[100dvh] w-full flex-col overflow-hidden bg-white sm:h-auto sm:max-h-[88vh] sm:max-w-[620px] sm:rounded-2xl sm:border sm:border-[#EAEAEF]"
      >
        <header class="flex shrink-0 items-center justify-between gap-2 border-b border-[#EAEAEF] px-4 py-3">
          <div class="min-w-0">
            <h3 class="text-[13px] font-semibold text-[#111113]">修改后放行</h3>
            <p class="truncate text-[10px] text-[#8A8A93]">审批编号 {{ approvalId }}</p>
          </div>
          <button
            type="button"
            class="flex min-h-[40px] min-w-[40px] items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5]"
            aria-label="关闭修改面板"
            @click="emit('close')"
           title="关闭修改面板">
            <X :size="16" />
          </button>
        </header>

        <div class="flex-1 space-y-3 overflow-y-auto px-4 py-3">
          <p v-if="errorText" role="alert" class="rounded-lg bg-red-50 px-3 py-2 text-[11px] text-red-700 dark:bg-red-950/40 dark:text-red-300">
            {{ errorText }}
          </p>
          <p v-if="loading" class="flex items-center gap-1.5 text-[11px] text-[#52525B]">
            <Loader2 :size="14" class="animate-spin" />
            <span>正在读取可编辑内容</span>
          </p>
          <template v-else-if="message">
            <div class="flex items-center justify-between gap-2">
              <p class="text-[11px] text-[#8A8A93]">逐项对比原文与修改后内容，确认无误再保存或放行</p>
              <button
                type="button"
                class="min-h-[40px] shrink-0 rounded-lg px-2 text-[11px] text-[#52525B] hover:bg-[#F4F4F5]"
                @click="showOriginal = !showOriginal"
              >
                {{ showOriginal ? '收起原文对照' : '展开原文对照' }}
              </button>
            </div>
            <div v-if="showOriginal && original" class="grid grid-cols-1 gap-2 rounded-xl border border-[#EAEAEF] bg-[#F7F7F8] p-2.5 text-[11px] sm:grid-cols-2">
              <div class="min-w-0">
                <p class="mb-1 font-medium text-[#52525B]">原文</p>
                <p class="break-words text-[#8A8A93]">主题：{{ original.subject || '（无主题）' }}</p>
                <p class="break-words text-[#8A8A93]">收件人：{{ original.recipients.join('、') || '（无）' }}</p>
                <p class="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap break-words text-[#8A8A93]">{{ original.body || '（无正文）' }}</p>
              </div>
              <div class="min-w-0">
                <p class="mb-1 font-medium text-[#52525B]">修改后</p>
                <p class="break-words text-[#111113]">主题：{{ subject || '（无主题）' }}</p>
                <p class="break-words text-[#111113]">收件人：{{ recipients.join('、') || '（无）' }}</p>
                <p class="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap break-words text-[#111113]">{{ body || '（无正文）' }}</p>
              </div>
            </div>
            <label class="block">
              <span class="mb-1 block text-[11px] font-medium text-[#111113]">收件人（换行或逗号分隔）</span>
              <textarea
                v-model="recipientsText"
                rows="2"
                class="min-h-[56px] w-full rounded-lg border border-[#EAEAEF] px-2.5 py-2 text-[16px] text-[#111113] outline-none focus:border-[#C7C7D1] sm:text-[11px]"
                aria-label="收件人"
              />
            </label>
            <label class="block">
              <span class="mb-1 block text-[11px] font-medium text-[#111113]">主题</span>
              <input
                v-model="subject"
                maxlength="200"
                class="min-h-[40px] w-full rounded-lg border border-[#EAEAEF] px-2.5 text-[16px] text-[#111113] outline-none focus:border-[#C7C7D1] sm:text-[11px]"
                aria-label="主题"
              />
            </label>
            <label class="block">
              <span class="mb-1 block text-[11px] font-medium text-[#111113]">正文</span>
              <textarea
                v-model="body"
                rows="10"
                class="min-h-[160px] w-full rounded-lg border border-[#EAEAEF] px-2.5 py-2 text-[16px] leading-relaxed text-[#111113] outline-none focus:border-[#C7C7D1] sm:text-[11px]"
                aria-label="正文"
              />
            </label>
            <p v-if="!message.editable" class="rounded-lg bg-[#F7F7F8] px-3 py-2 text-[10px] text-[#52525B]">
              网关标记该审批不可编辑，保存与放行已禁用。
            </p>
          </template>
        </div>

        <footer class="flex shrink-0 gap-2 border-t border-[#EAEAEF] px-4 py-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] sm:pb-3">
          <button
            type="button"
            class="flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg border border-[#EAEAEF] text-[11px] font-medium text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-50"
            :disabled="!canSave"
            @click="save(false)"
          >
            <Loader2 v-if="saving === 'save'" :size="13" class="animate-spin" />
            <Save v-else :size="13" />
            <span>仅保存修改</span>
          </button>
          <button
            type="button"
            class="flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg bg-[#18181B] text-[11px] font-medium text-white hover:bg-[#27272A] disabled:opacity-50"
            :disabled="!canSave"
            @click="save(true)"
          >
            <Loader2 v-if="saving === 'send'" :size="13" class="animate-spin" />
            <Send v-else :size="13" />
            <span>保存并放行发送</span>
          </button>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Loader2, Save, Send, X } from 'lucide-vue-next'
import { firewallNativeApi, type EditableApprovalMessage } from '@/api/firewallNative'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

type EditTarget = { agentId: number; approvalId: string }
type OriginalMessage = { subject: string; body: string; recipients: string[] }
const props = defineProps<{ agentId: number; approvalId: string; open: boolean }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'saved', payload: { approved: boolean; saved: boolean; agentId: number; approvalId: string }): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const message = ref<EditableApprovalMessage | null>(null)
const original = ref<OriginalMessage | null>(null)
const showOriginal = ref(true)
const subject = ref('')
const body = ref('')
const recipientsText = ref('')
const loading = ref(false)
const saving = ref('')
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!saving.value) emit('close') } })
const errorText = ref('')
const loadedTarget = ref<EditTarget | null>(null)
const savingTarget = ref<EditTarget | null>(null)
let loadSeq = 0
let saveSeq = 0

const recipients = computed(() =>
  recipientsText.value
    .split(/[\n,，;；]+/)
    .map((item) => item.trim())
    .filter(Boolean),
)
const sameTarget = computed(
  () => loadedTarget.value?.agentId === props.agentId && loadedTarget.value?.approvalId === props.approvalId,
)
const canSave = computed(
  () => Boolean(message.value?.editable) && recipients.value.length > 0
    && !saving.value && !loading.value && sameTarget.value,
)

function toast(text: string, tone: 'info' | 'success' | 'error'): void {
  emit('toast', { text, tone })
}

async function load(): Promise<void> {
  const seq = ++loadSeq
  const target: EditTarget = { agentId: props.agentId, approvalId: props.approvalId }
  loading.value = true
  errorText.value = ''
  message.value = null
  original.value = null
  loadedTarget.value = null
  try {
    const editable = await firewallNativeApi.editableApproval(target.agentId, target.approvalId)
    if (seq !== loadSeq) return
    message.value = editable
    original.value = { subject: editable.subject, body: editable.body, recipients: [...editable.recipients] }
    showOriginal.value = true
    subject.value = editable.subject
    body.value = editable.body
    recipientsText.value = editable.recipients.join('\n')
    loadedTarget.value = target
  } catch (reason) {
    if (seq === loadSeq) {
      errorText.value = reason instanceof Error && reason.message ? reason.message : '可编辑内容读取失败'
    }
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function save(approve: boolean): Promise<void> {
  const target = loadedTarget.value
  if (!canSave.value || !target) return
  if (target.agentId !== props.agentId || target.approvalId !== props.approvalId) return
  const seq = ++saveSeq
  saving.value = approve ? 'send' : 'save'
  savingTarget.value = { agentId: target.agentId, approvalId: target.approvalId }
  try {
    const result = await firewallNativeApi.editAndDecide(target.agentId, target.approvalId, {
      subject: subject.value,
      body: body.value,
      recipients: recipients.value,
      approve,
    })
    if (seq !== saveSeq) return
    const payload = {
      approved: result.approved,
      saved: result.saved,
      agentId: target.agentId,
      approvalId: target.approvalId,
    }
    if (result.already_resolved) {
      toast(result.detail || '该审批已被处理，列表已刷新', 'info')
      emit('saved', { ...payload, approved: false, saved: false })
      emit('close')
      return
    }
    if (result.decision_error) {
      toast(`修改已保存，但放行失败：${result.decision_error}`, 'error')
      emit('saved', { ...payload, approved: false, saved: true })
      return
    }
    toast(approve ? '修改已保存并放行发送' : '修改已保存', 'success')
    emit('saved', payload)
    emit('close')
  } catch (reason) {
    if (seq !== saveSeq) return
    toast(reason instanceof Error && reason.message ? reason.message : '保存失败', 'error')
  } finally {
    if (seq === saveSeq) {
      saving.value = ''
      savingTarget.value = null
    }
  }
}

watch(
  () => [props.open, props.agentId, props.approvalId] as const,
  () => {
    saveSeq += 1
    saving.value = ''
    savingTarget.value = null
    if (props.open) void load()
  },
  { immediate: true },
)
defineExpose({ load, save })
</script>
