import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SoulProposalList from '@/components/tasks/SoulProposalList.vue'

const list = vi.fn()
const review = vi.fn()
vi.mock('@/api/soulProposals', () => ({
  soulProposalApi: {
    list: (...args: unknown[]) => list(...args),
    review: (...args: unknown[]) => review(...args),
  },
}))

const proposal = {
  id: 1,
  agent_id: 9,
  channel_id: null,
  target_file: 'SOUL.md' as const,
  title: '增强严谨性',
  reason: '近三次任务出现跳步',
  proposed_content: '新规则',
  diff_preview: '@@ -1,2 +1,2 @@\n-旧规则：先做后想\n+新规则：先想后做\n 保持不变',
  status: 'pending' as const,
  reviewed_by: null,
  review_note: '',
  created_at: '2026-12-14T00:00:00Z',
  reviewed_at: null,
  agent_handle: 'muse',
  agent_name: 'Muse',
}

describe('SoulProposalList diff 与审批回滚', () => {
  beforeEach(() => {
    list.mockReset()
    review.mockReset()
    list.mockResolvedValue([proposal])
  })

  it('默认折叠，展开后以 diff 行呈现增删内容', async () => {
    const wrapper = mount(SoulProposalList)
    await flushPromises()
    expect(wrapper.text()).not.toContain('新规则：先想后做')

    await wrapper.find('button[aria-label="展开变更对比"]').trigger('click')
    expect(wrapper.text()).toContain('新规则：先想后做')
    expect(wrapper.findAll('.diff-add').length).toBeGreaterThan(0)
    expect(wrapper.findAll('.diff-del').length).toBeGreaterThan(0)
  })

  it('批准必须二次确认，确认前不调用接口', async () => {
    review.mockResolvedValue({ ...proposal, status: 'approved' })
    const wrapper = mount(SoulProposalList)
    await flushPromises()

    const approve = wrapper.findAll('button').find((b) => b.text().includes('批准并写入 VM'))
    await approve!.trigger('click')
    expect(review).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('确认批准并写入 VM「增强严谨性」？')

    const confirm = wrapper.findAll('button').find((b) => b.text().trim() === '确认')
    await confirm!.trigger('click')
    await flushPromises()
    expect(review).toHaveBeenCalledWith(1, { action: 'approve', note: '' })
  })

  it('审批失败后恢复可操作状态并提示原因', async () => {
    review.mockRejectedValueOnce(new Error('VM 写入失败'))
    const wrapper = mount(SoulProposalList)
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text().includes('批准并写入 VM'))!.trigger('click')
    await wrapper.findAll('button').find((b) => b.text().trim() === '确认')!.trigger('click')
    await flushPromises()

    expect(wrapper.emitted('toast')?.slice(-1)[0]?.[0]).toMatchObject({ tone: 'error' })
    expect(wrapper.text()).toContain('批准并写入 VM')
    expect(wrapper.find('button:disabled').exists()).toBe(false)
  })
})
