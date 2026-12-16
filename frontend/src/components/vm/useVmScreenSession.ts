import { t as i18nText } from '@/i18n'
import { computed, onUnmounted, ref, watch } from 'vue'
import { vmScreenApi } from '@/api/vm-screen'
import { wakeAgentVm } from '@/api/realtimeSessions'
import { ApiError } from '@/api/client'
import type { AgentOut, VmScreenStatusOut } from '@/types/muse'

export type VmToast = { text: string; tone: 'info' | 'success' | 'error' }

/**
 * VM 画面会话：所有请求都带“会话代次 + Agent 身份”双重校验。
 * \u5207 Agent、\u5173\u95ed、\u91cd\u5f00\u90fd\u4f1a\u8ba9\u4ee3\u6b21 +1，\u665a\u5230\u7684\u65e7\u54cd\u5e94\u65e2\u4e0d\u80fd\u6539\u753b\u9762，\u4e5f\u4e0d\u80fd\u6539 Toast/loading。
 */
export function useVmScreenSession(options: { agent: () => AgentOut | null; onToast: (toast: VmToast) => void }) {
  const loading = ref(false)
  const busy = ref(false)
  const waking = ref(false)
  const errorMsg = ref('')
  const iframeKey = ref(0)
  const iframeEl = ref<HTMLIFrameElement | null>(null)
  const session = ref<VmScreenStatusOut | null>(null)
  let pollTimer: number | null = null
  let pollBusy = false
  let wakeSeq = 0
  let sessionSeq = 0

  const isUserControl = computed(() => session.value?.control_owner === 'user')
  const recycled = computed(
    () => Boolean(session.value) && session.value?.active === false && !loading.value && !errorMsg.value,
  )

  function clearPoll() {
    if (pollTimer !== null) {
      window.clearInterval(pollTimer)
      pollTimer = null
    }
    pollBusy = false
  }

  function isCurrent(mySeq: number, agentId?: number): boolean {
    return mySeq === sessionSeq && (!agentId || options.agent()?.id === agentId)
  }

  function connectErrorText(err: unknown): string {
    const message = err instanceof Error ? err.message : ''
    if (!(err instanceof ApiError) && /timeout|\u8d85\u65f6/i.test(message)) {
      return i18nText("vm.0210")
    }
    if (err instanceof ApiError) {
      if (err.status === 401 || err.status === 403) return i18nText("vm.0211")
      if (err.status === 502 || err.status === 503 || err.status === 504) return i18nText("vm.0212")
      if (err.status === 408 || /timeout|\u8d85\u65f6/i.test(err.message)) return i18nText("vm.0210")
      return err.message
    }
    return i18nText("vm.0213")
  }

  async function connectVm(taskId?: string, expectedAgentId?: number) {
    const agentId = expectedAgentId ?? options.agent()?.id
    if (!agentId) return
    const mySeq = ++sessionSeq
    clearPoll()
    if (taskId) iframeKey.value += 1
    loading.value = true
    errorMsg.value = ''
    if (!taskId) session.value = null
    try {
      const started = await vmScreenApi.start(agentId, taskId)
      if (!isCurrent(mySeq, agentId)) return
      session.value = started
      iframeKey.value += 1
      pollTimer = window.setInterval(() => void refreshStatus(mySeq, agentId), 5000)
    } catch (err) {
      if (!isCurrent(mySeq, agentId)) return
      errorMsg.value = connectErrorText(err)
    } finally {
      if (isCurrent(mySeq, agentId)) loading.value = false
    }
  }

  async function refreshStatus(mySeq = sessionSeq, agentId = options.agent()?.id) {
    if (!agentId || pollBusy || !session.value?.active) return
    pollBusy = true
    try {
      const status = await vmScreenApi.status(agentId)
      if (!isCurrent(mySeq, agentId) || !session.value?.active) return
      session.value = status
      if (!status.active) clearPoll()
    } catch {
      // \u8f6e\u8be2\u77ac\u65f6\u5931\u8d25\u4e0d\u6539\u53d8\u753b\u9762\u72b6\u6001，\u4e0b\u4e00\u8f6e\u7ee7\u7eed
    } finally {
      pollBusy = false
    }
  }

  async function wakeVm() {
    const target = options.agent()
    if (!target || waking.value) return
    const seq = ++wakeSeq
    waking.value = true
    try {
      for (let attempt = 0; attempt <= 3; attempt += 1) {
        if (seq !== wakeSeq) return
        const result = await wakeAgentVm(target.id, attempt)
        if (seq !== wakeSeq) return
        if (result.awake) {
          options.onToast({ text: i18nText("vm.0214"), tone: 'success' })
          await connectVm(session.value?.task_id || undefined, target.id)
          return
        }
        if (!result.retryable) break
        await new Promise((resolve) => window.setTimeout(resolve, 1200 * (attempt + 1)))
      }
      if (seq === wakeSeq) options.onToast({ text: i18nText("vm.0215"), tone: 'error' })
    } catch (err) {
      if (seq === wakeSeq) {
        options.onToast({ text: err instanceof ApiError ? err.message : i18nText("vm.0216"), tone: 'error' })
      }
    } finally {
      if (seq === wakeSeq) waking.value = false
    }
  }

  async function onTakeover() {
    const agent = options.agent()
    if (!agent || busy.value) return
    const mySeq = sessionSeq
    busy.value = true
    try {
      const status = await vmScreenApi.takeover(agent.id)
      if (!isCurrent(mySeq, agent.id)) return
      session.value = status
      options.onToast({ text: i18nText("vm.0217", { "0": agent.handle }), tone: 'success' })
    } catch (err) {
      if (!isCurrent(mySeq, agent.id)) return
      options.onToast({ text: err instanceof ApiError ? err.message : i18nText("vm.0218"), tone: 'error' })
    } finally {
      if (isCurrent(mySeq, agent.id)) busy.value = false
    }
  }

  async function onRelease(closeBrowser = false) {
    const agent = options.agent()
    if (!agent || busy.value) return
    const mySeq = sessionSeq
    busy.value = true
    try {
      const status = await vmScreenApi.release(agent.id, closeBrowser)
      if (!isCurrent(mySeq, agent.id)) return
      session.value = status
      if (closeBrowser) {
        clearPoll()
        options.onToast({ text: i18nText("vm.0219", { "0": agent.handle }), tone: 'info' })
      } else {
        options.onToast({ text: i18nText("vm.0220", { "0": agent.handle }), tone: 'success' })
      }
    } catch (err) {
      if (!isCurrent(mySeq, agent.id)) return
      options.onToast({ text: err instanceof ApiError ? err.message : i18nText("vm.0221"), tone: 'error' })
    } finally {
      if (isCurrent(mySeq, agent.id)) busy.value = false
    }
  }

  watch(
    () => options.agent()?.id,
    (id) => {
      sessionSeq += 1
      wakeSeq += 1
      waking.value = false
      busy.value = false
      loading.value = false
      errorMsg.value = ''
      clearPoll()
      if (id) connectVm()
      else session.value = null
    },
    { immediate: true },
  )

  onUnmounted(() => {
    sessionSeq += 1
    wakeSeq += 1
    clearPoll()
  })

  return {
    busy,
    connectVm,
    errorMsg,
    iframeEl,
    iframeKey,
    isUserControl,
    loading,
    onRelease,
    onTakeover,
    recycled,
    refreshStatus,
    session,
    wakeVm,
    waking,
  }
}
