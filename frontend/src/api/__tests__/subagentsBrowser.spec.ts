import { afterEach, describe, expect, it, vi } from 'vitest'
import { browserClipboard, fetchBrowserContext, fetchSubagents } from '@/api/subagentsBrowser'

const fetchMock = vi.fn()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('subagentsBrowser api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    fetchMock.mockReset()
  })

  it('fetchSubagents 编码 agentId 与 limit', async () => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(jsonResponse({ data: { active: [], active_count: 0, limit: 15, recent: [], recent_count: 0 } }))
    const result = await fetchSubagents(7, 15)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/agents/7/subagents?limit=15')
    expect(result.limit).toBe(15)
  })

  it('browserClipboard 对 task_id 做 URL 编码并发送 JSON body', async () => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(jsonResponse({ data: { ok: true } }))
    await browserClipboard(1, 'browser-task:test-1', { action: 'copy', expected_takeover_id: 'tk-1' })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/agents/1/browser-tasks/browser-task%3Atest-1/clipboard')
    expect(fetchMock.mock.calls[0][1].method).toBe('POST')
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ action: 'copy', expected_takeover_id: 'tk-1' })
  })

  it('403 透传后端 detail 文案', async () => {
    vi.stubGlobal('fetch', fetchMock)
    fetchMock.mockResolvedValue(jsonResponse({ detail: '当前 Muse 账号未开通远程浏览器调试权限（403）' }, 403))
    await expect(fetchBrowserContext(1)).rejects.toThrow('当前 Muse 账号未开通远程浏览器调试权限（403）')
  })
})
