import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ApprovalEditModal from '@/components/tasks/ApprovalEditModal.vue'

const editableApproval = vi.fn()
const editAndDecide = vi.fn()

vi.mock('@/api/firewallNative', () => ({
  firewallNativeApi: {
    editableApproval: (...args: unknown[]) => editableApproval(...args),
    editAndDecide: (...args: unknown[]) => editAndDecide(...args),
  },
}))

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((res) => { resolve = res })
  return { promise, resolve }
}

const message = (approvalId: string) => ({
  approval_id: approvalId,
  subject: `主题 ${approvalId}`,
  body: '正文',
  recipients: ['a@example.com'],
  editable: true,
})

describe('ApprovalEditModal 保存阶段竞态', () => {
  beforeEach(() => {
    editableApproval.mockReset()
    editAndDecide.mockReset()
    editableApproval.mockImplementation((agentId: number, approvalId: string) =>
      Promise.resolve(message(approvalId)),
    )
  })

  it('保存 A 期间切到 B，A 的返回不关闭 B 也不发 saved', async () => {
    const pending = deferred<{ approved: boolean; saved: boolean }>()
    editAndDecide.mockReturnValue(pending.promise)
    const wrapper = mount(ApprovalEditModal, { props: { agentId: 1, approvalId: 'A', open: true } })
    await flushPromises()

    const saving = (wrapper.vm as unknown as { save: (approve: boolean) => Promise<void> }).save(true)
    await flushPromises()
    await wrapper.setProps({ agentId: 2, approvalId: 'B' })
    await flushPromises()

    pending.resolve({ approved: true, saved: true })
    await saving
    await flushPromises()

    expect(wrapper.emitted('saved')).toBeFalsy()
    expect(wrapper.emitted('close')).toBeFalsy()
  })

  it('审批已被处理时提示并通知刷新，不伪装成保存成功', async () => {
    editAndDecide.mockResolvedValue({
      already_resolved: true,
      saved: false,
      approved: false,
      decision_error: '',
      detail: '该审批已处理',
    })
    const wrapper = mount(ApprovalEditModal, { props: { agentId: 3, approvalId: 'C', open: true } })
    await flushPromises()

    const vm = wrapper.vm as unknown as { save: (approve: boolean) => Promise<void> }
    await vm.save(true)
    await flushPromises()

    const saved = wrapper.emitted('saved')
    expect(saved?.[0]?.[0]).toMatchObject({ approved: false, saved: false, agentId: 3, approvalId: 'C' })
    expect(wrapper.emitted('close')).toBeTruthy()
  })
})
