import { onBeforeUnmount, onMounted, type Ref } from 'vue'

/**
 * 移动端“列表被 display:none 隐藏再显示”时保留滚动位置。
 * display:none 期间浏览器把 scrollTop 归零并触发一次 scroll 事件，
 * 因此进入聊天前用 save() 主动快照，并忽略隐藏过程中的归零事件。
 */
export function useScrollRestore(target: Ref<HTMLElement | null>) {
  let saved = 0
  let lastHeight = -1
  let pinned = false
  let observer: ResizeObserver | null = null

  function onScroll() {
    const el = target.value
    if (!el) return
    if (pinned && el.scrollTop === 0) return
    pinned = false
    saved = el.scrollTop
  }

  function save() {
    const el = target.value
    if (!el || el.clientHeight === 0) return
    saved = el.scrollTop
    pinned = true
  }

  function restore() {
    const el = target.value
    if (!el) return
    el.scrollTop = saved
  }

  onMounted(() => {
    const el = target.value
    if (!el) return
    el.addEventListener('scroll', onScroll, { passive: true })
    if (typeof ResizeObserver === 'undefined') return
    observer = new ResizeObserver((entries) => {
      const height = entries[0]?.contentRect.height ?? 0
      if (lastHeight === 0 && height > 0) {
        restore()
        pinned = false
      }
      if (height > 0) saved = el.scrollTop
      lastHeight = height
    })
    observer.observe(el)
  })

  onBeforeUnmount(() => {
    target.value?.removeEventListener('scroll', onScroll)
    observer?.disconnect()
    observer = null
  })

  return { restore, save, snapshot: () => saved }
}
