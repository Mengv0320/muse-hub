import { describe, expect, it, vi } from 'vitest'
import { defineComponent, defineAsyncComponent, h, nextTick, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { defineResilientModal, useLazyMount } from '@/composables/useLazyMount'

const loader = vi.fn()

function makeHost() {
  const Child = defineAsyncComponent(loader)
  return defineComponent({
    setup() {
      const open = ref(false)
      const mounted = useLazyMount(() => open.value)
      return { open, mounted }
    },
    render() {
      const self = this as unknown as { open: boolean; mounted: boolean }
      return h('div', [self.mounted ? h(Child) : null])
    },
  })
}

describe('useLazyMount 首次打开才加载', () => {
  it('未打开前不触发动态导入，打开后只导入一次并保活', async () => {
    loader.mockReset()
    loader.mockResolvedValue({ __esModule: true, default: defineComponent({ render: () => null }) })
    const wrapper = mount(makeHost())
    expect(loader).not.toHaveBeenCalled()

    ;(wrapper.vm as unknown as { open: boolean }).open = true
    await nextTick()
    await Promise.resolve()
    expect(loader).toHaveBeenCalledTimes(1)

    ;(wrapper.vm as unknown as { open: boolean }).open = false
    await nextTick()
    ;(wrapper.vm as unknown as { open: boolean }).open = true
    await nextTick()
    expect(loader).toHaveBeenCalledTimes(1)
  })

  it('defineResilientModal 在瞬时 502 失败后自动重试并加载成功', async () => {
    vi.useFakeTimers()
    const flaky = vi
      .fn()
      .mockRejectedValueOnce(new TypeError('Failed to fetch dynamically imported module'))
      .mockResolvedValueOnce({ __esModule: true, default: defineComponent({ render: () => h('div', 'OK_MODAL') }) })
    const Modal = defineResilientModal(flaky)
    const Host = defineComponent({ render: () => h('div', [h(Modal)]) })
    const wrapper = mount(Host)
    await flushPromises()
    vi.advanceTimersByTime(500)
    await flushPromises()
    expect(flaky).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('OK_MODAL')
    vi.useRealTimers()
  })
})
