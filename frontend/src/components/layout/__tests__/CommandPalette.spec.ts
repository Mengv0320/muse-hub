import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import CommandPalette from '@/components/layout/CommandPalette.vue'

describe('CommandPalette 键盘导航', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn()
  })
  afterEach(() => {
    vi.restoreAllMocks()
  })

  const mountPalette = () => mount(CommandPalette, {
    props: { open: true, channels: [], agents: [], listenGlobal: false },
    attachTo: document.body,
  })

  it('ArrowDown 循环选中并滚动进视口，aria-selected 跟随', async () => {
    const wrapper = mountPalette()
    const input = wrapper.get('input')
    await input.trigger('keydown', { key: 'ArrowDown' })
    const options = wrapper.findAll('[role="option"]')
    expect(options[1].attributes('aria-selected')).toBe('true')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ block: 'nearest' })
    await input.trigger('keydown', { key: 'ArrowUp' })
    expect(options[0].attributes('aria-selected')).toBe('true')
    await input.trigger('keydown', { key: 'ArrowUp' })
    expect(wrapper.findAll('[role="option"]').slice(-1)[0]?.attributes('aria-selected')).toBe('true')
    wrapper.unmount()
  })

  it('输入筛选后 Enter 执行当前项并关闭面板', async () => {
    const wrapper = mountPalette()
    const input = wrapper.get('input')
    await input.setValue('系统设置')
    await input.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('action')?.[0]).toEqual(['settings'])
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('Esc 关闭；无匹配时给出空态提示', async () => {
    const wrapper = mountPalette()
    const input = wrapper.get('input')
    await input.setValue('不存在的关键词zzz')
    expect(wrapper.text()).toContain('没有匹配项')
    await input.trigger('keydown', { key: 'Escape' })
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('频道与成员可在列表中被筛选并选择', async () => {
    const wrapper = mount(CommandPalette, {
      props: {
        open: true, listenGlobal: false, channels: [],
        agents: [{ id: 7, handle: 'muse7', display_name: '小七', transport: 'muse_direct' }] as never,
      },
      attachTo: document.body,
    })
    const input = wrapper.get('input')
    await input.setValue('小七')
    await input.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('openDm')?.[0]).toEqual([7])
    wrapper.unmount()
  })
})
