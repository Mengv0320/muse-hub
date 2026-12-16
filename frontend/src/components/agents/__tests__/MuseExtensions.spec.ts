import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ConnectorDetailDrawer from '@/components/agents/ConnectorDetailDrawer.vue'
import VoiceCatalogPane from '@/components/agents/VoiceCatalogPane.vue'
import FileLibrarySearchPane from '@/components/vm/FileLibrarySearchPane.vue'
import FeedPodcastsModal from '@/components/agents/FeedPodcastsModal.vue'
import { ApiError } from '@/api/client'

const api = vi.hoisted(() => ({
  connectorPermissions: vi.fn(),
  connectorWebhooks: vi.fn(),
  connectorAccounts: vi.fn(),
  voiceCatalog: vi.fn(),
  voiceCatalogFilters: vi.fn(),
  voiceActive: vi.fn(),
  voiceCustomVoices: vi.fn(),
  fsLibrary: vi.fn(),
  fsSearch: vi.fn(),
  memoryReindex: vi.fn(),
  memoryConsolidate: vi.fn(),
  feedList: vi.fn(),
  podcastEpisodes: vi.fn(),
  feedSearch: vi.fn(),
  feedUnit: vi.fn(),
}))

vi.mock('@/api/museExtensions', () => ({ museExtensionsApi: api }))

const filePage = (entries: unknown[] = [], hasMore = false) => ({ entries, has_more: hasMore, total: entries.length })

function emptyVoiceMocks(): void {
  api.voiceCatalog.mockResolvedValue({ voices: [] })
  api.voiceCatalogFilters.mockResolvedValue({ filter_options: { gender: [], accent: [], tone: [] } })
  api.voiceActive.mockResolvedValue({})
  api.voiceCustomVoices.mockResolvedValue({ voices: [] })
}

describe('ConnectorDetailDrawer', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.connectorPermissions.mockResolvedValue({ sections: [{ groups: [{ name: 'g1' }] }] })
    api.connectorWebhooks.mockResolvedValue({ sources: ['webhook_a'] })
    api.connectorAccounts.mockResolvedValue({ supports_multiple_accounts: false, accounts: [] })
  })

  it('正常态显示权限分组、Webhook 来源与单账号提示', async () => {
    const wrapper = mount(ConnectorDetailDrawer, { props: { agentId: 1, connectorId: 'gmail', connectorName: 'Gmail' } })
    await flushPromises()
    expect(wrapper.text()).toContain('权限分组（1）')
    expect(wrapper.text()).toContain('Webhook 来源（1）')
    expect(wrapper.text()).toContain('webhook_a')
    expect(wrapper.text()).toContain('单账号模式')
  })

  it('connectors.accounts 返回 404 时降级为单账号模式', async () => {
    api.connectorAccounts.mockRejectedValueOnce(new ApiError('connector does not support multiple accounts: gmail', 404))
    const wrapper = mount(ConnectorDetailDrawer, { props: { agentId: 1, connectorId: 'gmail' } })
    await flushPromises()
    expect(wrapper.text()).toContain('单账号模式')
    expect(wrapper.text()).not.toContain('加载失败')
  })

  it('403 时显示权限提示', async () => {
    api.connectorPermissions.mockRejectedValueOnce(new ApiError('requires higher permission', 403))
    const wrapper = mount(ConnectorDetailDrawer, { props: { agentId: 1, connectorId: 'gmail' } })
    await flushPromises()
    expect(wrapper.text()).toContain('此连接器需要更高权限')
  })

  it('切换 agent 后以最后一次请求结果为准', async () => {
    let release!: (value: unknown) => void
    api.connectorPermissions.mockImplementationOnce(() => new Promise((resolve) => { release = resolve }))
    api.connectorPermissions.mockResolvedValueOnce({ sections: [{ groups: [{ name: 'B' }] }] })
    const wrapper = mount(ConnectorDetailDrawer, { props: { agentId: 1, connectorId: 'c' } })
    await wrapper.setProps({ agentId: 2 })
    await flushPromises()
    expect(wrapper.text()).toContain('"name": "B"')
    release({ sections: [{ groups: [{ name: 'A' }] }] })
    await flushPromises()
    expect(wrapper.text()).not.toContain('"name": "A"')
  })
})

describe('VoiceCatalogPane', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    emptyVoiceMocks()
  })

  it('正常态显示目录项 id 与 voice_id 两种标识', async () => {
    api.voiceCatalog.mockResolvedValue({
      voices: [{ id: 'v1', name: 'Aria', description: '温和', accent: 'US', gender: 'female', tone: 'calm', is_selected: true }],
    })
    api.voiceCatalogFilters.mockResolvedValue({ filter_options: { gender: ['female', 'male'], accent: [], tone: [] } })
    api.voiceActive.mockResolvedValue({ voice_id: 'v1', voice_name: 'Aria' })
    const wrapper = mount(VoiceCatalogPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('voice_id：v1')
    expect(wrapper.text()).toContain('目录项 id：v1')
    expect(wrapper.text()).toContain('语音目录')
  })

  it('空目录显示空态文案', async () => {
    const wrapper = mount(VoiceCatalogPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('没有匹配的音色')
  })

  it('403 时显示未开通文案', async () => {
    api.voiceCatalog.mockRejectedValueOnce(new ApiError('voice_calling is not enabled', 403))
    const wrapper = mount(VoiceCatalogPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('语音能力未开通')
  })

  it('切换 agentId 时先清空旧列表，不显示上一 Agent 的音色', async () => {
    api.voiceCatalog.mockResolvedValueOnce({
      voices: [{ id: 'v1', name: 'Aria', description: '温和', accent: 'US', gender: 'female', tone: 'calm' }],
    })
    const wrapper = mount(VoiceCatalogPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('Aria')
    api.voiceCatalog.mockImplementationOnce(() => new Promise(() => {}))
    await wrapper.setProps({ agentId: 2 })
    await flushPromises()
    expect(wrapper.text()).not.toContain('Aria')
    expect(wrapper.text()).toContain('加载中')
  })
})

describe('FileLibrarySearchPane', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.fsLibrary.mockResolvedValue(filePage([{ name: 'a.png', path: 'a.png', size: 123 }]))
    api.fsSearch.mockResolvedValue(filePage([]))
    api.memoryReindex.mockResolvedValue({ ok: true })
    api.memoryConsolidate.mockResolvedValue({ ok: true })
  })

  it('正常态显示文件条目与总数', async () => {
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('a.png')
    expect(wrapper.text()).toContain('共 1 条')
  })

  it('空列表显示暂无文件', async () => {
    api.fsLibrary.mockResolvedValue(filePage([]))
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('暂无文件')
  })

  it('403 时显示无权访问', async () => {
    api.fsLibrary.mockRejectedValueOnce(new ApiError('fs not allowed', 403))
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('无权访问：')
  })

  it('空 path 搜索显示明确错误且不调用 fsSearch', async () => {
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    const input = wrapper.find('input[placeholder="路径（必填）"]')
    await input.setValue('')
    const searchBtn = wrapper.findAll('button').find((item) => item.text() === '搜索')
    await searchBtn!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('请填写路径（path 必填）')
    expect(api.fsSearch).not.toHaveBeenCalled()
  })

  it('重建记忆索引需要二次确认', async () => {
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    await wrapper.findAll('button').find((item) => item.text() === '重建记忆索引')!.trigger('click')
    expect(wrapper.text()).toContain('确认重建记忆索引？')
    expect(wrapper.text()).toContain('全文索引')
    expect(api.memoryReindex).not.toHaveBeenCalled()
    await wrapper.findAll('button').find((item) => item.text() === '确认执行')!.trigger('click')
    await flushPromises()
    expect(api.memoryReindex).toHaveBeenCalledWith(1, true)
  })

  it('确认执行防连点，切换 agentId 清空旧条目且旧结果不回写', async () => {
    let release!: (value: unknown) => void
    api.memoryReindex.mockImplementationOnce(() => new Promise((resolve) => { release = resolve }))
    const wrapper = mount(FileLibrarySearchPane, { props: { agentId: 1 } })
    await flushPromises()
    await wrapper.findAll('button').find((item) => item.text() === '重建记忆索引')!.trigger('click')
    const confirmBtn = () => wrapper.findAll('button').find((item) => item.text() === '确认执行')!
    await confirmBtn().trigger('click')
    await confirmBtn().trigger('click')
    expect(api.memoryReindex).toHaveBeenCalledTimes(1)
    api.fsLibrary.mockResolvedValue(filePage([]))
    await wrapper.setProps({ agentId: 2 })
    await flushPromises()
    expect(wrapper.text()).not.toContain('a.png')
    expect(wrapper.text()).not.toContain('确认重建记忆索引？')
    expect(wrapper.text()).toContain('暂无文件')
    release({ ok: true })
    await flushPromises()
    expect(wrapper.text()).not.toContain('已提交记忆索引重建')
  })
})

describe('FeedPodcastsModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.feedList.mockResolvedValue({
      days: [
        {
          local_date: '2026-12-14',
          editions: [
            { title: '晚报', units: [{ unit_id: 'u1', title: '今日标题', emoji: '☁️' }] },
          ],
        },
      ],
    })
    api.podcastEpisodes.mockResolvedValue({ episodes: [] })
    api.feedSearch.mockResolvedValue({ units: [{ unit_id: 'u9', title: '搜索结果' }] })
    api.feedUnit.mockResolvedValue({ unit: { unit_id: 'u1', title: '详情标题', body_md: '正文内容' } })
  })

  it('打开时加载信息流并渲染层级', async () => {
    const wrapper = mount(FeedPodcastsModal, { props: { agentId: 1, open: true } })
    await flushPromises()
    expect(wrapper.text()).toContain('今日标题')
    expect(wrapper.text()).toContain('晚报')
  })

  it('点击单元后加载详情', async () => {
    const wrapper = mount(FeedPodcastsModal, { props: { agentId: 1, open: true } })
    await flushPromises()
    await wrapper.findAll('button').find((item) => item.text().includes('今日标题'))!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('正文内容')
  })

  it('切换播客 tab 时才懒加载单集', async () => {
    const wrapper = mount(FeedPodcastsModal, { props: { agentId: 1, open: true } })
    await flushPromises()
    expect(api.podcastEpisodes).not.toHaveBeenCalled()
    await wrapper.findAll('button').find((item) => item.text() === '播客')!.trigger('click')
    await flushPromises()
    expect(api.podcastEpisodes).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('暂无播客单集')
  })

  it('搜索信息流调用 feedSearch 并显示结果', async () => {
    const wrapper = mount(FeedPodcastsModal, { props: { agentId: 1, open: true } })
    await flushPromises()
    await wrapper.find('input[type="search"]').setValue('笔记本')
    await wrapper.findAll('button').find((item) => item.text() === '搜索')!.trigger('click')
    await flushPromises()
    expect(api.feedSearch).toHaveBeenCalledWith(1, '笔记本')
    expect(wrapper.text()).toContain('搜索结果')
  })

  it('403 时显示权限提示', async () => {
    api.feedList.mockRejectedValueOnce(new ApiError('feed blocked', 403))
    const wrapper = mount(FeedPodcastsModal, { props: { agentId: 1, open: true } })
    await flushPromises()
    expect(wrapper.text()).toContain('暂无权限')
  })
})
