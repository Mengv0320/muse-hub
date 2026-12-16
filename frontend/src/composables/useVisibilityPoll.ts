import { onMounted, onUnmounted, watch } from 'vue'

export function useVisibilityPoll(
  callback: () => void | Promise<void>,
  intervalMs: number | (() => number) = 15000,
  enabled: () => boolean = () => true,
): void {
  let timer: number | null = null
  let inFlight = false
  const period = () => (typeof intervalMs === 'function' ? intervalMs() : intervalMs)
  const stop = () => {
    if (timer !== null) { window.clearInterval(timer); timer = null }
  }
  const run = async (): Promise<void> => {
    if (inFlight) return
    inFlight = true
    try { await callback() } finally { inFlight = false }
  }
  const start = () => {
    if (timer !== null || document.visibilityState === 'hidden' || !enabled()) return
    timer = window.setInterval(() => { void run() }, period())
  }
  const onVisibility = () => {
    if (document.visibilityState === 'hidden') { stop(); return }
    if (enabled()) { void run(); start() }
  }
  watch(enabled, (on) => { if (on) start(); else stop() })
  watch(period, () => { if (timer !== null) { stop(); start() } })
  onMounted(() => { document.addEventListener('visibilitychange', onVisibility); start() })
  onUnmounted(() => { stop(); document.removeEventListener('visibilitychange', onVisibility) })
}
