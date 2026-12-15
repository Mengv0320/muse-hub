import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import SpaceRunnerModal from '@/components/agents/SpaceRunnerModal.vue'
import type { AgentOut } from '@/types/agents'

const fetchSpaceHtml = vi.fn()
const getSideChat = vi.fn()
const debug = vi.fn()
const saveSideChat = vi.fn()

vi.mock('@/api/spacesIdeas', () => ({
  spacesIdeasApi: {
    fetchSpaceHtml: (...args: unknown[]) => fetchSpaceHtml(...args),
    getSideChat: (...args: unknown[]) => getSideChat(...args),
    debug: (...args: unknown[]) => debug(...args),
    saveSideChat: (...args: unknown[]) => saveSideChat(...args),
  },
  withSandboxCsp: (html: string) => `<!--csp-->${html}`,
}))

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej })
  return { promise, resolve, reject }
}

const agent = { id: 7, display_name: 'Muse A' } as unknown as AgentOut

function mountRunner(slug = 'weekly') {
  return mount(SpaceRunnerModal, { props: { open: true, agent, slug } })
}

async function openChat(wrapper: ReturnType<typeof mountRunner>) {
  await wrapper.findAll('button').find((node) => node.text().includes('旁注'))!.trigger('click')
  await nextTick()
}

describe('Space 卡片直接运行与三块状态隔离', () => {
  beforeEach(() => {
    fetchSpaceHtml.mockReset().mockResolvedValue('<h1>weekly</h1>')
    getSideChat.mockReset().mockResolvedValue({ side_chat: { note: '原文旁注' } })
    debug.mockReset().mockResolvedValue({ summary: { nodes: 3 }, log: {}, invocations: [] })
    saveSideChat.mockReset()
  })

  it('直接运行带入当前 Agent 与 slug，并独立加载预览与旁注', async () => {
    const wrapper = mountRunner()
    await flushPromises()
    await flushPromises()
    expect(fetchSpaceHtml).toHaveBeenCalledWith(7, 'weekly')
    expect(getSideChat).toHaveBeenCalledWith(7, 'weekly')
    const iframe = wrapper.find('iframe[title="Space 预览"]')
    expect(iframe.exists()).toBe(true)
    expect(iframe.attributes('sandbox')).toBe('allow-scripts allow-forms')
    expect(iframe.attributes('srcdoc')).toContain('<!--csp--><h1>weekly</h1>')
  })

  it('旁注读取失败时不覆盖已载入原文，且不允许用空值保存', async () => {
    const wrapper = mountRunner()
    await flushPromises()
    await flushPromises()
    getSideChat.mockRejectedValueOnce(new ApiError('旁注载入失败', 500))
    fetchSpaceHtml.mockResolvedValueOnce('<h1>weekly again</h1>')
    await wrapper.findAll('button').find((node) => node.text().includes('载入'))!.trigger('click')
    await flushPromises()
    await flushPromises()
    await openChat(wrapper)
    const textarea = wrapper.find('textarea').element as HTMLTextAreaElement
    expect(textarea.value).toBe('原文旁注')
    expect(wrapper.text()).toContain('旁注载入失败')
    const save = wrapper.findAll('button').find((node) => node.text().includes('保存旁注'))!
    expect((save.element as HTMLButtonElement).disabled).toBe(true)
    expect(saveSideChat).not.toHaveBeenCalled()
  })

  it('切目标后旧旁注响应不得写入新卡片', async () => {
    const oldNote = deferred<{ side_chat: { note: string } }>()
    getSideChat.mockReturnValueOnce(oldNote.promise).mockResolvedValueOnce({ side_chat: { note: 'B 的旁注' } })
    fetchSpaceHtml.mockResolvedValue('<h1>ok</h1>')
    const wrapper = mountRunner('alpha')
    await flushPromises()
    await wrapper.find('input[placeholder^="Space slug"]').setValue('beta')
    await wrapper.findAll('button').find((node) => node.text().includes('载入'))!.trigger('click')
    await flushPromises()
    await flushPromises()
    await openChat(wrapper)
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('B 的旁注')

    oldNote.resolve({ side_chat: { note: 'A 的旧旁注' } })
    await flushPromises()
    await nextTick()
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('B 的旁注')
    expect(wrapper.text()).toContain('已载入：beta')
  })

  it('调试与预览互不覆盖旁注草稿', async () => {
    const wrapper = mountRunner()
    await flushPromises()
    await flushPromises()
    await openChat(wrapper)
    const textarea = wrapper.find('textarea')
    await textarea.setValue('我还没保存的草稿')
    await wrapper.findAll('button').find((node) => node.text().includes('调试'))!.trigger('click')
    await flushPromises()
    expect(debug).toHaveBeenCalledWith(7, 'weekly')
    await wrapper.findAll('button').find((node) => node.text().includes('旁注'))!.trigger('click')
    await nextTick()
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('我还没保存的草稿')
    await wrapper.findAll('button').find((node) => node.text().includes('预览'))!.trigger('click')
    await nextTick()
    expect(wrapper.find('iframe').exists()).toBe(true)
  })
})
