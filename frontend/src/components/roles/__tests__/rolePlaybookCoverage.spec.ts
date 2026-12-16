import { describe, expect, it } from 'vitest'
import {
  agentCanTakeStep,
  agentRoleTags,
  normalizeRoleTag,
  playbookCoverage,
  stepCandidateCount,
} from '../rolePlaybookCoverage'

const agent = (role: string, capabilities: string[] = []) => ({ role, capabilities })
const step = (tags: string[]) => ({ title: '步骤', required_tags: tags })

describe('角色卡 × 剧本覆盖', () => {
  it('角色标识与能力标签按 dispatch 同款规则归一化', () => {
    expect(normalizeRoleTag('Data  Analysis!!')).toBe('data-analysis')
    expect(agentRoleTags(agent('developer', ['代码 审查']))).toEqual(['developer', '代码-审查'])
  })

  it('按 role 或 capabilities 匹配，且必须同时覆盖全部 required_tags', () => {
    const developer = agent('developer', ['代码审查'])
    expect(agentCanTakeStep(developer, step(['developer']))).toBe(true)
    expect(agentCanTakeStep(developer, step(['developer', '代码审查']))).toBe(true)
    expect(agentCanTakeStep(developer, step(['developer', 'qa']))).toBe(false)
    expect(agentCanTakeStep(developer, step([]))).toBe(true)
  })

  it('报告缺角色与缺口步骤，并统计每步候选人数', () => {
    const agents = [agent('developer'), agent('developer', ['代码审查'])]
    const book = { steps: [step(['developer']), step(['代码审查']), step(['qa'])] }
    expect(stepCandidateCount(book.steps[0], agents)).toBe(2)
    expect(stepCandidateCount(book.steps[1], agents)).toBe(1)
    expect(playbookCoverage(book, agents)).toEqual({
      total: 3,
      covered: 2,
      missing: ['qa'],
      missingSteps: [2],
      ready: false,
    })
  })

  it('全部步骤有候选成员时才就绪', () => {
    const book = { steps: [step(['developer']), step(['qa'])] }
    expect(playbookCoverage(book, [agent('developer'), agent('qa')]).ready).toBe(true)
    expect(playbookCoverage(book, [agent('developer')]).ready).toBe(false)
  })
})
