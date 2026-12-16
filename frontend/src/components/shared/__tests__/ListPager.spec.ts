import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import ListPager from '../ListPager.vue'

describe('ListPager', () => {
  it('hides the pager when there is only one page', () => {
    const wrapper = mount(ListPager, { props: { page: 1, pages: 1 } })
    expect(wrapper.text()).not.toContain('上一页')
  })

  it('shows the page indicator and disables prev on the first page', async () => {
    const wrapper = mount(ListPager, { props: { page: 1, pages: 3 } })
    const buttons = wrapper.findAll('button')
    expect(wrapper.text()).toContain('1 / 3')
    expect(buttons[0].attributes('disabled')).toBeDefined()
    expect(buttons[1].attributes('disabled')).toBeUndefined()
    await buttons[1].trigger('click')
    expect(wrapper.emitted('next')).toHaveLength(1)
  })

  it('disables next on the last page and emits prev from a middle page', async () => {
    const wrapper = mount(ListPager, { props: { page: 2, pages: 3 } })
    const buttons = wrapper.findAll('button')
    expect(buttons[1].attributes('disabled')).toBeUndefined()
    await buttons[0].trigger('click')
    expect(wrapper.emitted('prev')).toHaveLength(1)
    await wrapper.setProps({ page: 3 })
    expect(wrapper.findAll('button')[1].attributes('disabled')).toBeDefined()
  })

  it('keeps both actions enabled on a middle page', () => {
    const wrapper = mount(ListPager, { props: { page: 2, pages: 3 } })
    const buttons = wrapper.findAll('button')
    expect(buttons.every((button) => button.attributes('disabled') === undefined)).toBe(true)
  })
})
