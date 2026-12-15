import type { AgentOut } from '@/types/agents'

export interface PlaybookStepShape {
  title: string
  required_tags: string[]
}

export interface PlaybookCoverage {
  total: number
  covered: number
  missing: string[]
  missingSteps: number[]
  ready: boolean
}

export function normalizeRoleTag(value: string): string {
  return (value || '').trim().toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, '-').replace(/^-+|-+$/g, '')
}

export function agentRoleTags(agent: Pick<AgentOut, 'role' | 'capabilities'>): string[] {
  const tags = new Set<string>()
  const role = normalizeRoleTag(agent.role)
  if (role) tags.add(role)
  for (const capability of agent.capabilities || []) {
    const tag = normalizeRoleTag(capability)
    if (tag) tags.add(tag)
  }
  return [...tags]
}

export function agentCanTakeStep(
  agent: Pick<AgentOut, 'role' | 'capabilities'>,
  step: PlaybookStepShape,
): boolean {
  const required = step.required_tags.map(normalizeRoleTag).filter(Boolean)
  if (!required.length) return true
  const owned = new Set(agentRoleTags(agent))
  return required.every((tag) => owned.has(tag))
}

export function stepCandidateCount(
  step: PlaybookStepShape,
  agents: Array<Pick<AgentOut, 'role' | 'capabilities'>>,
): number {
  return agents.filter((agent) => agentCanTakeStep(agent, step)).length
}

export function playbookCoverage(
  book: { steps: PlaybookStepShape[] },
  agents: Array<Pick<AgentOut, 'role' | 'capabilities'>>,
): PlaybookCoverage {
  const missing: string[] = []
  const missingSteps: number[] = []
  let covered = 0
  book.steps.forEach((step, index) => {
    if (agents.some((agent) => agentCanTakeStep(agent, step))) {
      covered += 1
      return
    }
    missingSteps.push(index)
    for (const tag of step.required_tags) if (!missing.includes(tag)) missing.push(tag)
  })
  return { total: book.steps.length, covered, missing, missingSteps, ready: covered === book.steps.length }
}
