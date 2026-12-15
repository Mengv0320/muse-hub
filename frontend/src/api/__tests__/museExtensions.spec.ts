import { afterEach, describe, expect, it, vi } from 'vitest'
import { museExtensionsApi } from '@/api/museExtensions'

const fetchMock = vi.fn()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('museExtensionsApi.fsSearch', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    fetchMock.mockReset()
  })

  it('仅填扩展名时把 extensions 映射为单数 extension 查询参数', async () => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(jsonResponse({ data: { entries: [], has_more: false, total: 0 } }))
    await museExtensionsApi.fsSearch(3, { extensions: ['.md', '.txt'] })
    const url = String(fetchMock.mock.calls[0][0])
    expect(url).toBe('/api/agents/3/muse/fs/search?extension=.md&extension=.txt')
    expect(url).not.toContain('extensions=')
  })

  it('名称与扩展名同时存在时两者都保留', async () => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(jsonResponse({ data: { entries: [], has_more: false, total: 0 } }))
    await museExtensionsApi.fsSearch(3, { name_contains: 'report', extensions: ['.md'], path: 'docs' })
    const url = new URL(String(fetchMock.mock.calls[0][0]), 'http://localhost')
    expect(url.searchParams.get('name_contains')).toBe('report')
    expect(url.searchParams.get('path')).toBe('docs')
    expect(url.searchParams.getAll('extension')).toEqual(['.md'])
    expect(url.searchParams.has('extensions')).toBe(false)
  })
})
