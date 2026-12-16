import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import RoleGalleryView from '@/components/roles/RoleGalleryView.vue'
import { readRoleFilters, roleCategoryLabel, writeRoleFilters } from '@/components/roles/roleFilterStore'

vi.mock('@/api/role-presets', () => ({
  rolePresetApi: {
    list: vi.fn().mockResolvedValue({ items: [], total: 0, page: 1, page_size: 50 }),
    create: vi.fn(),
    remove: vi.fn(),
  },
}))
vi.mock('@/api/agents', () => ({ agentApi: { update: vi.fn() } }))
vi.mock('@/api/workspace', () => ({ workspaceApi: { burnPersona: vi.fn() } }))

describe('角色筛选保活', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  it('筛选状态写入 sessionStorage 并可原样读回', () => {
    writeRoleFilters({ query: '审查', role: 'auditor', tag: '安全' })
    expect(readRoleFilters()).toEqual({ query: '审查', role: 'auditor', tag: '安全' })
  })

  it('损坏的存储回退为空筛选，不抛错', () => {
    sessionStorage.setItem('muse:role-gallery-filters', '{not-json')
    expect(readRoleFilters()).toEqual({ query: '', role: '', tag: '' })
    expect(roleCategoryLabel('developer')).toBe('研发')
    expect(roleCategoryLabel('unknown-role')).toBe('unknown-role')
  })

  it('重新挂载 RoleGalleryView 后恢复上次关键词筛选', async () => {
    sessionStorage.setItem('muse:role-gallery-filters', JSON.stringify({ query: '不存在的关键词zzz', role: 'developer', tag: '' }))
    const wrapper = mount(RoleGalleryView, { props: { agents: [] } })
    await flushPromises()
    const input = wrapper.find('input[type="search"]')
    expect((input.element as HTMLInputElement).value).toBe('不存在的关键词zzz')
    expect(wrapper.text()).toContain('没有匹配的角色卡')
    wrapper.unmount()
  })
})
