import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ChatSearchBar from '@/components/chat/ChatSearchBar.vue'

describe('ChatSearchBar 搜索交互', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('输入防抖 140ms 后才发出 update:modelValue，并显示第 X / 共 Y 条', async () => {
    vi.useFakeTimers()
    const wrapper = mount(ChatSearchBar, { props: { modelValue: '', total: 5, cursor: 1 } })
    const input = wrapper.get('input')
    await input.setValue('muse')
    expect(wrapper.emitted('update:modelValue')).toBeUndefined()
    vi.advanceTimersByTime(140)
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual(['muse'])
    expect(wrapper.text()).toContain('第 2 / 共 5 条')
    wrapper.unmount()
  })

  it('Enter 跳下一条、Shift+Enter 上一条、Esc 关闭', async () => {
    const wrapper = mount(ChatSearchBar, { props: { modelValue: 'a', total: 3, cursor: 0 } })
    const input = wrapper.get('input')
    await input.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('step')?.slice(-1)[0]).toEqual([1])
    await input.trigger('keydown', { key: 'Enter', shiftKey: true })
    expect(wrapper.emitted('step')?.slice(-1)[0]).toEqual([-1])
    await input.trigger('keydown', { key: 'Escape' })
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('无结果展示明确空态并提示换关键词', async () => {
    const wrapper = mount(ChatSearchBar, { props: { modelValue: '', total: 0, cursor: 0 } })
    await wrapper.get('input').setValue('zzz')
    expect(wrapper.text()).toContain('没有匹配「zzz」的消息')
    wrapper.unmount()
  })

  it('挂载后输入框立即获得焦点', () => {
    const wrapper = mount(ChatSearchBar, { props: { modelValue: '', total: 0, cursor: 0 }, attachTo: document.body })
    expect(document.activeElement).toBe(wrapper.get('input').element)
    wrapper.unmount()
  })
})
