import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import FleetGalleryModal from '@/components/agents/FleetGalleryModal.vue'

const getGallery = vi.fn()
const deleteVmFile = vi.fn()

vi.mock('@/api/vmMediaOps', () => ({
  vmMediaOpsApi: { getGallery: (...args: unknown[]) => getGallery(...args) },
}))
vi.mock('@/api/workspace', () => ({
  workspaceApi: { deleteVmFile: (...args: unknown[]) => deleteVmFile(...args) },
}))
vi.mock('@/api/channels', () => ({ channelApi: { list: vi.fn().mockResolvedValue({ items: [] }) } }))

type Row = {
  agent_id: number; handle: string; path: string; name: string; kind: string
  size: number; thumbnail_url: string; download_url: string
}
function makeRows(count: number, agentId = 1, prefix = 'img', kind = 'image'): Row[] {
  return Array.from({ length: count }, (_, i) => ({
    agent_id: agentId,
    handle: `agent${agentId}`,
    path: `/vm/${agentId}/${prefix}-${i + 1}.png`,
    name: `${prefix}-${i + 1}.png`,
    kind,
    size: 10,
    thumbnail_url: '',
    download_url: `/files/${agentId}/${prefix}-${i + 1}.png`,
  }))
}

function mountModal() {
  return mount(FleetGalleryModal, {
    props: { open: true, agents: [{ id: 1 }, { id: 2 }] as never },
  })
}

function lightboxButton(title: string): HTMLButtonElement | null {
  return document.body.querySelector<HTMLButtonElement>(`button[title="${title}"]`)
}

async function clickDeleteTwice(): Promise<void> {
  lightboxButton('从虚拟机删除')?.click()
  await nextTick()
  lightboxButton('再次点击确认删除')?.click()
  await flushPromises()
}

describe('作品墙：筛选/分页/预览与删除定位', () => {
  beforeEach(() => {
    getGallery.mockReset()
    deleteVmFile.mockReset()
    document.body.innerHTML = ''
  })

  it('筛选 Agent 图片→第二页→预览→上一张→关闭，筛选/页码/滚动位置保留', async () => {
    const rows = [...makeRows(50), ...makeRows(5, 2, 'video', 'video')]
    getGallery.mockResolvedValue({ items: rows, failed: [] })
    const wrapper = mountModal()
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      filter: string; agentFilter: number; galleryPage: number
      filtered: Row[]; preview: (item: Row) => void; lightboxIndex: number; lightboxOpen: boolean
    }

    vm.filter = 'image'
    vm.agentFilter = 1
    await nextTick()
    vm.galleryPage = 2
    await nextTick()
    expect(wrapper.findAll('article').length).toBe(24)
    expect(wrapper.text()).toContain('img-25.png')

    const scroller = wrapper.find('.feishu-scroll').element as HTMLElement
    scroller.scrollTop = 120

    vm.preview(vm.filtered[24])
    await flushPromises()
    expect(vm.lightboxOpen).toBe(true)
    expect(vm.lightboxIndex).toBe(24)
    expect(document.body.textContent).toContain('img-25.png')

    lightboxButton('上一张')?.click()
    await nextTick()
    expect(document.body.textContent).toContain('img-24.png')

    document.body.querySelector<HTMLButtonElement>('button[aria-label="关闭预览"]')?.click()
    await flushPromises()
    expect(vm.lightboxOpen).toBe(false)
    expect(vm.filter).toBe('image')
    expect(vm.agentFilter).toBe(1)
    expect(vm.galleryPage).toBe(2)
    expect(scroller.scrollTop).toBe(120)
    expect(wrapper.text()).toContain('img-25.png')
    expect(wrapper.text()).not.toContain('img-24.png')
  })

  it('删除第二页页尾项：按 Agent+路径移除并回退页码', async () => {
    getGallery.mockResolvedValue({ items: makeRows(25), failed: [] })
    deleteVmFile.mockResolvedValue(undefined)
    const wrapper = mountModal()
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      filter: string; galleryPage: number; items: Row[]
      filtered: Row[]; preview: (item: Row) => void; lightboxOpen: boolean
      lightboxIndex: number
    }
    vm.filter = 'image'
    await nextTick()
    vm.galleryPage = 2
    await nextTick()
    vm.preview(vm.filtered[24])
    await flushPromises()
    expect(vm.lightboxIndex).toBe(24)

    await clickDeleteTwice()
    expect(deleteVmFile).toHaveBeenCalledWith(1, '/vm/1/img-25.png')
    expect(vm.items.length).toBe(24)
    expect(vm.lightboxOpen).toBe(false)
    expect(vm.galleryPage).toBe(1)
    expect(vm.filter).toBe('image')
    const toasts = wrapper.emitted('toast') ?? []
    expect(toasts[toasts.length - 1]?.[0]).toEqual({ text: '已从虚拟机删除', tone: 'info' })
  })

  it('删除失败：保留列表与预览，只提示一次并可退出', async () => {
    getGallery.mockResolvedValue({ items: makeRows(3), failed: [] })
    deleteVmFile.mockRejectedValue(new ApiError('删除失败，请稍后重试', 500))
    const wrapper = mountModal()
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      items: Row[]; filtered: Row[]; preview: (item: Row) => void; lightboxOpen: boolean
    }
    vm.preview(vm.filtered[1])
    await flushPromises()

    await clickDeleteTwice()
    expect(vm.items.length).toBe(3)
    expect(vm.lightboxOpen).toBe(true)
    expect(wrapper.emitted('toast')?.filter((event) => (event[0] as { text: string }).text === '删除失败，请稍后重试')).toHaveLength(1)
    expect(lightboxButton('从虚拟机删除')).not.toBeNull()
    document.body.querySelector<HTMLButtonElement>('button[aria-label="关闭预览"]')?.click()
    await flushPromises()
    expect(vm.lightboxOpen).toBe(false)
  })

  it('同名文件按 Agent+路径定位，删除一台 Agent 不影响另一台', async () => {
    const same = [
      { ...makeRows(1, 1, 'same')[0], path: '/vm/shared/logo.png', name: 'logo.png' },
      { ...makeRows(1, 2, 'same')[0], path: '/vm/shared/logo.png', name: 'logo.png' },
    ]
    getGallery.mockResolvedValue({ items: same, failed: [] })
    const wrapper = mountModal()
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      items: Row[]; filtered: Row[]; preview: (item: Row) => void
      onLightboxRemoved: (item: { agent_id?: number; path?: string }) => void
    }
    vm.preview(vm.filtered[1])
    await flushPromises()
    expect(document.body.textContent).toContain('agent2')
    vm.onLightboxRemoved({ agent_id: 2, path: '/vm/shared/logo.png' })
    await nextTick()
    expect(vm.items).toHaveLength(1)
    expect(vm.items[0].agent_id).toBe(1)
  })

  it('筛选中刷新：旧响应不覆盖新结果，失败保留筛选与页码', async () => {
    let resolveLate: (value: unknown) => void = () => {}
    let resolveFresh: (value: unknown) => void = () => {}
    const late = new Promise((resolve) => { resolveLate = resolve })
    const fresh = new Promise((resolve) => { resolveFresh = resolve })
    getGallery.mockResolvedValueOnce({ items: makeRows(3), failed: [] })
    const wrapper = mountModal()
    await flushPromises()
    const vm = wrapper.vm as unknown as {
      filter: string; galleryPage: number; items: Row[]; load: () => Promise<void>
    }
    vm.filter = 'image'
    vm.galleryPage = 1

    getGallery.mockReturnValueOnce(late)
    const staleCall = vm.load()
    getGallery.mockReturnValueOnce(fresh)
    const freshCall = vm.load()
    resolveFresh({ items: makeRows(30, 2, 'new'), failed: [] })
    await freshCall
    expect(vm.items).toHaveLength(30)

    resolveLate({ items: makeRows(9, 1, 'old'), failed: [] })
    await staleCall
    expect(vm.items).toHaveLength(30)
    expect(vm.items[0].name).toBe('new-1.png')

    getGallery.mockRejectedValueOnce(new ApiError('素材库加载失败', 500))
    vm.galleryPage = 2
    await vm.load()
    expect(vm.filter).toBe('image')
    expect(vm.galleryPage).toBe(2)
    expect(wrapper.find('.bg-red-50').text()).toContain('素材库加载失败')
  })

  it('缩略图破图显示占位，预览可用键盘左右切图', async () => {
    const rows = makeRows(3)
    rows[0].thumbnail_url = '/thumb/1.png'
    getGallery.mockResolvedValue({ items: rows, failed: [] })
    const wrapper = mountModal()
    await flushPromises()
    const img = wrapper.find('article img')
    expect(img.exists()).toBe(true)
    await img.trigger('error')
    expect(wrapper.text()).toContain('图片加载失败')

    const vm = wrapper.vm as unknown as { filtered: Row[]; preview: (item: Row) => void }
    vm.preview(vm.filtered[0])
    await flushPromises()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await nextTick()
    expect(document.body.textContent).toContain('img-2.png')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }))
    await nextTick()
    expect(document.body.textContent).toContain('img-1.png')
    document.body.querySelector<HTMLButtonElement>('button[aria-label="关闭预览"]')?.click()
    await flushPromises()
  })
})
