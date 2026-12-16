import { describe, expect, it } from 'vitest'
import { priorityMeta, runStatusLabel, stepKindLabel } from '@/utils/taskLabels'

describe('task labels', () => {
  it('maps priorities to Chinese labels and badge classes', () => {
    expect(priorityMeta('urgent')).toMatchObject({ label: '紧急' })
    expect(priorityMeta('high').label).toBe('高')
    expect(priorityMeta('normal').label).toBe('普通')
    expect(priorityMeta('low').label).toBe('低')
    expect(priorityMeta('high').badgeClass).toContain('bg-')
    expect(priorityMeta('unknown').label).toBe('普通')
  })

  it('maps run and step kinds to Chinese labels', () => {
    expect(runStatusLabel('queued')).toBe('排队中')
    expect(runStatusLabel('running')).toBe('执行中')
    expect(runStatusLabel('waiting_approval')).toBe('待审批')
    expect(runStatusLabel('done')).toBe('已完成')
    expect(runStatusLabel('failed')).toBe('已失败')
    expect(runStatusLabel('cancelled')).toBe('已取消')
    expect(stepKindLabel('claim')).toBe('接单')
    expect(stepKindLabel('progress')).toBe('进度')
    expect(stepKindLabel('tool')).toBe('工具调用')
    expect(stepKindLabel('reply')).toBe('回复')
    expect(stepKindLabel('error')).toBe('异常')
  })
})
