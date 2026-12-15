import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import FleetControlDrawer from '@/components/agents/FleetControlDrawer.vue'
import FleetModelTab from '@/components/agents/FleetModelTab.vue'
import FirewallRulesPane from '@/components/agents/FirewallRulesPane.vue'

const overview = vi.fn()
const firewallOverview = vi.fn()
const updateNetworkRules = vi.fn()

vi.mock('@/api/fleetControl', () => ({
  fleetControlApi: { overview: (...args: unknown[]) => overview(...args) },
  downloadSpaceHtml: vi.fn(),
}))
vi.mock('@/api/fleetControlExt', () => ({ fleetControlExtApi: {} }))
vi.mock('@/api/firewallNative', () => ({
  firewallNativeApi: {
    overview: (...args: unknown[]) => firewallOverview(...args),
    updateNetworkRules: (...args: unknown[]) => updateNetworkRules(...args),
    allowHub: vi.fn(),
    updateProtocolMode: vi.fn(),
  },
}))

const agent = (id: number) => ({
  id, handle: `agent-${id}`, display_name: `Agent ${id}`, transport: 'muse_direct', has_muse_cookie: true,
}) as never

const drawerStubs = {
  FleetModelTab: true, FleetReasoningCard: true, FleetSecurityTab: true, FleetConnectorsTab: true,
  FleetCustomConnectorsPane: true, FleetNativeTabPane: true, AgentDeviceVoicePane: true, ArtifactsTabPane: true,
}

function makeOverview(id: number, skillsError: string | null = null) {
  return {
    agent_id: id,
    handle: `agent-${id}`,
    display_name: `Agent ${id}`,
    ok: true,
    model: { data: { selected: 'model-a', display_name: 'model-a', default: '', available: [] }, error: null },
    skills: { data: [], error: skillsError },
    connectors: { data: [], error: null },
    egress: { data: { permissions: {}, history: [], errors: {} }, error: null },
    spaces: { data: [], error: null },
    device: { data: null, error: null },
    voice: { data: null, error: null },
  } as never
}

describe('FleetModelTab 表单脏态', () => {
  it('出现待保存条，点还原把 pending 退回已生效值', async () => {
    const wrapper = mount(FleetModelTab, {
      props: { model: { selected: 'model-a', display_name: 'A', default: '', available: [] } as never, pending: 'model-b', busy: '' },
    })
    expect(wrapper.text()).toContain('待保存（尚未生效）')
    const revert = wrapper.findAll('button').find((button) => button.text().trim() === '还原')
    await revert!.trigger('click')
    expect(wrapper.emitted('update:pending')?.[0]).toEqual(['model-a'])
  })
})

describe('FirewallRulesPane 非法输入拦截', () => {
  beforeEach(() => {
    firewallOverview.mockReset()
    updateNetworkRules.mockReset()
    firewallOverview.mockResolvedValue({ network_rules: [], protocols: [], inventory: { data: null, error: '' } })
  })

  it('非法主机与越界端口只弹 toast，不提交网络规则', async () => {
    const wrapper = mount(FirewallRulesPane, {
      props: { agentId: 1 },
      global: { stubs: { FirewallProtocolSection: true, FirewallInventorySection: true } },
    })
    await flushPromises()
    await wrapper.get('[aria-label="白名单主机"]').setValue('http://bad host/path')
    const add = wrapper.findAll('button').find((button) => button.text().includes('添加'))
    await add!.trigger('click')
    expect(updateNetworkRules).not.toHaveBeenCalled()
    const toasts = wrapper.emitted('toast') as Array<[{ text: string; tone: string }]> | undefined
    expect(toasts?.[0][0].tone).toBe('error')
    expect(toasts?.[0][0].text).toContain('格式不正确')

    await wrapper.get('[aria-label="白名单主机"]').setValue('api.example.com')
    await wrapper.get('[aria-label="白名单端口"]').setValue('70000')
    await add!.trigger('click')
    expect(updateNetworkRules).not.toHaveBeenCalled()
    expect((wrapper.emitted('toast') as Array<[{ text: string }]>)[1][0].text).toContain('1-65535')
  })
})

describe('FleetControlDrawer 局部子分区失败隔离', () => {
  beforeEach(() => { overview.mockReset() })

  it('技能分区失败只在所属分区提示，可单独重试且不影响其他分区', async () => {
    overview.mockResolvedValueOnce(makeOverview(1, '技能读取超时'))
    const wrapper = mount(FleetControlDrawer, {
      props: { open: false, agents: [agent(1)] },
      global: { stubs: drawerStubs },
    })
    await wrapper.setProps({ open: true })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.tab = 'skills'
    await nextTick()
    expect(wrapper.text()).toContain('技能读取超时')
    expect(wrapper.text()).toContain('单独重试')
    expect(wrapper.text()).toContain('异常：技能')

    overview.mockResolvedValueOnce(makeOverview(1))
    const retry = wrapper.findAll('button').find((button) => button.text().includes('单独重试'))
    await retry!.trigger('click')
    await flushPromises()
    expect(overview).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).not.toContain('技能读取超时')
    expect(wrapper.text()).not.toContain('异常：')

    vm.tab = 'model'
    await nextTick()
    expect(wrapper.findAll('section').length).toBeGreaterThan(0)
    expect(wrapper.text()).not.toContain('技能读取超时')
  })
})
