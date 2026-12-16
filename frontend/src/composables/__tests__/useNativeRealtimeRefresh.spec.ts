import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { mount } from '@vue/test-utils'
import {
  __resetRealtimeRegistry,
  useNativeRealtimeRefresh,
  type RefreshTopic,
} from '@/composables/useNativeRealtimeRefresh'

type Options = { topics: RefreshTopic[]; onEvent: (event: { topic: string }) => void }
const openAgentRealtimeStream = vi.fn()

vi.mock('@/api/realtimeSessions', () => ({
  openAgentRealtimeStream: (...args: unknown[]) => openAgentRealtimeStream(...args),
}))

function handle() {
  return { close: vi.fn(), isClosed: () => false }
}

function makeHarness(topics: RefreshTopic[], handler: () => void, agentId = ref<number | null>(1)) {
  return defineComponent({
    setup() {
      useNativeRealtimeRefresh(agentId, handler, topics)
      return () => h('div')
    },
  })
}

function optionsAt(index: number): Options {
  return openAgentRealtimeStream.mock.calls[index][1] as Options
}

describe('useNativeRealtimeRefresh 订阅记账', () => {
  beforeEach(() => {
    openAgentRealtimeStream.mockReset()
    openAgentRealtimeStream.mockImplementation(() => handle())
    __resetRealtimeRegistry()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    __resetRealtimeRegistry()
  })

  it('同一 Agent 的多个主题只开一条连接', () => {
    const Harness = makeHarness(['activity', 'tasks', 'fs'], () => undefined)
    mount(Harness)
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(1)
    expect(optionsAt(0).topics).toEqual(['activity', 'tasks', 'fs'])
  })

  it('重复订阅复用连接，最后一个订阅者释放才关闭', () => {
    const first = mount(makeHarness(['tasks'], () => undefined))
    const second = mount(makeHarness(['tasks'], () => undefined))
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(1)

    first.unmount()
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(1)
    const created = openAgentRealtimeStream.mock.results[0].value as { close: () => void }
    expect(created.close).not.toHaveBeenCalled()

    second.unmount()
    expect(created.close).toHaveBeenCalledTimes(1)
  })

  it('Agent A 与 B 的连接、事件和定时器互不干扰', () => {
    const handlerA = vi.fn()
    const handlerB = vi.fn()
    mount(makeHarness(['activity'], handlerA, ref<number | null>(1)))
    mount(makeHarness(['activity'], handlerB, ref<number | null>(2)))
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(2)

    optionsAt(0).onEvent({ topic: 'activity' })
    vi.advanceTimersByTime(600)
    expect(handlerA).toHaveBeenCalledTimes(1)
    expect(handlerB).not.toHaveBeenCalled()

    optionsAt(1).onEvent({ topic: 'activity' })
    vi.advanceTimersByTime(600)
    expect(handlerB).toHaveBeenCalledTimes(1)
  })

  it('空 Agent 不建立连接也不关闭其他有效订阅', () => {
    const created = handle()
    openAgentRealtimeStream.mockReturnValue(created)
    const owner = mount(makeHarness(['fs'], () => undefined, ref<number | null>(1)))
    const idle = mount(makeHarness(['fs'], () => undefined, ref<number | null>(null)))
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(1)

    idle.unmount()
    expect(created.close).not.toHaveBeenCalled()
    owner.unmount()
    expect(created.close).toHaveBeenCalledTimes(1)
  })

  it('主题集合变化时重开连接并携带当前活跃主题', () => {
    const agent = ref<number | null>(1)
    const activityOnly = mount(makeHarness(['activity'], () => undefined, agent))
    const tasksOnly = mount(makeHarness(['tasks'], () => undefined, agent))
    expect(openAgentRealtimeStream).toHaveBeenCalledTimes(2)
    expect(optionsAt(1).topics).toEqual(['activity', 'tasks'])

    const first = openAgentRealtimeStream.mock.results[0].value as { close: () => void }
    expect(first.close).toHaveBeenCalledTimes(1)
    activityOnly.unmount()
    tasksOnly.unmount()
  })
})
