import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import SubagentsStatusPane from '@/components/agents/SubagentsStatusPane.vue'
import { fetchSubagents } from '@/api/subagentsBrowser'
import type { SubagentPayload } from '@/api/subagentsBrowser'

vi.mock('@/api/subagentsBrowser', () => ({ fetchSubagents: vi.fn() }))

const mockFetch = vi.mocked(fetchSubagents)

function makePayload(overrides: Partial<SubagentPayload> = {}): SubagentPayload {
  return {
    active: [
      { agent_id: 'agent-active-0001', status: 'running', depth: 1, created_at: 1760000000, prompt: '调研缓存' },
    ],
    active_count: 1,
    limit: 20,
    recent: [{ agent_id: 'agent-done-0002', status: 'completed', final_response: '完成' }],
    recent_count: 1,
    scope: 'descendants',
    unsupported: false,
    ...overrides,
  }
}

async function mountPane(payload = makePayload()) {
  mockFetch.mockResolvedValue(payload)
  const wrapper = mount(SubagentsStatusPane, { props: { agentId: 1 } })
  await flushPromises()
  return wrapper
}

describe('SubagentsStatusPane', () => {
  beforeEach(() => mockFetch.mockReset())

  it('渲染活跃与最近子代理摘要', async () => {
    const wrapper = await mountPane()
    expect(mockFetch).toHaveBeenCalledWith(1)
    const text = wrapper.text()
    expect(text).toContain('子代理')
    expect(text).toContain('活跃 1 个，最近 1 个')
    expect(text).toContain('运行中')
    expect(text).toContain('完成')
  })

  it('空列表显示单行空态', async () => {
    const wrapper = await mountPane(makePayload({ active: [], recent: [], active_count: 0, recent_count: 0 }))
    expect(wrapper.text()).toContain('暂无子代理活动。')
  })

  it('404 降级时显示 unsupported 文案', async () => {
    const wrapper = await mountPane(makePayload({ active: [], recent: [], active_count: 0, recent_count: 0, unsupported: true }))
    expect(wrapper.text()).toContain('subagents.list（404）')
    expect(wrapper.text()).not.toContain('暂无子代理活动。')
  })

  it('请求失败显示错误原文', async () => {
    mockFetch.mockImplementationOnce(() => Promise.reject(new Error('Muse 登录已失效，请在 Agent 设置里更新 Cookie')))
    const wrapper = mount(SubagentsStatusPane, { props: { agentId: 1 } })
    await flushPromises()
    expect(wrapper.text()).toContain('Muse 登录已失效')
  })

  it('agentId 变化会重新拉取', async () => {
    const wrapper = await mountPane()
    mockFetch.mockResolvedValue(makePayload())
    await wrapper.setProps({ agentId: 2 })
    await flushPromises()
    expect(mockFetch).toHaveBeenLastCalledWith(2)
  })

  it('切换 agentId 时先清空旧子代理列表，新请求返回前不显示旧数据', async () => {
    const wrapper = await mountPane()
    expect(wrapper.text()).toContain('活跃 1 个，最近 1 个')
    mockFetch.mockImplementationOnce(() => new Promise(() => {}))
    await wrapper.setProps({ agentId: 2 })
    await flushPromises()
    expect(wrapper.text()).not.toContain('活跃 1 个，最近 1 个')
    expect(wrapper.text()).not.toContain('agent-…')
    expect(wrapper.text()).toContain('正在读取子代理状态')
  })
})
