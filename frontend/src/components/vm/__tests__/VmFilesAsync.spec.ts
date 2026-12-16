import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import VmFilesBrowserPane from '@/components/vm/VmFilesBrowserPane.vue'
import VmFilePreviewModal from '@/components/vm/VmFilePreviewModal.vue'

const listVmFiles = vi.fn()
const readFile = vi.fn()
const writeFile = vi.fn()

vi.mock('@/api/workspace', () => ({
  workspaceApi: {
    listVmFiles: (...args: unknown[]) => listVmFiles(...args),
    readFiles: vi.fn(),
    deleteVmFile: vi.fn(),
    uploadVmFile: vi.fn(),
    exportVmPathUrl: (id: number, path: string) => `/export/${id}/${path}`,
    downloadVmFileUrl: (id: number, path: string) => `/download/${id}/${path}`,
  },
}))

vi.mock('@/api/workspaceExt', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/workspaceExt')>()
  return {
    ...actual,
    workspaceExtApi: {
      ...actual.workspaceExtApi,
      readFile: (...args: unknown[]) => readFile(...args),
      writeFile: (...args: unknown[]) => writeFile(...args),
    },
  }
})

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((res) => { resolve = res })
  return { promise, resolve }
}

const agent = (id: number) => ({
  id, handle: `agent-${id}`, display_name: `Agent ${id}`, transport: 'muse_direct', has_muse_cookie: true,
}) as never

const entry = (name: string, size = 10) => ({ name, path: `your_files/${name}`, is_dir: false, size }) as never

const payload = (agentId: number, name: string, content: string) => ({
  agent_id: agentId, path: `your_files/${name}`, size: content.length, is_binary: false, content, truncated: false,
})

describe('VmFilesBrowserPane 异步目录', () => {
  beforeEach(() => listVmFiles.mockReset())

  it('切换 Agent 后旧目录响应不得覆盖当前列表或提前结束 loading', async () => {
    const first = deferred<{ files: unknown[] }>()
    const second = deferred<{ files: unknown[] }>()
    listVmFiles.mockImplementation((id: number) => (id === 1 ? first.promise : second.promise))
    const wrapper = mount(VmFilesBrowserPane, {
      props: { agent: agent(1) },
      global: { stubs: { VmFilePreviewModal: true } },
    })
    await flushPromises()
    await wrapper.setProps({ agent: agent(2) })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>

    first.resolve({ files: [entry('old.txt')] })
    await flushPromises()
    expect(vm.entries).toEqual([])
    expect(vm.loading).toBe(true)

    second.resolve({ files: [entry('new.txt')] })
    await flushPromises()
    expect(vm.entries[0].name).toBe('new.txt')
    expect(vm.loading).toBe(false)
  })

  it('返回上级目录后恢复离开时的滚动位置', async () => {
    listVmFiles.mockResolvedValue({ files: [] })
    const wrapper = mount(VmFilesBrowserPane, {
      props: { agent: agent(1) },
      global: { stubs: { VmFilePreviewModal: true } },
    })
    await flushPromises()
    const box = wrapper.find('div.min-h-0.flex-1.overflow-y-auto')
    box.element.scrollTop = 123
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.navigate('your_files/sub')
    await flushPromises()
    expect(listVmFiles).toHaveBeenLastCalledWith(1, 'your_files/sub')
    vm.navigate('your_files')
    await flushPromises()
    expect(wrapper.find('div.min-h-0.flex-1.overflow-y-auto').element.scrollTop).toBe(123)
  })

  it('五段以上路径折叠中间目录，下拉可展开并跳转', async () => {
    listVmFiles.mockResolvedValue({ files: [] })
    const wrapper = mount(VmFilesBrowserPane, {
      props: { agent: agent(1) },
      global: { stubs: { VmFilePreviewModal: true } },
    })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.navigate('your_files/a/b/c/d')
    await flushPromises()
    const select = wrapper.find('select[aria-label="展开中间目录"]')
    expect(select.exists()).toBe(true)
    expect(select.findAll('option').map((option) => option.text())).toContain('b')
    await select.setValue('your_files/a/b')
    await flushPromises()
    expect(listVmFiles).toHaveBeenLastCalledWith(1, 'your_files/a/b')
  })

  it('不显示全部入口，顶层返回按钮不会请求根目录', async () => {
    listVmFiles.mockResolvedValue({ files: [] })
    const wrapper = mount(VmFilesBrowserPane, {
      props: { agent: agent(1) },
      global: { stubs: { VmFilePreviewModal: true } },
    })
    await flushPromises()
    expect(wrapper.findAll('button').some((button) => button.text() === '全部')).toBe(false)
    const up = wrapper.find('button[title="返回上级目录"]')
    expect(up.attributes('disabled')).toBeDefined()
    await up.trigger('click')
    await flushPromises()
    expect(listVmFiles).toHaveBeenLastCalledWith(1, 'your_files')
    expect(listVmFiles).not.toHaveBeenCalledWith(1, '')
  })
})

describe('VmFilePreviewModal 异步与缓存', () => {
  beforeEach(() => {
    readFile.mockReset()
    writeFile.mockReset()
  })

  it('连续切换文件只呈现最后选择的内容', async () => {
    const pending: Record<string, ReturnType<typeof deferred<any>>> = {}
    readFile.mockImplementation((_id: number, path: string) => {
      const d = deferred<any>()
      pending[path] = d
      return d.promise
    })
    const wrapper = mount(VmFilePreviewModal, { props: { agent: agent(1), entry: entry('a.md') } })
    await nextTick()
    await wrapper.setProps({ entry: entry('b.md') })
    await nextTick()
    const vm = wrapper.vm as unknown as Record<string, any>

    pending['your_files/a.md'].resolve(payload(1, 'a.md', 'OLD'))
    await flushPromises()
    expect(vm.text).toBe('')
    pending['your_files/b.md'].resolve(payload(1, 'b.md', 'NEW'))
    await flushPromises()
    expect(vm.text).toBe('NEW')
    expect(vm.loading).toBe(false)
  })

  it('文本缓存按 Agent 与路径区分', async () => {
    readFile
      .mockResolvedValueOnce(payload(1, 'same.md', 'FROM-1'))
      .mockResolvedValueOnce(payload(2, 'same.md', 'FROM-2'))
    const wrapper = mount(VmFilePreviewModal, { props: { agent: agent(1), entry: entry('same.md') } })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    expect(vm.text).toBe('FROM-1')
    await wrapper.setProps({ agent: agent(2) })
    await flushPromises()
    expect(vm.text).toBe('FROM-2')
    expect(readFile).toHaveBeenCalledTimes(2)

    await wrapper.setProps({ agent: agent(1) })
    await flushPromises()
    expect(vm.text).toBe('FROM-1')
    expect(readFile).toHaveBeenCalledTimes(2)
  })

  it('保存失败保留用户输入并显示错误', async () => {
    readFile.mockResolvedValue(payload(1, 'save.md', 'old'))
    writeFile.mockRejectedValue(new Error('disk full'))
    const wrapper = mount(VmFilePreviewModal, { props: { agent: agent(1), entry: entry('save.md') } })
    await flushPromises()
    const vm = wrapper.vm as unknown as Record<string, any>
    vm.text = 'new content'
    vm.mode = 'edit'
    await vm.save()
    await flushPromises()
    expect(vm.text).toBe('new content')
    expect(vm.original).toBe('old')
    expect(vm.error).toContain('disk full')
    expect(vm.mode).toBe('edit')
    expect(vm.saving).toBe(false)
  })

  it('大文件截断时展示提示与直接下载入口', async () => {
    readFile.mockResolvedValue({ ...payload(1, 'big.md', 'x'), size: 1024 * 1024, truncated: true })
    const wrapper = mount(VmFilePreviewModal, { props: { agent: agent(1), entry: entry('big.md') } })
    await flushPromises()
    expect(document.body.textContent).toContain('仅展示前 512 KB')
    const links = Array.from(document.body.querySelectorAll<HTMLAnchorElement>('a[download]'))
    expect(links.some((link) => link.textContent?.includes('直接下载'))).toBe(true)
  })
})
