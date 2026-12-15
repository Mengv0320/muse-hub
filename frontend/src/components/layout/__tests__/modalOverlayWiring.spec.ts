import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import RoleCardCreator from '@/components/roles/RoleCardCreator.vue'
import PlaybookCreatorModal from '@/components/roles/PlaybookCreatorModal.vue'

describe('弹层覆盖层接入', () => {
  beforeEach(() => {
    document.body.style.overflow = ''
    document.documentElement.style.overflow = ''
    window.history.replaceState({}, '')
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback: FrameRequestCallback) => {
      callback(0)
      return 0
    })
  })

  afterEach(() => vi.restoreAllMocks())

  it('RoleCardCreator 打开时锁滚动，Escape 关闭', async () => {
    const wrapper = mount(RoleCardCreator, { props: { open: true }, attachTo: document.body })
    await nextTick()
    expect(document.body.style.overflow).toBe('hidden')

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })

  it('PlaybookCreatorModal 打开时接入覆盖层层栈', async () => {
    const wrapper = mount(PlaybookCreatorModal, { props: { open: true, submitting: false }, attachTo: document.body })
    await nextTick()
    expect(document.body.dataset.museScrollLock).toBe('1')

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(wrapper.emitted('close')).toBeTruthy()
    wrapper.unmount()
  })
})
