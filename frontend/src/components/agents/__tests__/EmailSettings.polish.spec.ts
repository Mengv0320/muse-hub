import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import EmailSettingsDrawer from '@/components/agents/EmailSettingsDrawer.vue'
import EmailSettingsForm from '@/components/agents/EmailSettingsForm.vue'

const emailSettings = vi.fn()
const updateEmailSettings = vi.fn()
const downloadEmailAttachment = vi.fn()

vi.mock('@/api/nativeExtras', () => ({
  nativeExtrasApi: {
    emailSettings: (...args: unknown[]) => emailSettings(...args),
    updateEmailSettings: (...args: unknown[]) => updateEmailSettings(...args),
    revokeEmailOwner: vi.fn(),
    deleteEmailMessage: vi.fn(),
  },
  downloadEmailAttachment: (...args: unknown[]) => downloadEmailAttachment(...args),
}))

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej })
  return { promise, resolve, reject }
}

const longName = `${'extremely-long-attachment-name-'.repeat(8)}.pdf`
const message = {
  id: 'm1',
  subject: '很长的邮件主题'.repeat(12),
  attachments: [{ index: 0, filename: longName, size: 1024 }],
}
const bundle = {
  settings: { include_signature: false, background_sync: false, signature: '原签名' },
  owners: [
    { id: 'o1', email_address: 'owner-one@very-long-domain-example.com', created_at: '2026-01-01T00:00:00Z' },
    { id: 'o2', email_address: 'owner-two@very-long-domain-example.com', created_at: null },
  ],
}

describe('邮箱设置抽屉', () => {
  beforeEach(() => {
    emailSettings.mockReset()
    updateEmailSettings.mockReset()
    downloadEmailAttachment.mockReset()
    emailSettings.mockResolvedValue(bundle)
  })

  it('所有者列表来自 data 解包后的 owners，长附件名截断', async () => {
    const wrapper = mount(EmailSettingsDrawer, { props: { open: true, agentId: 1, message } })
    await flushPromises()
    expect(emailSettings).toHaveBeenCalledWith(1)
    const text = document.body.textContent ?? ''
    expect(text).toContain('owner-one@very-long-domain-example.com')
    expect(text).toContain('owner-two@very-long-domain-example.com')
    const name = Array.from(document.querySelectorAll('span')).find((node) => node.textContent === longName)
    expect(name?.className).toContain('truncate')
    expect((document.querySelector('textarea') as HTMLTextAreaElement).value).toBe('原签名')
    wrapper.unmount()
  })

  it('附件下载失败只提示一次，防连点只发出一次请求', async () => {
    const pending = deferred<void>()
    downloadEmailAttachment.mockReturnValue(pending.promise)
    const wrapper = mount(EmailSettingsDrawer, { props: { open: true, agentId: 1, message } })
    await flushPromises()
    const button = Array.from(document.querySelectorAll('button')).find((node) => node.textContent?.includes('下载'))
    expect(button).toBeTruthy()
    const element = button as HTMLButtonElement
    element.click()
    element.click()
    await nextTick()
    expect(downloadEmailAttachment).toHaveBeenCalledTimes(1)

    pending.reject(new ApiError('附件下载失败 (500)', 500))
    await flushPromises()
    const errors = wrapper.emitted('toast')?.filter((event) => (event[0] as { tone: string }).tone === 'error') ?? []
    expect(errors).toHaveLength(1)
    expect((errors[0][0] as { text: string }).text).toBe('附件下载失败 (500)')
    expect((Array.from(document.querySelectorAll('button')).find((node) => node.textContent?.includes('下载')) as HTMLButtonElement).disabled).toBe(false)
    wrapper.unmount()
  })
})

describe('邮箱设置保存', () => {
  beforeEach(() => {
    updateEmailSettings.mockReset()
  })

  it('保存防连点，失败保留已编辑签名并提示一次', async () => {
    const pending = deferred<never>()
    updateEmailSettings.mockReturnValue(pending.promise)
    const wrapper = mount(EmailSettingsForm, { props: { agentId: 1, settings: bundle.settings } })
    const textarea = wrapper.find('textarea')
    await textarea.setValue('新签名内容')
    const save = wrapper.findAll('button').find((node) => node.text().includes('保存邮箱设置'))
    const element = save!.element as HTMLButtonElement
    element.click()
    element.click()
    await nextTick()
    expect(updateEmailSettings).toHaveBeenCalledTimes(1)

    pending.reject(new ApiError('保存邮箱设置失败', 500))
    await flushPromises()
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('新签名内容')
    const errors = wrapper.emitted('toast')?.filter((event) => (event[0] as { tone: string }).tone === 'error') ?? []
    expect(errors).toHaveLength(1)
    expect(wrapper.text()).toContain('未保存')
    expect(wrapper.text()).toContain('保存邮箱设置')
  })

  it('保存中切换 Agent，旧响应不得发 saved 或 toast', async () => {
    const pending = deferred<{ settings: typeof bundle.settings }>()
    updateEmailSettings.mockReturnValue(pending.promise)
    const wrapper = mount(EmailSettingsForm, { props: { agentId: 1, settings: bundle.settings } })
    await wrapper.find('textarea').setValue('agent1 签名')
    ;(wrapper.findAll('button').find((node) => node.text().includes('保存邮箱设置'))!.element as HTMLButtonElement).click()
    await nextTick()
    await wrapper.setProps({
      agentId: 2,
      settings: { include_signature: true, background_sync: true, signature: 'agent2 签名' },
    })
    pending.resolve({ settings: { include_signature: true, background_sync: true, signature: 'agent1 签名' } })
    await flushPromises()
    expect(wrapper.emitted('saved')).toBeUndefined()
    expect(wrapper.emitted('toast')).toBeUndefined()
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('agent2 签名')
  })
})
