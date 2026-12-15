import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'
import { mount } from '@vue/test-utils'
import { pushOverlayLayer, releaseOverlayLayer, useMobileLayer, useOverlayLayer } from '@/components/layout/overlayLayer'

describe('覆盖层层栈', () => {
  beforeEach(() => {
    document.body.style.overflow = ''
    document.documentElement.style.overflow = ''
    window.history.replaceState({}, '')
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      callback(0)
      return 0
    })
  })

  it('Escape 只关闭最上层，逐层退出', () => {
    const dismissBottom = vi.fn()
    const dismissTop = vi.fn()
    const bottom = pushOverlayLayer({ root: () => null, dismiss: dismissBottom })
    const top = pushOverlayLayer({ root: () => null, dismiss: dismissTop })

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(dismissTop).toHaveBeenCalledTimes(1)
    expect(dismissBottom).not.toHaveBeenCalled()

    releaseOverlayLayer(top, true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(dismissBottom).toHaveBeenCalledTimes(1)

    releaseOverlayLayer(bottom, true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(dismissBottom).toHaveBeenCalledTimes(1)
  })

  it('系统返回（popstate）只关闭最上层', () => {
    const dismissBottom = vi.fn()
    const dismissTop = vi.fn()
    const bottom = pushOverlayLayer({ root: () => null, dismiss: dismissBottom })
    const top = pushOverlayLayer({ root: () => null, dismiss: dismissTop })

    window.dispatchEvent(new PopStateEvent('popstate'))
    expect(dismissTop).toHaveBeenCalledTimes(1)
    expect(dismissBottom).not.toHaveBeenCalled()

    releaseOverlayLayer(top, true)
    releaseOverlayLayer(bottom, true)
  })

  it('多层叠加时滚动锁按引用计数，全部关闭才解锁', () => {
    const bottom = pushOverlayLayer({ root: () => null, dismiss: vi.fn() })
    expect(document.body.style.overflow).toBe('hidden')
    expect(document.body.dataset.museScrollLock).toBe('1')

    const top = pushOverlayLayer({ root: () => null, dismiss: vi.fn() })
    releaseOverlayLayer(top, true)
    expect(document.body.style.overflow).toBe('hidden')

    releaseOverlayLayer(bottom, true)
    expect(document.body.style.overflow).toBe('')
    expect(document.body.dataset.museScrollLock).toBeUndefined()
  })

  it('关闭后迟到的 popstate 被消费，不吞掉下一次系统返回', () => {
    const back = vi.spyOn(window.history, 'back').mockImplementation(() => {})
    const dismissFirst = vi.fn()
    const first = pushOverlayLayer({ root: () => null, dismiss: dismissFirst })
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(dismissFirst).toHaveBeenCalledTimes(1)
    releaseOverlayLayer(first)
    expect(back).toHaveBeenCalledTimes(1)
    window.dispatchEvent(new PopStateEvent('popstate'))

    const dismissSecond = vi.fn()
    const second = pushOverlayLayer({ root: () => null, dismiss: dismissSecond })
    window.dispatchEvent(new PopStateEvent('popstate'))
    expect(dismissSecond).toHaveBeenCalledTimes(1)
    releaseOverlayLayer(second, true)
    back.mockRestore()
  })

  it('关闭后焦点还原到打开前的元素', () => {
    const trigger = document.createElement('button')
    const other = document.createElement('button')
    document.body.append(trigger, other)
    trigger.focus()
    expect(document.activeElement).toBe(trigger)

    const layer = pushOverlayLayer({ root: () => null, dismiss: vi.fn() })
    other.focus()
    expect(document.activeElement).toBe(other)

    releaseOverlayLayer(layer, true)
    expect(document.activeElement).toBe(trigger)
    trigger.remove()
    other.remove()
  })

  it('横竖屏跨越 1023px 断点时，useMobileLayer 响应式释放覆盖层与滚动锁', async () => {
    const listeners = new Set<() => void>()
    const mql = {
      matches: true,
      addEventListener: (_: string, fn: () => void) => listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
    }
    const origMatchMedia = window.matchMedia
    Object.defineProperty(window, 'matchMedia', { configurable: true, value: () => mql })
    const back = vi.spyOn(window.history, 'back').mockImplementation(() => {})
    const open = ref(true)
    const Host = defineComponent({
      setup() {
        const isMobile = useMobileLayer()
        useOverlayLayer({ isOpen: () => open.value, enabled: isMobile, root: () => null, dismiss: () => { open.value = false } })
        return () => null
      },
    })
    const wrapper = mount(Host)
    await nextTick()
    expect(document.body.dataset.museScrollLock).toBe('1')

    mql.matches = false
    listeners.forEach((fn) => fn())
    await nextTick()
    expect(document.body.dataset.museScrollLock).toBeUndefined()
    expect(document.body.style.overflow).toBe('')

    wrapper.unmount()
    back.mockRestore()
    Object.defineProperty(window, 'matchMedia', { configurable: true, value: origMatchMedia })
  })
})
