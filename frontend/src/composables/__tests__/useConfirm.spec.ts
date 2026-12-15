import { afterEach, describe, expect, it } from 'vitest'
import { confirmDialog, confirmState, resolveConfirm } from '../useConfirm'

afterEach(() => {
  if (confirmState.open) resolveConfirm(false)
})

describe('confirmDialog', () => {
  it('opens with the given message and resolves true on confirm', async () => {
    const result = confirmDialog('确定删除这张角色卡吗？', { title: '删除角色卡', confirmText: '删除', danger: true })
    expect(confirmState.open).toBe(true)
    expect(confirmState.message).toBe('确定删除这张角色卡吗？')
    expect(confirmState.title).toBe('删除角色卡')
    expect(confirmState.confirmText).toBe('删除')
    expect(confirmState.danger).toBe(true)
    resolveConfirm(true)
    await expect(result).resolves.toBe(true)
  })

  it('resolves false on cancel', async () => {
    const result = confirmDialog('继续吗？')
    expect(confirmState.title).toBe('请确认操作')
    resolveConfirm(false)
    await expect(result).resolves.toBe(false)
  })

  it('settles an earlier pending dialog as false when a new one opens', async () => {
    const first = confirmDialog('第一条')
    const second = confirmDialog('第二条')
    await expect(first).resolves.toBe(false)
    expect(confirmState.message).toBe('第二条')
    resolveConfirm(true)
    await expect(second).resolves.toBe(true)
  })
})
