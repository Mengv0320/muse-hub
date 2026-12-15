import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import WorkspaceFilesModal from '@/components/vm/WorkspaceFilesModal.vue'

const readFiles = vi.fn()
const writeFiles = vi.fn()
const syncUserProfile = vi.fn()

vi.mock('@/api/workspace', () => ({
  workspaceApi: {
    readFiles: (...args: unknown[]) => readFiles(...args),
    writeFiles: (...args: unknown[]) => writeFiles(...args),
    syncUserProfile: (...args: unknown[]) => syncUserProfile(...args),
  },
}))

const agent = (id: number) => ({ id, handle: `agent-${id}`, display_name: `Agent ${id}` }) as never

describe('WorkspaceFilesModal 未保存保护', () => {
  beforeEach(() => {
    readFiles.mockReset()
    writeFiles.mockReset()
    readFiles.mockResolvedValue({ files: { 'SOUL.md': 'soul', 'IDENTITY.md': 'identity' } })
  })

  it('切换文件前询问确认，取消则保留当前文件且不重拉整套灵魂文件', async () => {
    const wrapper = mount(WorkspaceFilesModal, { props: { agent: agent(1) }, shallow: true })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.filesMap['SOUL.md'] = 'draft'
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
    const calls = readFiles.mock.calls.length

    vm.selectFile('IDENTITY.md')
    expect(vm.activeFile).toBe('SOUL.md')
    vm.selectFile('IDENTITY.md')
    expect(vm.activeFile).toBe('IDENTITY.md')
    expect(readFiles.mock.calls.length).toBe(calls)
    expect(confirm).toHaveBeenCalledTimes(2)
  })

  it('保存失败保留输入和原值，不报成功', async () => {
    const wrapper = mount(WorkspaceFilesModal, { props: { agent: agent(1) }, shallow: true })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.filesMap['SOUL.md'] = 'new draft'
    writeFiles.mockRejectedValue(new Error('write denied'))
    await vm.saveCurrentFile()
    await flushPromises()
    expect(vm.filesMap['SOUL.md']).toBe('new draft')
    expect(vm.originalFilesMap['SOUL.md']).toBe('soul')
    const toast = wrapper.emitted('toast') as unknown[][]
    expect(toast.some((row) => (row[0] as { tone?: string }).tone === 'error')).toBe(true)
  })
})
