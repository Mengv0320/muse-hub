<script setup lang="ts">
import { ref, watch } from 'vue'
import { useVisibilityPoll } from '@/composables/useVisibilityPoll'
import { confirmDialog } from '@/composables/useConfirm'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { X, ExternalLink, RefreshCw, CheckCircle2, Globe, Keyboard, RotateCcw, Trash2 } from 'lucide-vue-next'
import { cloudLoginApi } from '@/api/cloud-login'
import { ApiError } from '@/api/client'
import type { AgentOut, CloudLoginStatusOut } from '@/types/muse'

const props = defineProps<{
  agent: AgentOut | null
  mode?: 'login' | 'browse'
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'captured', msg: string): void
}>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => Boolean(props.agent), root: () => dialogRoot.value, dismiss: () => { void handleClose() } })

const loading = ref(false)
const refreshing = ref(false)
const sendingText = ref(false)
const quickInput = ref('')
const errorMsg = ref('')
const session = ref<CloudLoginStatusOut | null>(null)
const pollActive = ref(false)
useVisibilityPoll(pollStatus, () => (props.mode === 'browse' ? 5000 : 2000), () => Boolean(props.agent) && pollActive.value)

async function sendQuickText(pressEnter = false) {
  const val = quickInput.value
  if (!props.agent || !val || sendingText.value) return
  sendingText.value = true
  errorMsg.value = ''
  try {
    await cloudLoginApi.typeText(props.agent.id, val, pressEnter)
    quickInput.value = ''
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '填入失败，请先点击下方画面中的输入框'
  } finally {
    sendingText.value = false
  }
}

function clearPoll() {
  pollActive.value = false
}

async function startBrowser(resetProfile = false) {
  if (!props.agent || loading.value) return
  if (resetProfile && !await confirmDialog('将清空该成员云端浏览器缓存与旧登录态并重新打开，确认继续？')) return
  loading.value = true
  errorMsg.value = ''
  clearPoll()
  session.value = null
  try {
    session.value = await cloudLoginApi.start(props.agent.id, props.mode || 'login', resetProfile)
    pollActive.value = true
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '启动云端浏览器失败'
  } finally {
    loading.value = false
  }
}

async function pollStatus() {
  if (!props.agent) return
  try {
    const st = await cloudLoginApi.status(props.agent.id)
    session.value = st
    if (st.status === 'captured' && props.mode !== 'browse') {
      clearPoll()
      emit('captured', st.message || `已自动捕获 @${props.agent.handle} 的登录态并上线`)
      window.setTimeout(() => emit('close'), 900)
    } else if (st.status === 'failed' || st.status === 'closed') {
      clearPoll()
    }
  } catch {
    // ignore transient poll errors
  }
}

async function handleClose() {
  if (loading.value || refreshing.value || sendingText.value) return
  clearPoll()
  if (props.agent && session.value?.active) {
    await cloudLoginApi.stop(props.agent.id).catch(() => {})
  }
  session.value = null
  emit('close')
}

async function handleSilentRefresh() {
  if (!props.agent) return
  refreshing.value = true
  errorMsg.value = ''
  try {
    await cloudLoginApi.refresh(props.agent.id)
    clearPoll()
    emit('captured', `已通过云端隔离目录自动续期 @${props.agent.handle}`)
    emit('close')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '静默续期失败，请在下方重新登录'
  } finally {
    refreshing.value = false
  }
}

watch(
  () => [props.agent?.id, props.mode] as const,
  ([id]) => {
    clearPoll()
    session.value = null
    errorMsg.value = ''
    if (id) startBrowser()
  },
  { immediate: true },
)
</script>

<template>
<div v-if="agent" ref="dialogRoot" role="dialog" aria-modal="true" aria-label="云端登录" class="fixed inset-0 bg-black/40 backdrop-blur-[2px] flex items-center justify-center p-0 sm:p-3 z-50 animate-fade" @click.self="handleClose">
    <div class="w-full max-w-[1160px] h-[100dvh] sm:h-[88vh] rounded-none sm:rounded-2xl bg-white shadow-2xl border-0 sm:border border-[#EAEAEF] flex flex-col overflow-hidden animate-popover">
      <div class="px-5 py-3 border-b border-[#EAEAEF] flex items-center justify-between gap-3 shrink-0">
        <div class="flex items-center gap-2.5 min-w-0">
          <div class="w-8 h-8 rounded-lg bg-[#F4F4F6] text-[#18181B] flex items-center justify-center shrink-0">
            <Globe class="w-4 h-4" />
          </div>
          <div class="min-w-0">
            <h2 class="text-[14px] font-semibold text-[#111113] truncate">
              {{ mode === 'browse' ? '官方 Muse 隔离网页' : '云端隔离浏览器登录' }} · @{{ agent.handle }}（{{ agent.display_name }}）
            </h2>
            <p class="text-[11px] text-[#8A8A93] truncate">
              {{ session?.message || '每个成员拥有独立隔离目录，互不串号；登录成功自动抓取 Cookie 并入库' }}
            </p>
          </div>
        </div>
        <div class="flex items-center gap-1.5 sm:gap-2 shrink-0 text-xs flex-wrap justify-end">
          <button
            :disabled="loading"
            title="重启当前云端浏览器窗口（保留已有档案）"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-60"
            @click="startBrowser(false)"
          >
            <RotateCcw class="w-3.5 h-3.5" />
            重开浏览器
          </button>
          <button
            v-if="session?.has_profile"
            :disabled="loading"
            title="清空该成员旧登录缓存并重新打开空白浏览器（用于切换账号）"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-[#FECACA] text-[#B42318] hover:bg-[#FEF2F2] disabled:opacity-60"
            @click="startBrowser(true)"
          >
            <Trash2 class="w-3.5 h-3.5" />
            清缓存重登
          </button>
          <button
            v-if="session?.has_profile"
            :disabled="refreshing"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#111113] hover:bg-[#F4F4F5] disabled:opacity-60"
            @click="handleSilentRefresh"
          >
            <RefreshCw class="w-3.5 h-3.5" :class="{ 'animate-spin': refreshing }" />
            静默续期
          </button>
          <a
            v-if="session?.vnc_url"
            :href="session.vnc_url"
            target="_blank"
            rel="noopener"
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#18181B] hover:bg-[#F4F4F6]"
          >
            <ExternalLink class="w-3.5 h-3.5" />
            新标签全屏
          </a>
          <button
            class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-[#F4F4F5] hover:bg-[#EAEAEF] text-[#52525B]"
            @click="handleClose"
          >
            <X class="w-3.5 h-3.5" />
            关闭
          </button>
        </div>
      </div>

      <!-- 中文输入法无痛远程输入条（先点下方输入框，再在这里输入/粘贴填入） -->
      <div
        v-if="session?.vnc_url && session?.status !== 'captured'"
        class="px-5 py-2 bg-[#F7F7F8] border-b border-[#EAEAEF] flex items-center gap-2 text-xs shrink-0"
      >
        <Keyboard class="w-4 h-4 text-[#18181B] shrink-0" />
        <span class="text-[#52525B] shrink-0 hidden sm:inline">先点画面里的输入框，再在此输入/粘贴：</span>
        <input
          v-model="quickInput"
          type="text"
          placeholder="直接粘贴邮箱 / 密码 / 验证码（不受中文输入法限制）"
          class="flex-1 min-w-0 px-3 py-1.5 rounded-md border border-[#EAEAEF] bg-white text-[16px] sm:text-xs focus:outline-none focus:border-[#18181B]"
          @keydown.enter.prevent="sendQuickText(false)"
        />
        <button
          :disabled="sendingText || !quickInput"
          class="px-3 py-1.5 rounded-md bg-[#18181B] hover:bg-[#2A2A2E] disabled:opacity-50 text-white font-medium shrink-0"
          @click="sendQuickText(false)"
        >
          {{ sendingText ? '填入中...' : '填入' }}
        </button>
        <button
          :disabled="sendingText || !quickInput"
          class="px-2.5 py-1.5 rounded-md border border-[#18181B] text-[#18181B] hover:bg-[#F4F4F6] disabled:opacity-50 font-medium shrink-0"
          @click="sendQuickText(true)"
        >
          填入并回车
        </button>
      </div>

      <div class="flex-1 bg-[#141416] relative overflow-hidden flex items-center justify-center">
        <div v-if="session?.status === 'captured'" class="text-center text-white space-y-2 p-6">
          <CheckCircle2 class="w-12 h-12 text-[#166534] mx-auto" />
          <p class="text-base font-semibold">登录态已自动抓取并加密上线！</p>
          <p class="text-xs text-white/70">窗口即将自动关闭，后续过期将由服务器自动尝试静默续期</p>
        </div>
        <div v-else-if="errorMsg" class="max-w-md bg-white rounded-xl p-5 text-center space-y-3">
          <p class="text-sm font-medium text-[#B42318]">{{ errorMsg }}</p>
          <div class="flex justify-center gap-2">
            <button class="px-3.5 py-1.5 rounded-md bg-[#18181B] text-white text-xs" @click="startBrowser(false)">重开浏览器</button>
            <button class="px-3.5 py-1.5 rounded-md border border-[#EAEAEF] text-[#52525B] text-xs" @click="handleClose">关闭</button>
          </div>
        </div>
        <div v-else-if="!loading && (session?.status === 'closed' || session?.status === 'failed')" class="max-w-md bg-white rounded-xl p-5 text-center space-y-3">
          <p class="text-sm font-medium text-[#111113]">{{ session?.message || '云端浏览器已关闭' }}</p>
          <div class="flex justify-center gap-2">
            <button class="px-3.5 py-1.5 rounded-md bg-[#18181B] text-white text-xs font-medium" @click="startBrowser(false)">重新打开浏览器</button>
            <button class="px-3.5 py-1.5 rounded-md border border-[#FECACA] text-[#B42318] text-xs font-medium" @click="startBrowser(true)">清缓存换号登录</button>
          </div>
        </div>
        <div v-else-if="loading || !session?.vnc_url" class="text-white/80 text-xs flex items-center gap-2">
          <RefreshCw class="w-4 h-4 animate-spin" />
          正在服务器上启动独立隔离浏览器，请稍候 2～3 秒...
        </div>
        <iframe v-else :src="session.vnc_url" class="w-full h-full border-0 bg-white" allow="clipboard-read; clipboard-write" />
      </div>
    </div>
  </div>
</template>
