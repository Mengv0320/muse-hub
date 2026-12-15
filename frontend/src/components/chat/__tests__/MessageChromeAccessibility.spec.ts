import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import MessageActionBar from '@/components/chat/MessageActionBar.vue'
import MessageAttachmentGrid from '@/components/chat/MessageAttachmentGrid.vue'
import type { MessageAttachment, MessageOut } from '@/types/muse'

const attachment = (overrides: Partial<MessageAttachment>): MessageAttachment => ({
  file_id: 'file-1',
  url: '/api/media/file-1',
  filename: 'report.pdf',
  mime: 'application/pdf',
  kind: 'file',
  size: 1024,
  ...overrides,
})

describe('聊天附件与消息操作的无障碍/触控区', () => {
  it('图片预览按钮有可读标签并保证移动端最小高度', () => {
    const wrapper = mount(MessageAttachmentGrid, {
      props: { attachments: [attachment({ kind: 'image', filename: 'photo.png', mime: 'image/png' })] },
    })
    const button = wrapper.get('button')
    expect(button.attributes('aria-label')).toBe('预览图片 photo.png')
    expect(button.classes()).toContain('max-sm:min-h-10')
    wrapper.unmount()
  })

  it('文件预览链接保证移动端最小高度', () => {
    const wrapper = mount(MessageAttachmentGrid, { props: { attachments: [attachment({})] } })
    expect(wrapper.findAll('a')[0].classes()).toContain('max-sm:min-h-10')
    wrapper.unmount()
  })

  it('五个消息操作按钮均以 aria-label 对应 title', () => {
    const message = { id: 1, content: '内容' } as MessageOut
    const wrapper = mount(MessageActionBar, { props: { msg: message, isHuman: false } })
    const buttons = wrapper.findAll('[data-testid="message-actions"] button')
    expect(buttons.map((button) => button.attributes('aria-label'))).toEqual([
      '复制全文', '引用回复', '一键钉选到频道长期记忆', '转为任务', '删除单条',
    ])
    expect(buttons.every((button) => button.attributes('title') === button.attributes('aria-label'))).toBe(true)
    wrapper.unmount()
  })

  it('桌面消息操作栏保持可见，不依赖悬停显示', () => {
    const message = { id: 1, content: '内容' } as MessageOut
    const wrapper = mount(MessageActionBar, { props: { msg: message, isHuman: false } })
    const bar = wrapper.get('[data-testid="message-actions"]')
    expect(bar.classes()).not.toContain('lg:opacity-0')
    expect(bar.classes()).not.toContain('lg:pointer-events-none')
    expect(bar.classes()).not.toContain('lg:absolute')
    wrapper.unmount()
  })
})
