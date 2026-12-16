import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import FleetEmailInboxModal from '@/components/agents/FleetEmailInboxModal.vue'

const emails = vi.fn()
const thread = vi.fn()
const emailSettings = vi.fn()

vi.mock('@/api/fleetControl', () => ({
  fleetControlApi: {
    emails: (...args: unknown[]) => emails(...args),
    thread: (...args: unknown[]) => thread(...args),
    checkHandle: vi.fn().mockResolvedValue({ handle: 'x', available: true }),
    provisionMailbox: vi.fn(),
  },
}))
vi.mock('@/api/nativeExtras', () => ({
  nativeExtrasApi: {
    emailSettings: (...args: unknown[]) => emailSettings(...args),
    updateEmailSettings: vi.fn(),
    revokeEmailOwner: vi.fn(),
    deleteEmailMessage: vi.fn(),
  },
  downloadEmailAttachment: vi.fn(),
}))

function makeThread(i: number) {
  return {
    id: `t${i}`,
    subject: `主题-${i}`,
    snippet: `这是第 ${i} 封邮件的摘要片段`,
    from: `sender-${i}@very-long-domain-example.com`,
    updated_at: '2026-01-01T00:00:00Z',
    unread: false,
  }
}

function makeMessage() {
  return [{
    id: 'm1',
    from: 'no-reply@very-long-domain-example.com',
    to: 'a1@muse.ai',
    subject: '登录验证码',
    body: `您的验证码是 123456\n请访问 https://example.com/${'very-long-path-'.repeat(12)}`,
    created_at: '2026-01-01T00:00:00Z',
  }]
}

function makeInbox() {
  return {
    total: 2,
    ready: 2,
    emails: [
      {
        agent_id: 1, handle: 'a1', display_name: 'Agent One', address: 'a1@muse.ai',
        threads: Array.from({ length: 20 }, (_, i) => makeThread(i + 1)),
        error: null, mail_state: 'enabled', mail_hint: null,
      },
      {
        agent_id: 2, handle: 'a2', display_name: 'Agent Two', address: 'a2@muse.ai',
        threads: [makeThread(100)],
        error: null, mail_state: 'enabled', mail_hint: null,
      },
    ],
  }
}

describe('军团邮箱手机列表/正文/返回', () => {
  beforeEach(() => {
    emails.mockReset()
    thread.mockReset()
    emailSettings.mockReset()
    emails.mockResolvedValue(makeInbox())
    thread.mockResolvedValue(makeMessage())
    emailSettings.mockResolvedValue({
      settings: { include_signature: false, background_sync: false, signature: '' },
      owners: [],
    })
  })

  it('列表→第二页线程→正文→返回：Agent、页码、滚动与当前线程都保留', async () => {
    const wrapper = mount(FleetEmailInboxModal, { props: { open: true } })
    await flushPromises()
    await flushPromises()
    expect(thread).toHaveBeenCalledWith(1, 't1')

    const nextButton = wrapper.findAll('button').find((button) => button.text() === '下一页')
    expect(nextButton).toBeTruthy()
    await nextButton!.trigger('click')
    await nextTick()
    expect(wrapper.text()).toContain('2 / 2（共 20 封）')

    const list = wrapper.findAll('.feishu-scroll').find((el) => el.text().includes('邮件列表'))
    expect(list).toBeTruthy()
    ;(list!.element as HTMLElement).scrollTop = 96

    const target = wrapper.findAll('button').find((button) => button.text().includes('主题-16'))
    expect(target).toBeTruthy()
    await target!.trigger('click')
    await flushPromises()
    expect(thread).toHaveBeenLastCalledWith(1, 't16')
    expect(wrapper.find('section').classes()).toContain('flex')

    const back = wrapper.findAll('button').find((button) => button.text().includes('返回列表'))
    expect(back).toBeTruthy()
    await back!.trigger('click')
    await nextTick()

    const section = wrapper.find('section')
    expect(section.classes()).toContain('hidden')
    expect(wrapper.text()).toContain('2 / 2（共 20 封）')
    expect(wrapper.text()).toContain('主题-16')
    expect((list!.element as HTMLElement).scrollTop).toBe(96)
    const agentButton = wrapper.findAll('button').find((button) => button.text().includes('a1@muse.ai'))
    expect(agentButton?.classes()).toContain('bg-[#F4F4F6]')

    await wrapper.find('button[aria-label="关闭"]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('正文加载失败显示错误与重试，仍可返回列表并退出', async () => {
    emails.mockResolvedValue({
      total: 1,
      ready: 1,
      emails: [{
        agent_id: 1, handle: 'a1', display_name: 'Agent One', address: 'a1@muse.ai',
        threads: [makeThread(1)], error: null, mail_state: 'enabled', mail_hint: null,
      }],
    })
    thread.mockRejectedValue(new ApiError('正文读取失败', 500))
    const wrapper = mount(FleetEmailInboxModal, { props: { open: true } })
    await flushPromises()
    await flushPromises()
    const target = wrapper.findAll('button').find((button) => button.text().includes('主题-1'))
    await target!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('正文读取失败')
    expect(wrapper.findAll('button').some((button) => button.text() === '重试')).toBe(true)

    const back = wrapper.findAll('button').find((button) => button.text().includes('返回列表'))
    await back!.trigger('click')
    await nextTick()
    expect(wrapper.find('section').classes()).toContain('hidden')
    await wrapper.find('button[aria-label="关闭"]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('creatable 状态显示开通面板而不是邮件正文，建议地址不当作已建箱', async () => {
    emails.mockResolvedValue({
      total: 1,
      ready: 0,
      emails: [{
        agent_id: 1, handle: 'suggested', display_name: 'Agent One', address: null,
        threads: [makeThread(1)], error: null, mail_state: 'creatable',
        mail_hint: '该账号具备 Muse Mail 资格，可直接创建邮箱',
      }],
    })
    const wrapper = mount(FleetEmailInboxModal, { props: { open: true } })
    await flushPromises()
    await flushPromises()
    expect(wrapper.text()).toContain('该账号可开通 Muse Mail')
    expect(wrapper.text()).not.toContain('已开通 Muse Mail')
    expect(wrapper.find('input[placeholder="邮箱前缀"]').exists()).toBe(true)
    expect(wrapper.findAll('article')).toHaveLength(0)
    wrapper.unmount()
  })

  it('长标题、长地址、长链接与正文使用截断/任意换行类', async () => {
    const wrapper = mount(FleetEmailInboxModal, { props: { open: true } })
    await flushPromises()
    await flushPromises()
    const target = wrapper.findAll('button').find((button) => button.text().includes('主题-1'))
    await target!.trigger('click')
    await flushPromises()
    expect(wrapper.find('h3').classes()).toContain('truncate')
    expect(wrapper.find('article .whitespace-pre-wrap').classes()).toContain('[overflow-wrap:anywhere]')
  })
})
