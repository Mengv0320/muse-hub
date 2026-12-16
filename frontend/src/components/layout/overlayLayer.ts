import { onBeforeUnmount, ref, watch } from 'vue'

/**
 * 覆盖层（弹层/抽屉/全屏画面）统一层栈：
 * - 每层占一条 history 记录，系统返回只关最上层，不会退出应用
 * - Escape 只关最上层，被下层/页面其他监听器抢先时也不会误关
 * - body/html 滚动锁按引用计数，多层叠加不会提前解锁
 * - 打开时记录焦点，关闭后还原到触发元素
 */
type LayerEntry = {
  id: number
  root: () => HTMLElement | null
  dismiss: () => void
  restoreFocus: HTMLElement | null
}

const layers: LayerEntry[] = []
let layerSeq = 0
let lockCount = 0
let pendingHistoryBack = 0
let listening = false
let savedBodyOverflow = ''
let savedHtmlOverflow = ''

function lockScroll() {
  if (lockCount === 0) {
    savedBodyOverflow = document.body.style.overflow
    savedHtmlOverflow = document.documentElement.style.overflow
    document.body.style.overflow = 'hidden'
    document.documentElement.style.overflow = 'hidden'
    document.body.dataset.museScrollLock = '1'
  }
  lockCount += 1
}

function unlockScroll() {
  if (lockCount === 0) return
  lockCount -= 1
  if (lockCount > 0) return
  document.body.style.overflow = savedBodyOverflow
  document.documentElement.style.overflow = savedHtmlOverflow
  delete document.body.dataset.museScrollLock
}

function focusableWithin(root: HTMLElement | null): HTMLElement[] {
  if (!root) return []
  const selector =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  return Array.from(root.querySelectorAll<HTMLElement>(selector)).filter(
    (el) => el.offsetParent !== null || el === document.activeElement,
  )
}

function trapTab(event: KeyboardEvent) {
  const top = layers[layers.length - 1]
  const root = top?.root() ?? null
  if (!root) return
  const items = focusableWithin(root)
  if (items.length === 0) {
    event.preventDefault()
    root.focus({ preventScroll: true })
    return
  }
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement as HTMLElement | null
  if (!active || active === root || !root.contains(active)) {
    event.preventDefault()
    ;(event.shiftKey ? last : first).focus({ preventScroll: true })
    return
  }
  if (event.shiftKey && active === first) {
    event.preventDefault()
    last.focus({ preventScroll: true })
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus({ preventScroll: true })
  }
}

function onKeyDown(event: KeyboardEvent) {
  const top = layers[layers.length - 1]
  if (!top) return
  if (event.key === 'Escape') {
    if (event.isComposing) return
    event.preventDefault()
    event.stopPropagation()
    top.dismiss()
    return
  }
  if (event.key === 'Tab') trapTab(event)
}

function onPopState() {
  if (pendingHistoryBack > 0) {
    pendingHistoryBack -= 1
    return
  }
  const top = layers[layers.length - 1]
  if (top) top.dismiss()
}

function listen() {
  if (listening) return
  listening = true
  window.addEventListener('keydown', onKeyDown, true)
  window.addEventListener('popstate', onPopState)
}

/** Used by outer callers such as WorkspaceView: manually push a layer (e.g. the Chat Details back layer). */
export function pushOverlayLayer(options: {
  root: () => HTMLElement | null
  dismiss: () => void
  restoreFocus?: HTMLElement | null
}): number {
  layerSeq += 1
  const id = layerSeq
  const entry: LayerEntry = {
    id,
    root: options.root,
    dismiss: options.dismiss,
    restoreFocus: options.restoreFocus ?? (document.activeElement as HTMLElement | null),
  }
  if (layers.length === 0) listen()
  layers.push(entry)
  lockScroll()
  try {
    window.history.pushState({ ...(window.history.state || {}), __museOverlay: id }, '')
  } catch {
    // 无 history 权限时退化为纯 UI 弹层
  }
  return id
}

/** Release the given layer; fromHistory=true means the browser already navigated back, so do not call back() again. */
export function releaseOverlayLayer(id: number, fromHistory = false) {
  const index = layers.findIndex((layer) => layer.id === id)
  if (index === -1) return
  const [entry] = layers.splice(index, 1)
  unlockScroll()
  if (!fromHistory && window.history.state?.__museOverlay === id) {
    pendingHistoryBack += 1
    window.history.back()
  }
  const target = entry.restoreFocus
  window.requestAnimationFrame(() => {
    if (target && target.isConnected) target.focus({ preventScroll: true })
  })
}

export function useOverlayLayer(options: {
  isOpen: () => boolean
  enabled?: () => boolean
  root: () => HTMLElement | null
  dismiss: () => void
}) {
  let layerId: number | null = null
  const detach = () => {
    if (layerId === null) return
    releaseOverlayLayer(layerId)
    layerId = null
  }
  watch(
    () => options.isOpen() && (options.enabled ? options.enabled() : true),
    (open) => {
      if (open && layerId === null) {
        layerId = pushOverlayLayer({ root: options.root, dismiss: options.dismiss })
      } else if (!open && layerId !== null) {
        detach()
      }
    },
    { immediate: true, flush: 'post' },
  )
  onBeforeUnmount(() => {
    if (layerId !== null) releaseOverlayLayer(layerId)
    layerId = null
  })
}

/** Reactive mobile breakpoint check (only narrow screens take over history/Escape for overlays). */
export function useMobileLayer(): () => boolean {
  if (typeof window.matchMedia !== 'function') return () => true
  const query = window.matchMedia('(max-width: 1023px)')
  const state = ref(query.matches)
  const onChange = () => {
    state.value = query.matches
  }
  query.addEventListener('change', onChange)
  onBeforeUnmount(() => query.removeEventListener('change', onChange))
  return () => state.value
}
