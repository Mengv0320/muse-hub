import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import { settingsApi } from '@/api/settings'
import SettingsModal from '@/components/settings/SettingsModal.vue'
import SettingsWebhookTab from '@/components/settings/SettingsWebhookTab.vue'

vi.mock('@/api/settings', () => ({
  settingsApi: {
    get: vi.fn(), update: vi.fn(), rotateApiKey: vi.fn(), testWebhook: vi.fn(), checkNetwork: vi.fn(),
  },
}))

const emptySettings = {
  default_proxy: '', openai_api_key: '', webhook_url: '', webhook_type: 'auto', webhook_events: [],
}

describe('SettingsModal 表单校验与失败保值', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(settingsApi.get).mockResolvedValue(emptySettings as never)
    vi.mocked(settingsApi.update).mockResolvedValue(emptySettings as never)
  })

  it('代理地址格式错误时即时提示并禁用保存按钮', async () => {
    const wrapper = mount(SettingsModal, { props: { open: true } })
    const input = wrapper.findAll('input').find((i) => i.attributes('type') === 'text')!
    await input.setValue('ftp://example.com')
    expect(wrapper.text()).toContain('代理地址需以 http://、https:// 或 socks5:// 开头')
    const save = wrapper.findAll('button').find((b) => b.text().includes('保存代理'))!
    expect(save.attributes('disabled')).toBeDefined()
    expect(wrapper.get('[role="dialog"]').attributes('aria-label')).toBe('系统设置')
    wrapper.unmount()
  })

  it('Esc 关闭设置弹窗', async () => {
    const wrapper = mount(SettingsModal, { props: { open: true } })
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('Webhook 非 http(s) 地址校验拦截', async () => {
    const wrapper = mount(SettingsWebhookTab)
    await flushPromises()
    const input = wrapper.get('#webhook-url')
    await input.setValue('javascript:alert(1)')
    expect(wrapper.text()).toContain('只支持 http:// 或 https:// 地址')
    await wrapper.findAll('button').find((b) => b.text().includes('保存配置'))!.trigger('click')
    expect(settingsApi.update).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('保存失败时保留用户输入并展示错误原因', async () => {
    vi.mocked(settingsApi.update).mockRejectedValueOnce(new ApiError('模拟服务端失败', 500))
    const wrapper = mount(SettingsWebhookTab)
    await flushPromises()
    const input = wrapper.get('#webhook-url')
    await input.setValue('https://example.com/hook')
    await wrapper.findAll('button').find((b) => b.text().includes('保存配置'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('已保留你刚输入的内容')
    expect(wrapper.text()).toContain('模拟服务端失败')
    expect((wrapper.get('#webhook-url').element as HTMLInputElement).value).toBe('https://example.com/hook')
    wrapper.unmount()
  })

  it('测试 Webhook 返回状态码与耗时反馈', async () => {
    vi.mocked(settingsApi.testWebhook).mockResolvedValueOnce({ delivered: true, event_type: 'test' } as never)
    const wrapper = mount(SettingsWebhookTab)
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text().includes('发测试通知'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('测试反馈：HTTP 2xx')
    expect(wrapper.text()).toContain('已送达')
    wrapper.unmount()
  })
})
