import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import GoalSuggestionsPane from '@/components/tasks/GoalSuggestionsPane.vue'

const goal = vi.fn()
const goalActions = vi.fn()
const decideSuggestion = vi.fn()
const updateGoal = vi.fn()

vi.mock('@/api/spacesIdeas', () => ({
  spacesIdeasApi: {
    goal: (...args: unknown[]) => goal(...args),
    goalActions: (...args: unknown[]) => goalActions(...args),
    decideSuggestion: (...args: unknown[]) => decideSuggestion(...args),
    updateGoal: (...args: unknown[]) => updateGoal(...args),
  },
}))

const snapshot = {
  agent_id: 1,
  id: 'g1',
  goal: {
    title: '提升交付质量',
    paused: false,
    suggestions: [
      { id: 's1', text: '每次提交前运行测试', created_at: '2026-12-01', confidence: 0.8 },
    ],
  },
}

function mountPane() {
  return mount(GoalSuggestionsPane, { props: { agentId: 1, goalId: 'g1' } })
}

describe('GoalSuggestionsPane 乐观反馈与失败回滚', () => {
  beforeEach(() => {
    goal.mockReset()
    goalActions.mockReset()
    decideSuggestion.mockReset()
    goal.mockResolvedValue(snapshot)
    goalActions.mockResolvedValue({ agent_id: 1, goal_id: 'g1', items: [] })
  })

  it('建议卡片可展开详情', async () => {
    const wrapper = mountPane()
    await flushPromises()
    expect(wrapper.text()).toContain('每次提交前运行测试')

    await wrapper.find('button[aria-label="展开建议详情"]').trigger('click')
    expect(wrapper.text()).toContain('confidence')
    expect(wrapper.text()).toContain('0.8')
  })

  it('采纳立即乐观隐藏，接口失败后恢复建议并提示', async () => {
    let reject!: (reason?: unknown) => void
    decideSuggestion.mockImplementation(
      () => new Promise((_resolve, rej) => { reject = rej }),
    )
    const wrapper = mountPane()
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text().includes('采纳'))!.trigger('click')
    await nextTick()
    expect(wrapper.text()).not.toContain('每次提交前运行测试')
    expect(wrapper.emitted('toast')?.[0]?.[0]).toMatchObject({ tone: 'info' })

    reject(new Error('网络异常'))
    await flushPromises()
    expect(wrapper.text()).toContain('每次提交前运行测试')
    expect(wrapper.emitted('toast')?.slice(-1)[0]?.[0]).toMatchObject({ tone: 'error' })
  })
})
