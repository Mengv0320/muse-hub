import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import FleetMailboxStatePanel from '@/components/agents/FleetMailboxStatePanel.vue'

const checkHandle = vi.fn()
const provisionMailbox = vi.fn()

vi.mock('@/api/fleetControl', () => ({
  fleetControlApi: {
    checkHandle: (...args: unknown[]) => checkHandle(...args),
    provisionMailbox: (...args: unknown[]) => provisionMailbox(...args),
  },
}))

type Row = {
  agent_id: number; handle: string; display_name: string; address: string | null
  threads: never[]; error: string | null; mail_state: string; mail_hint: string | null
}
function makeRow(overrides: Partial<Row> = {}): Row {
  return {
    agent_id: 1,
    handle: 'agent1',
    display_name: 'Agent One',
    address: null,
    threads: [],
    error: null,
    mail_state: 'creatable',
    mail_hint: null,
    ...overrides,
  }
}

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej })
  return { promise, resolve, reject }
}

async function flush(): Promise<void> {
  await Promise.resolve()
  await Promise.resolve()
  await Promise.resolve()
  await nextTick()
}

function lastToast(wrapper: VueWrapper) {
  const events = wrapper.emitted('toast')
  return events?.[events.length - 1]?.[0] as { text: string; tone: string } | undefined
}

describe('邮箱前缀异步与状态分支', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    checkHandle.mockReset()
    provisionMailbox.mockReset()
  })
  afterEach(() => vi.useRealTimers())

  it('输入 A→B 且 B 先返回时，A 的旧成功不污染新提示', async () => {
    const first = deferred<{ handle: string; available: boolean; reason: string }>()
    const second = deferred<{ handle: string; available: boolean; reason: string }>()
    checkHandle.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const wrapper = mount(FleetMailboxStatePanel, { props: { row: makeRow() as never } })
    const input = wrapper.find('input')
    await input.setValue('aaa')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    expect(checkHandle).toHaveBeenLastCalledWith(1, 'aaa')

    await input.setValue('bbb')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    expect(checkHandle).toHaveBeenLastCalledWith(1, 'bbb')

    second.resolve({ handle: 'bbb', available: true, reason: '该前缀可用' })
    await flush()
    expect(wrapper.text()).toContain('该前缀可用')

    first.resolve({ handle: 'aaa', available: false, reason: '该前缀已被占用' })
    await flush()
    expect(wrapper.text()).toContain('该前缀可用')
    expect(wrapper.text()).not.toContain('该前缀已被占用')
  })

  it('B 成功后 A 的旧失败不得显示，也不得结束新检查的 loading', async () => {
    const first = deferred<{ handle: string; available: boolean; reason: string }>()
    const second = deferred<{ handle: string; available: boolean; reason: string }>()
    checkHandle.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const wrapper = mount(FleetMailboxStatePanel, { props: { row: makeRow() as never } })
    const input = wrapper.find('input')
    await input.setValue('aaa')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    await input.setValue('bbb')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)

    second.resolve({ handle: 'bbb', available: true, reason: '该前缀可用' })
    await flush()
    first.reject(new ApiError('前缀检查失败', 500))
    await flush()
    expect(wrapper.text()).toContain('该前缀可用')
    expect(wrapper.text()).not.toContain('前缀检查失败')
  })

  it('换账号但前缀相同：旧请求不写入，新账号重新检查并显示自己的结果', async () => {
    const first = deferred<{ handle: string; available: boolean; reason: string }>()
    const second = deferred<{ handle: string; available: boolean; reason: string }>()
    checkHandle.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const wrapper = mount(FleetMailboxStatePanel, { props: { row: makeRow() as never } })
    const input = wrapper.find('input')
    await input.setValue('shared')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    expect(checkHandle).toHaveBeenLastCalledWith(1, 'shared')

    await wrapper.setProps({ row: makeRow({ agent_id: 2, handle: 'shared' }) as never })
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    expect(checkHandle).toHaveBeenLastCalledWith(2, 'shared')

    first.resolve({ handle: 'shared', available: true, reason: '该前缀可用' })
    await flush()
    expect(wrapper.text()).not.toContain('该前缀可用')

    second.resolve({ handle: 'shared', available: false, reason: '该前缀已被占用' })
    await flush()
    expect(wrapper.text()).toContain('该前缀已被占用')
  })

  it('开通响应只有建议地址时只提示已提交，不当作已建箱', async () => {
    provisionMailbox.mockResolvedValue({ handle: 'suggested', email_address: '' })
    const wrapper = mount(FleetMailboxStatePanel, { props: { row: makeRow({ address: 'suggested@muse.ai' }) as never } })
    await wrapper.find('button').trigger('click')
    await flush()
    expect(wrapper.emitted('refresh')).toHaveLength(1)
    expect(lastToast(wrapper)?.text).toBe('已提交开通请求，正在刷新邮箱状态')
    expect(wrapper.text()).not.toContain('已开通 Muse Mail')
  })

  it('开通失败保留已编辑前缀并显示错误', async () => {
    provisionMailbox.mockRejectedValue(new ApiError('该前缀已被占用', 409))
    const wrapper = mount(FleetMailboxStatePanel, { props: { row: makeRow() as never } })
    const input = wrapper.find('input')
    await input.setValue('keepme')
    await nextTick()
    await vi.advanceTimersByTimeAsync(450)
    await wrapper.find('button').trigger('click')
    await flush()
    expect((input.element as HTMLInputElement).value).toBe('keepme')
    expect(wrapper.text()).toContain('该前缀已被占用')
    expect(lastToast(wrapper)).toEqual({ text: '该前缀已被占用', tone: 'error' })
  })

  it.each([
    ['unavailable', '该账号未由 Meta 开放 Muse Mail，无法在此开通', '该账号未开放 Muse Mail'],
    ['unknown', '邮箱状态读取失败', '邮箱状态读取失败'],
  ])('%s 状态显示对应说明且不提供开通按钮', async (state, hint, expected) => {
    const wrapper = mount(FleetMailboxStatePanel, {
      props: { row: makeRow({ mail_state: state, mail_hint: hint, error: state === 'unknown' ? hint : null }) as never },
    })
    expect(wrapper.text()).toContain(expected)
    expect(wrapper.find('input').exists()).toBe(false)
  })

  it('creatable 即使带建议地址也只显示开通表单', () => {
    const wrapper = mount(FleetMailboxStatePanel, {
      props: { row: makeRow({ mail_state: 'creatable', address: 'suggested@muse.ai' }) as never },
    })
    expect(wrapper.text()).toContain('该账号可开通 Muse Mail')
    expect((wrapper.find('input').element as HTMLInputElement).value).toBe('suggested')
    expect(wrapper.text()).not.toContain('已开通')
  })
})
