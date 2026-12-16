import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import FleetGalleryModal from '@/components/agents/FleetGalleryModal.vue'

const getGallery = vi.fn()

vi.mock('@/api/vmMediaOps', () => ({
  vmMediaOpsApi: { getGallery: (...args: unknown[]) => getGallery(...args) },
}))

const rows = [
  { agent_id: 1, handle: 'a', path: '/x/a.png', name: 'a.png', kind: 'image', size: 10, thumbnail_url: '', download_url: '' },
  { agent_id: 1, handle: 'a', path: '/x/b.png', name: 'b.png', kind: 'image', size: 10, thumbnail_url: '', download_url: '' },
  { agent_id: 1, handle: 'a', path: '/x/c.mp4', name: 'c.mp4', kind: 'video', size: 10, thumbnail_url: '', download_url: '' },
]

describe('FleetGalleryModal 预览索引跟随筛选', () => {
  beforeEach(() => {
    getGallery.mockReset()
    getGallery.mockResolvedValue({ items: rows, failed: [] })
  })

  it('切换筛选后预览集合与索引都基于筛选结果', async () => {
    const wrapper = mount(FleetGalleryModal, { props: { open: true, agents: [{ id: 1, handle: 'a' }] as never } })
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      items: typeof rows
      filter: string
      previewItems: (typeof rows)
      filtered: (typeof rows)
      lightboxIndex: number
      preview: (item: (typeof rows)[number]) => void
    }

    vm.filter = 'image'
    await flushPromises()
    expect(vm.previewItems.length).toBe(2)
    expect(vm.filtered.length).toBe(2)

    vm.preview(vm.filtered[1])
    await flushPromises()
    expect(vm.lightboxIndex).toBe(1)
    expect(vm.previewItems[1].path).toBe('/x/b.png')
  })

  it('删除后索引按剩余筛选结果重新校准', async () => {
    const wrapper = mount(FleetGalleryModal, { props: { open: true, agents: [{ id: 1, handle: 'a' }] as never } })
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      filter: string
      previewItems: (typeof rows)
      lightboxIndex: number
      preview: (item: (typeof rows)[number]) => void
      onLightboxRemoved: (removed: { path: string; agent_id: number }) => void
    }
    vm.filter = 'image'
    await flushPromises()
    vm.preview(vm.previewItems[1])
    vm.onLightboxRemoved({ path: '/x/b.png', agent_id: 1 })
    await flushPromises()
    expect(vm.previewItems.length).toBe(1)
  })
})
