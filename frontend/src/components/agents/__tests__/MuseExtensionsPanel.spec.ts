import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import MuseExtensionsPanel from '@/components/agents/MuseExtensionsPanel.vue'
import type { AgentOut } from '@/types/agents'

const api = vi.hoisted(() => ({
  listNodes: vi.fn(),
  renameNode: vi.fn(),
  nodeAction: vi.fn(),
  memorySearch: vi.fn(),
  connectorsList: vi.fn(),
  feedStatus: vi.fn(),
  voiceAnnouncement: vi.fn(),
}))

vi.mock('@/api/museExtensions', () => ({ museExtensionsApi: api }))

const agent = { id: 7 } as unknown as AgentOut

function setDefaults(): void {
  api.listNodes.mockResolvedValue({
    nodes: [{ node_id: 'node-1', display_name: '主力机', online: true, platform: 'win32', connection_state: 'connected' }],
  })
  api.connectorsList.mockResolvedValue({ connectors: [{ id: 'gmail', name: 'Gmail', state: 'connected' }] })
  api.feedStatus.mockResolvedValue({ refresh_in_progress: false, prompt_enabled: true, next_edition_kind: 'morning', next_scheduled_at_ms: 0 })
  api.voiceAnnouncement.mockResolvedValue({ due: false, reason: '' })
  api.renameNode.mockResolvedValue({ ok: true })
  api.nodeAction.mockResolvedValue({ ok: true })
  api.memorySearch.mockResolvedValue({ hits: [{ chunk_id: 'c1', memory_uri: 'memory://note', text: '喜欢海边' }] })
}

async function mountPanel() {
  const wrapper = mount(MuseExtensionsPanel, { props: { agent } })
  await flushPromises()
  return wrapper
}

function button(wrapper: Awaited<ReturnType<typeof mountPanel>>, label: string) {
  const found = wrapper.findAll('button').find((item) => item.text() === label)
  if (!found) throw new Error(`button not found: ${label}`)
  return found
}

describe('MuseExtensionsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setDefaults()
  })

  it('加载并展示节点、连接器、信息流与语音公告', async () => {
    const wrapper = await mountPanel()
    expect(api.listNodes).toHaveBeenCalledWith(7)
    expect(api.connectorsList).toHaveBeenCalledWith(7)
    const text = wrapper.text()
    expect(text).toContain('主力机')
    expect(text).toContain('在线')
    expect(text).toContain('Gmail')
    expect(text).toContain('connected')
    expect(text).toContain('提示词已启用')
    expect(text).toContain('暂无待播报')
  })

  it('各区块在空数据时显示中文空态', async () => {
    api.listNodes.mockResolvedValue({ nodes: [] })
    api.connectorsList.mockResolvedValue({ connectors: [] })
    api.feedStatus.mockResolvedValue(null)
    api.voiceAnnouncement.mockResolvedValue(null)
    const wrapper = await mountPanel()
    const text = wrapper.text()
    expect(text).toContain('暂无设备节点')
    expect(text).toContain('暂无连接器')
    expect(text).toContain('暂无信息流状态')
    expect(text).toContain('暂无语音公告')
    expect(text).toContain('输入关键词搜索长期记忆')
  })

  it('加载失败时显示错误原文而不是静默吞掉', async () => {
    api.listNodes.mockRejectedValue(new Error('节点接口 500'))
    const wrapper = await mountPanel()
    expect(wrapper.text()).toContain('节点接口 500')
  })

  it('心跳直接调用 nodeAction，断开需二次确认后才带 confirm=true 调用', async () => {
    const wrapper = await mountPanel()
    await button(wrapper, '心跳').trigger('click')
    await flushPromises()
    expect(api.nodeAction).toHaveBeenCalledWith(7, 'node-1', 'heartbeat')

    api.nodeAction.mockClear()
    await button(wrapper, '断开').trigger('click')
    await flushPromises()
    expect(api.nodeAction).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('确认断开该节点？')

    await button(wrapper, '确认断开').trigger('click')
    await flushPromises()
    expect(api.nodeAction).toHaveBeenCalledWith(7, 'node-1', 'disconnect', true)
  })

  it('解绑需二次确认后才带 confirm=true 调用', async () => {
    const wrapper = await mountPanel()
    await button(wrapper, '解绑').trigger('click')
    await flushPromises()
    expect(api.nodeAction).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('确认解绑该节点？')

    await button(wrapper, '确认解绑').trigger('click')
    await flushPromises()
    expect(api.nodeAction).toHaveBeenCalledWith(7, 'node-1', 'unpair', true)
  })

  it('行内改名调用 renameNode 并刷新节点列表', async () => {
    const wrapper = await mountPanel()
    await button(wrapper, '改名').trigger('click')
    const input = wrapper.find('input[aria-label="节点名称"]')
    expect((input.element as HTMLInputElement).value).toBe('主力机')
    await input.setValue('新名字')
    await button(wrapper, '保存').trigger('click')
    await flushPromises()
    expect(api.renameNode).toHaveBeenCalledWith(7, 'node-1', '新名字')
    expect(api.listNodes).toHaveBeenCalledTimes(2)
  })

  it('记忆搜索展示结果，空查询提示输入', async () => {
    const wrapper = await mountPanel()
    await button(wrapper, '搜索').trigger('click')
    await flushPromises()
    expect(api.memorySearch).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('请输入记忆搜索关键词')

    await wrapper.find('input[aria-label="记忆搜索关键词"]').setValue('旅行')
    await button(wrapper, '搜索').trigger('click')
    await flushPromises()
    expect(api.memorySearch).toHaveBeenCalledWith(7, '旅行')
    expect(wrapper.text()).toContain('喜欢海边')
    expect(wrapper.text()).toContain('memory://note')
  })

  it('切换 agent 后重新拉取', async () => {
    const wrapper = await mountPanel()
    await wrapper.setProps({ agent: { id: 8 } as unknown as AgentOut })
    await flushPromises()
    expect(api.listNodes).toHaveBeenLastCalledWith(8)
    expect(api.connectorsList).toHaveBeenLastCalledWith(8)
  })
})
