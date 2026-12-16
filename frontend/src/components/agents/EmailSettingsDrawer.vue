<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { AlertTriangle, Download, Loader2, Mail, Paperclip, RefreshCw, Trash2, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { downloadEmailAttachment, nativeExtrasApi, type EmailOwner, type EmailSettings, type EmailSettingsBundle } from '@/api/nativeExtras'
import EmailSettingsForm from '@/components/agents/EmailSettingsForm.vue'
import EmailOwnerList from '@/components/agents/EmailOwnerList.vue'

export interface MailAttachmentItem {
  index: number
  filename: string
  size?: number
}

export interface MailMessageRef {
  id: string
  subject?: string
  attachments?: MailAttachmentItem[]
}

const props = defineProps<{
  open: boolean
  agentId: number | null
  message?: MailMessageRef | null
}>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'deleted', messageId: string): void
}>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!deleting.value && !revoking.value) emit('close') } })

const loading = ref(false)
const bundle = ref<EmailSettingsBundle | null>(null)
const failure = ref('')
const revoking = ref('')
const confirmDelete = ref(false)
const deleting = ref(false)
const downloading = ref<number | null>(null)
let loadSeq = 0
let revokeSeq = 0
let deleteSeq = 0
let downloadSeq = 0

const settings = computed(() => bundle.value?.settings ?? null)
const owners = computed<EmailOwner[]>(() => bundle.value?.owners ?? [])
const attachments = computed(() => props.message?.attachments ?? [])

function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}

function errText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

async function load() {
  if (!props.agentId) {
    failure.value = i18nText("agents.0075")
    return
  }
  const agentId = props.agentId
  const seq = ++loadSeq
  loading.value = true
  failure.value = ''
  try {
    const next = await nativeExtrasApi.emailSettings(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    bundle.value = next
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    bundle.value = null
    failure.value = errText(err, i18nText("agents.0358"))
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function revoke(owner: EmailOwner) {
  if (!props.agentId || revoking.value) return
  const agentId = props.agentId
  const seq = ++revokeSeq
  revoking.value = owner.id
  try {
    await nativeExtrasApi.revokeEmailOwner(agentId, owner.id)
    if (seq !== revokeSeq || props.agentId !== agentId) return
    if (bundle.value) {
      bundle.value = {
        ...bundle.value,
        owners: bundle.value.owners.filter((item) => item.id !== owner.id),
      }
    }
    toast(i18nText("agents.0359", { 0: owner.email_address }), 'success')
  } catch (err) {
    if (seq !== revokeSeq || props.agentId !== agentId) return
    toast(errText(err, i18nText("agents.0360")), 'error')
  } finally {
    if (seq === revokeSeq) revoking.value = ''
  }
}

async function removeMessage() {
  if (!props.agentId || !props.message || deleting.value) return
  const agentId = props.agentId
  const messageId = props.message.id
  const seq = ++deleteSeq
  deleting.value = true
  try {
    await nativeExtrasApi.deleteEmailMessage(agentId, messageId)
    if (seq !== deleteSeq || props.agentId !== agentId || props.message?.id !== messageId) return
    toast(i18nText("agents.0361"), 'success')
    emit('deleted', messageId)
    confirmDelete.value = false
    emit('close')
  } catch (err) {
    if (seq !== deleteSeq || props.agentId !== agentId || props.message?.id !== messageId) return
    toast(errText(err, i18nText("agents.0362")), 'error')
  } finally {
    if (seq === deleteSeq) deleting.value = false
  }
}

async function download(item: MailAttachmentItem) {
  if (!props.agentId || !props.message || downloading.value !== null) return
  const agentId = props.agentId
  const messageId = props.message.id
  const seq = ++downloadSeq
  downloading.value = item.index
  try {
    await downloadEmailAttachment(
      agentId,
      messageId,
      item.index,
      item.filename,
    )
    if (seq !== downloadSeq || props.agentId !== agentId || props.message?.id !== messageId) return
    toast(i18nText("agents.0343", { 0: item.filename }), 'success')
  } catch (err) {
    if (seq !== downloadSeq || props.agentId !== agentId || props.message?.id !== messageId) return
    toast(errText(err, i18nText("agents.0363")), 'error')
  } finally {
    if (seq === downloadSeq) downloading.value = null
  }
}

function onSettingsSaved(next: EmailSettings) {
  if (bundle.value) bundle.value = { ...bundle.value, settings: next }
}

watch(
  () => [props.open, props.agentId],
  ([open]) => {
    loadSeq += 1
    revokeSeq += 1
    deleteSeq += 1
    downloadSeq += 1
    confirmDelete.value = false
    revoking.value = ''
    deleting.value = false
    downloading.value = null
    if (open) void load()
    else loading.value = false
  },
  { immediate: true },
)

watch(
  () => props.message?.id,
  () => {
    deleteSeq += 1
    downloadSeq += 1
    confirmDelete.value = false
    deleting.value = false
    downloading.value = null
  },
)
</script>

<template>
  <Teleport to="body">
<div v-if="open" ref="dialogRoot" role="dialog" aria-modal="true" :aria-label="$t('agents.0364')" class="fixed inset-0 z-[60] bg-black/40 backdrop-blur-[2px] animate-fade" @click.self="!deleting && !revoking && emit('close')">
      <aside
  class="absolute right-0 top-0 flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900 animate-popover"
      >
        <header class="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div class="flex items-center gap-3">
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-[#F4F4F6] text-[#18181B] dark:bg-[#2A2A31] dark:text-[#D4D4D8]">
              <Mail class="h-4 w-4" />
            </span>
            <div>
              <h2 class="text-sm font-semibold text-slate-900 dark:text-slate-100">{{ $t('agents.0364') }}</h2>
              <p class="text-[11px] text-slate-500 dark:text-slate-400">{{ $t('agents.0365') }}</p>
            </div>
          </div>
          <button
            class="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            :title="$t('vm.0037')"
            @click="emit('close')"
           :aria-label="$t('vm.0037')">
            <X class="h-4 w-4" />
          </button>
        </header>

        <div class="flex-1 space-y-5 overflow-y-auto px-5 py-4">
          <div v-if="loading" class="flex items-center justify-center gap-2 py-10 text-xs text-slate-500 dark:text-slate-400">
            <Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0366') }}</div>

          <div v-else-if="failure" class="space-y-3 rounded-xl border border-[#FEF2F2] bg-[#FEF2F2]/60 p-4 dark:border-[#7F1D1D] dark:bg-[#7F1D1D]/40">
            <div class="flex items-center gap-2 text-xs font-medium text-[#B42318] dark:text-[#FCA5A5]">
              <AlertTriangle class="h-4 w-4" />{{ failure }}
            </div>
            <button
              class="inline-flex items-center gap-1.5 rounded-lg border border-[#EAEAEF] px-3 py-1.5 text-[12px] text-slate-600 hover:bg-white dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              @click="load"
            >
              <RefreshCw class="h-3.5 w-3.5" />{{ $t('agents.0085') }}</button>
          </div>

          <template v-else-if="settings">
            <EmailSettingsForm
              v-if="agentId"
              :agent-id="agentId"
              :settings="settings"
              @saved="onSettingsSaved"
              @toast="(payload) => toast(payload.text, payload.tone)"
            />

            <EmailOwnerList :owners="owners" :revoking="revoking" @revoke="revoke" />

            <section v-if="message" class="space-y-2">
              <h3 class="flex items-center gap-1.5 text-xs font-semibold text-slate-800 dark:text-slate-200">
                <Paperclip class="h-3.5 w-3.5" />{{ $t('agents.0367') }}</h3>
              <p v-if="!attachments.length" class="rounded-xl border border-dashed border-slate-200 px-4 py-4 text-center text-[11px] text-slate-400 dark:border-slate-700 dark:text-slate-500">{{ $t('agents.0368') }}</p>
              <div
                v-for="item in attachments"
                :key="item.index"
                class="flex items-center justify-between gap-2 rounded-xl border border-slate-200 px-3 py-2.5 dark:border-slate-800"
              >
                <span class="min-w-0 truncate text-[12px] text-slate-700 dark:text-slate-300">{{ item.filename }}</span>
                <button
                  class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                  :disabled="downloading === item.index"
                  @click="download(item)"
                >
                  <Loader2 v-if="downloading === item.index" class="h-3 w-3 animate-spin" />
                  <Download v-else class="h-3 w-3" />{{ $t('agents.0369') }}</button>
              </div>
            </section>
          </template>
        </div>

        <footer v-if="message" class="space-y-2 border-t border-slate-200 px-5 py-4 dark:border-slate-800">
          <p class="truncate text-[11px] text-slate-500 dark:text-slate-400">{{ $t('agents.0370') }}{{ message.subject || message.id }}</p>
          <div v-if="confirmDelete" class="flex items-center justify-between rounded-lg bg-[#FEF2F2] px-3 py-2 dark:bg-[#7F1D1D]/60">
            <span class="text-[11px] text-[#B42318] dark:text-[#FCA5A5]">{{ $t('agents.0371') }}</span>
            <span class="flex items-center gap-1.5">
              <button
                class="rounded-md bg-[#B42318] px-2 py-1 text-[10px] font-medium text-white disabled:opacity-50"
                :disabled="deleting"
                @click="removeMessage"
              >{{ deleting ? $t('agents.0372') : $t('agents.0269') }}</button>
              <button class="rounded-md px-1.5 py-1 text-[10px] text-slate-500 dark:text-slate-400" @click="confirmDelete = false">{{ $t('agents.0048') }}</button>
            </span>
          </div>
          <button
            v-else
            class="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-[#FEF2F2] px-3 py-2 text-[12px] text-[#B42318] hover:bg-[#FEF2F2] dark:border-[#7F1D1D] dark:text-[#FCA5A5] dark:hover:bg-[#7F1D1D]"
            @click="confirmDelete = true"
          >
            <Trash2 class="h-3.5 w-3.5" />{{ $t('agents.0373') }}</button>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>
