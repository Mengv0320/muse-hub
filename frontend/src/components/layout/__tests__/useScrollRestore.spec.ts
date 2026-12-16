import { beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { mount } from '@vue/test-utils'
import { useScrollRestore } from '@/composables/useScrollRestore'

type ObserverCallback = (entries: Array<{ contentRect: { height: number } }>) => void
const observers: ObserverCallback[] = []

class FakeResizeObserver {
  private callback: ObserverCallback
  constructor(callback: ObserverCallback) {
    this.callback = callback
    observers.push(callback)
  }
  observe() {}
  disconnect() {
    const index = observers.indexOf(this.callback)
    if (index >= 0) observers.splice(index, 1)
  }
}

const Harness = defineComponent({
  setup() {
    const listRef = ref<HTMLElement | null>(null)
    const { snapshot, save } = useScrollRestore(listRef)
    return { listRef, snapshot, save }
  },
  render() {
    return h('div', { ref: 'listRef', class: 'list' }, [h('span', 'row')])
  },
})

describe('移动端列表滚动位置保持', () => {
  beforeEach(() => {
    observers.length = 0
    vi.stubGlobal('ResizeObserver', FakeResizeObserver)
  })

  it('隐藏后重新显示（高度 0 → 正）恢复原 scrollTop', async () => {
    const wrapper = mount(Harness, { attachTo: document.body })
    const el = wrapper.element as HTMLElement
    Object.defineProperty(el, 'clientHeight', { configurable: true, value: 480 })

    el.scrollTop = 240
    el.dispatchEvent(new Event('scroll'))
    expect((wrapper.vm as unknown as { snapshot: () => number }).snapshot()).toBe(240)

    // 进聊天前主动快照；隐藏过程浏览器把 scrollTop 归零并触发 scroll 事件，不能覆盖快照
    ;(wrapper.vm as unknown as { save: () => void }).save()
    el.scrollTop = 0
    el.dispatchEvent(new Event('scroll'))
    expect((wrapper.vm as unknown as { snapshot: () => number }).snapshot()).toBe(240)

    observers.forEach((callback) => callback([{ contentRect: { height: 0 } }]))
    observers.forEach((callback) => callback([{ contentRect: { height: 480 } }]))

    expect(el.scrollTop).toBe(240)
    wrapper.unmount()
    vi.unstubAllGlobals()
  })
})
