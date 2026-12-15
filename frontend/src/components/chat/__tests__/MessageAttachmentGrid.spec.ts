import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import MessageAttachmentGrid from '@/components/chat/MessageAttachmentGrid.vue'

describe('MessageAttachmentGrid 附件兜底', () => {
  it('图片加载失败展示占位，点击重试后重新请求并带 retry 参数', async () => {
    const wrapper = mount(MessageAttachmentGrid, {
      props: { attachments: [{ file_id: 'f1', filename: 'shot.png', url: '/api/media/shot', kind: 'image' }] as never },
    })
    expect(wrapper.get('button').classes()).toContain('max-sm:min-h-10')
    await wrapper.get('img').trigger('error')
    expect(wrapper.text()).toContain('图片加载失败')
    expect(wrapper.text()).toContain('点击重试')
    await wrapper.get('button').trigger('click')
    expect(wrapper.get('img').attributes('src')).toContain('retry=1')
    wrapper.unmount()
  })

  it('单张图片限制最大高度，避免超长图撑爆视口', () => {
    const wrapper = mount(MessageAttachmentGrid, {
      props: { attachments: [{ file_id: 'f1', filename: 'tall.png', url: '/api/media/tall', kind: 'image' }] as never },
    })
    expect(wrapper.get('img').classes()).toContain('max-h-[50vh]')
    wrapper.unmount()
  })

  it('文件卡片显示扩展名/大小/下载，下载链接带 download 属性', () => {
    const wrapper = mount(MessageAttachmentGrid, {
      props: { attachments: [{ file_id: 'f2', filename: 'report.pdf', url: '/api/media/r', kind: 'file', size: 2048 }] as never },
    })
    expect(wrapper.text()).toContain('PDF')
    expect(wrapper.text()).toContain('report.pdf')
    expect(wrapper.text()).toContain('2.0 KB')
    const link = wrapper.findAll('a').find((a) => a.attributes('download') === 'report.pdf')
    expect(link).toBeTruthy()
    wrapper.unmount()
  })
})
