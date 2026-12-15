import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ToastStack from '@/components/shared/ToastStack.vue'

describe('ToastStack 可访问性与失败提示', () => {
  it('用 aria-live 播报，且错误不只靠颜色区分（有图标）', () => {
    const wrapper = mount(ToastStack, {
      props: {
        toasts: [
          { id: 1, text: '保存失败', tone: 'error' },
          { id: 2, text: '已保存', tone: 'success' },
        ],
      },
    })
    const root = wrapper.get('[role="status"]')
    expect(root.attributes('aria-live')).toBe('polite')
    expect(wrapper.findAll('svg')).toHaveLength(2)
    expect(wrapper.text()).toContain('保存失败')
  })

  it('长文案可换行，不撑破窄屏容器', () => {
    const wrapper = mount(ToastStack, { props: { toasts: [{ id: 3, text: 'x'.repeat(200), tone: 'info' }] } })
    expect(wrapper.get('span').classes()).toContain('break-words')
  })
})
