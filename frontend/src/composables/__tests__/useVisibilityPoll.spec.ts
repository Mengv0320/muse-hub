import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { useVisibilityPoll } from '@/composables/useVisibilityPoll'

function setVisibility(state: DocumentVisibilityState): void {
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: state })
  document.dispatchEvent(new Event('visibilitychange'))
}

function mountPoll(callback: () => void | Promise<void>, enabled = () => true) {
  return mount(defineComponent({
    setup() { useVisibilityPoll(callback, 1000, enabled); return () => h('div') },
  }))
}

describe('useVisibilityPoll', () => {
  beforeEach(() => { vi.useFakeTimers(); setVisibility('visible') })
  afterEach(() => { vi.useRealTimers(); setVisibility('visible') })

  it('切到后台暂停，回来立即补拉并恢复定时', async () => {
    const fn = vi.fn()
    const wrapper = mountPoll(fn)
    await vi.advanceTimersByTimeAsync(1000)
    expect(fn).toHaveBeenCalledTimes(1)
    setVisibility('hidden')
    await vi.advanceTimersByTimeAsync(3000)
    expect(fn).toHaveBeenCalledTimes(1)
    setVisibility('visible')
    await flushPromises()
    expect(fn).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(1000)
    expect(fn).toHaveBeenCalledTimes(3)
    wrapper.unmount()
  })

  it('卸载后清理定时器与监听器', async () => {
    const fn = vi.fn()
    const wrapper = mountPoll(fn)
    wrapper.unmount()
    await vi.advanceTimersByTimeAsync(3000)
    setVisibility('visible')
    expect(fn).not.toHaveBeenCalled()
  })

  it('异步请求未结束时不重叠触发', async () => {
    let release!: () => void
    const fn = vi.fn(() => new Promise<void>((resolve) => { release = resolve }))
    const wrapper = mountPoll(fn)
    await vi.advanceTimersByTimeAsync(1000)
    expect(fn).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(3000)
    expect(fn).toHaveBeenCalledTimes(1)
    release()
    await flushPromises()
    await vi.advanceTimersByTimeAsync(1000)
    expect(fn).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('enabled 为 false 时不启动轮询', async () => {
    const fn = vi.fn()
    const wrapper = mountPoll(fn, () => false)
    await vi.advanceTimersByTimeAsync(3000)
    expect(fn).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
