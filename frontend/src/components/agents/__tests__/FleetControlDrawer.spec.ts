import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import FleetControlDrawer from '@/components/agents/FleetControlDrawer.vue'
import FleetSecurityAdvancedPane from '@/components/agents/FleetSecurityAdvancedPane.vue'
import AvatarIdentityCard from '@/components/agents/AvatarIdentityCard.vue'
import { ApiError } from '@/api/client'
import { describeFleetLoadFailure } from '@/components/agents/fleetError'

const overview = vi.fn()
const securityAdvanced = vi.fn()
const updatePermissionDefaults = vi.fn()
const updateHitlMode = vi.fn()
const speakTextMock = vi.fn()

vi.mock('@/api/fleetControl', () => ({
  fleetControlApi: { overview: (...args: unknown[]) => overview(...args) },
  downloadSpaceHtml: vi.fn(),
}))
vi.mock('@/api/fleetControlExt', () => ({
  fleetControlExtApi: {
    securityAdvanced: (...args: unknown[]) => securityAdvanced(...args),
    updatePermissionDefaults: (...args: unknown[]) => updatePermissionDefaults(...args),
    updateHitlMode: (...args: unknown[]) => updateHitlMode(...args),
    revokePermission: vi.fn(),
    deleteCredential: vi.fn(),
  },
}))
vi.mock('@/api/voiceAvatarDiag', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/voiceAvatarDiag')>()
  return { ...actual, speakText: (...args: unknown[]) => speakTextMock(...args) }
})

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((res) => { resolve = res })
  return { promise, resolve }
}

const agent = (id: number) => ({
  id, handle: `agent-${id}`, display_name: `Agent ${id}`, transport: 'muse_direct', has_muse_cookie: true,
}) as never

function makeOverview(id: number, egress?: Record<string, unknown>) {
  return {
    agent_id: id,
    handle: `agent-${id}`,
    display_name: `Agent ${id}`,
    ok: true,
    model: { data: { selected: `model-${id}`, display_name: `model-${id}`, default: '', available: [] }, error: null },
    skills: { data: [], error: null },
    connectors: { data: [], error: null },
    egress: { data: egress ?? { permissions: {}, history: [], errors: {} }, error: null },
    spaces: { data: [], error: null },
    device: { data: null, error: null },
    voice: { data: null, error: null },
  } as never
}

async function openDrawer(wrapper: ReturnType<typeof mount>) {
  await wrapper.setProps({ open: true })
  await flushPromises()
}

describe('FleetControlDrawer 异步与切换', () => {
  beforeEach(() => {
    overview.mockReset()
  })

  it('首次打开只请求一次总览', async () => {
    const pending = deferred<ReturnType<typeof makeOverview>>()
    overview.mockReturnValue(pending.promise)
    const wrapper = mount(FleetControlDrawer, {
      props: { open: false, agents: [agent(1), agent(2)] },
      global: { stubs: { FleetModelTab: true, FleetReasoningCard: true, FleetSecurityTab: true, FleetCustomConnectorsPane: true, FleetNativeTabPane: true, AgentDeviceVoicePane: true } },
    })
    await openDrawer(wrapper)
    expect(overview).toHaveBeenCalledTimes(1)
    expect(overview).toHaveBeenCalledWith(1)
    pending.resolve(makeOverview(1))
    await flushPromises()
    expect(wrapper.text()).toContain('全军团统一总控')
  })

  it('切换 Agent 后前一个 Agent 的迟到响应不得回填或提前结束 loading', async () => {
    const first = deferred<ReturnType<typeof makeOverview>>()
    const second = deferred<ReturnType<typeof makeOverview>>()
    overview.mockImplementation((id: number) => (id === 1 ? first.promise : second.promise))
    const wrapper = mount(FleetControlDrawer, {
      props: { open: false, agents: [agent(1), agent(2)] },
      global: { stubs: { FleetModelTab: true, FleetReasoningCard: true, FleetSecurityTab: true, FleetCustomConnectorsPane: true, FleetNativeTabPane: true, AgentDeviceVoicePane: true } },
    })
    await openDrawer(wrapper)
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.selectedId = 2
    await nextTick()
    await flushPromises()
    expect(overview).toHaveBeenLastCalledWith(2)
    expect(vm.loading).toBe(true)

    first.resolve(makeOverview(1))
    await flushPromises()
    expect(vm.overview).toBe(null)
    expect(vm.loading).toBe(true)

    second.resolve(makeOverview(2))
    await flushPromises()
    expect(vm.overview.agent_id).toBe(2)
    expect(vm.loading).toBe(false)
  })

  it('切换 Agent 立即清掉旧 Agent 的待保存输入与状态', async () => {
    const first = deferred<ReturnType<typeof makeOverview>>()
    overview.mockImplementation((id: number) => (id === 1 ? first.promise : new Promise(() => {})))
    const wrapper = mount(FleetControlDrawer, {
      props: { open: false, agents: [agent(1), agent(2)] },
      global: { stubs: { FleetModelTab: true, FleetReasoningCard: true, FleetSecurityTab: true, FleetCustomConnectorsPane: true, FleetNativeTabPane: true, AgentDeviceVoicePane: true } },
    })
    await openDrawer(wrapper)
    const vm = wrapper.vm as unknown as Record<string, any>
    first.resolve(makeOverview(1))
    await flushPromises()
    vm.modelInput = 'unsaved-model'
    vm.connectorQuery = 'x'
    vm.loadError = 'stale error'
    vm.busy = 'model'

    vm.selectedId = 2
    await nextTick()
    expect(vm.modelInput).toBe('')
    expect(vm.connectorQuery).toBe('')
    expect(vm.loadError).toBe('')
    expect(vm.busy).toBe('')
    expect(vm.overview).toBe(null)
  })

  it('安全审计 Tab 按摘要渲染，不把未知大对象 JSON 进 DOM', async () => {
    const big = 'RAW_PERMISSION_SENTINEL_' + 'x'.repeat(5000)
    const history = Array.from({ length: 40 }, (_, index) => ({
      time: '2026-01-01 00:00', action: 'connect', target: `host-${index}.example`, decision: index % 2 ? '拒绝' : '已允许', note: '短说明',
    }))
    overview.mockResolvedValue(makeOverview(1, {
      permissions: { summary: { allow_all: true, rule_count: 2 }, raw: big },
      history, history_total: 40, errors: {},
    }))
    const wrapper = mount(FleetControlDrawer, {
      props: { open: false, agents: [agent(1)] },
      global: { stubs: { FleetSecurityAdvancedPane: true, FleetModelTab: true, FleetReasoningCard: true } },
    })
    await openDrawer(wrapper)
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.tab = 'security'
    await nextTick()
    await vi.waitFor(() => expect(wrapper.text()).toContain('审批历史'))
    const text = wrapper.text()
    expect(text).not.toContain('RAW_PERMISSION_SENTINEL')
    expect(text).not.toContain('{"summary"')
    expect(text).toContain('审批历史')
    expect(text).toContain('共 40 条')
    expect(text).toContain('仅显示最近 20 条')
    expect(wrapper.findAll('li').length).toBe(5)
    await wrapper.get('button[aria-expanded]').trigger('click')
    expect(wrapper.findAll('li').length).toBe(20)
  })
})

describe('describeFleetLoadFailure 失败原因区分', () => {
  it('区分未登录、无权限、未配置与网络错误', () => {
    expect(describeFleetLoadFailure(new ApiError('x', 401))).toContain('重新登录')
    expect(describeFleetLoadFailure(new ApiError('x', 403))).toContain('没有总控权限')
    expect(describeFleetLoadFailure(new ApiError('总控未配置', 500))).toContain('未配置')
    expect(describeFleetLoadFailure(new TypeError('Failed to fetch'))).toContain('无法连接')
  })
})

describe('FleetSecurityAdvancedPane 与 AvatarIdentityCard 边界保护', () => {
  beforeEach(() => {
    securityAdvanced.mockReset()
    updatePermissionDefaults.mockReset()
    updateHitlMode.mockReset()
    speakTextMock.mockReset()
  })

  it('保存默认权限与 HITL 期间切换 Agent，不向新 Agent 写入 HITL', async () => {
    const firstSave = deferred<void>()
    securityAdvanced.mockResolvedValue({
      permissions: {
        data: { connector_default: 'ask', network_default: 'ask', hitl_mode: 'balanced', policies: ['allow', 'ask', 'deny'], hitl_modes: ['strict', 'balanced'] },
        error: null,
      },
      active_permissions: { data: [], error: null },
      credentials: { data: [], error: null },
    })
    updatePermissionDefaults.mockReturnValue(firstSave.promise)
    updateHitlMode.mockResolvedValue(undefined)

    const wrapper = mount(FleetSecurityAdvancedPane, { props: { agentId: 1 } })
    await flushPromises()
    const selects = wrapper.findAll('select')
    await selects[0].setValue('allow')
    await selects[2].setValue('strict')
    await wrapper.find('[data-testid="save-defaults"]').trigger('click')
    expect(updatePermissionDefaults).toHaveBeenCalledWith(1, { connector_default: 'allow' })

    await wrapper.setProps({ agentId: 2 })
    firstSave.resolve()
    await flushPromises()
    expect(updateHitlMode).not.toHaveBeenCalled()
  })

  it('AvatarIdentityCard 朗读中可再次点击停止，且切换 Agent 自动中止', async () => {
    const pending = deferred<Blob>()
    let capturedSignal: AbortSignal | undefined
    speakTextMock.mockImplementation((_id: number, _text: string, _voice: unknown, signal?: AbortSignal) => {
      capturedSignal = signal
      return pending.promise
    })
    const wrapper = mount(AvatarIdentityCard, {
      props: {
        agentId: 1,
        identity: { name: '小梦', tagline: '助手', description: '简介', updated_ms: null },
        avatar: { revision: 1, display_id: '', active_id: '', features: [], assets: [], updated_ms: null },
      },
    })
    const btn = wrapper.get('button')
    await btn.trigger('click')
    await flushPromises()
    expect(btn.attributes('disabled')).toBeUndefined()
    expect(btn.text()).toContain('停止朗读')

    await btn.trigger('click')
    expect(capturedSignal?.aborted).toBe(true)
    expect(btn.text()).toContain('朗读简介')

    await btn.trigger('click')
    await flushPromises()
    await wrapper.setProps({ agentId: 2 })
    expect(capturedSignal?.aborted).toBe(true)
  })
})
