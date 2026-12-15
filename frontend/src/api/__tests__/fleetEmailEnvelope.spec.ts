import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/client'
import { fleetControlApi } from '@/api/fleetControl'
import { nativeExtrasApi } from '@/api/nativeExtras'

function respond(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue({
    status,
    ok: status >= 200 && status < 300,
    json: async () => body,
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('邮箱接口 data 包装与错误映射', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('收件列表从 data 解包，保留邮箱行', async () => {
    respond(200, {
      data: {
        total: 1,
        ready: 1,
        emails: [{
          agent_id: 3, handle: 'agent3', display_name: 'Agent Three', address: 'agent3@muse.ai',
          threads: [{ id: 't1', subject: '你好', snippet: '正文摘要', from: 'a@b.com', unread: false }],
          error: null, mail_state: 'enabled', mail_hint: null,
        }],
      },
    })
    const inbox = await fleetControlApi.emails()
    expect(inbox.emails).toHaveLength(1)
    expect(inbox.emails[0].address).toBe('agent3@muse.ai')
    expect(inbox.emails[0].threads[0].id).toBe('t1')
  })

  it('线程正文从 data 解包为数组', async () => {
    respond(200, { data: [{ id: 'm1', subject: '验证码', body: '123456' }] })
    const messages = await fleetControlApi.thread(3, 't/1')
    expect(messages[0].id).toBe('m1')
    const fetchMock = vi.mocked(fetch)
    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/agents/3/emails/threads/t%2F1')
  })

  it('403 email_not_enabled 保留状态码与 detail', async () => {
    respond(403, { detail: 'email_not_enabled' })
    const error = await fleetControlApi.emails().catch((err: unknown) => err)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(403)
    expect((error as ApiError).message).toBe('email_not_enabled')
  })

  it('404 emailMailboxNotFound 保留状态码与 detail', async () => {
    respond(404, { detail: 'emailMailboxNotFound' })
    const error = await fleetControlApi.thread(3, 't1').catch((err: unknown) => err)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(404)
    expect((error as ApiError).message).toBe('emailMailboxNotFound')
  })

  it('所有者列表从 data 解包', async () => {
    respond(200, {
      data: {
        settings: { include_signature: true, background_sync: false, signature: '签名' },
        owners: [{ id: 'o1', email_address: 'owner@muse.ai', created_at: null }],
      },
    })
    const bundle = await nativeExtrasApi.emailSettings(3)
    expect(bundle.owners.map((owner) => owner.email_address)).toEqual(['owner@muse.ai'])
    expect(bundle.settings.signature).toBe('签名')
  })

  it('其他错误保留后端 detail，不伪装成空列表', async () => {
    respond(500, { detail: 'upstream exploded' })
    const error = await fleetControlApi.emails().catch((err: unknown) => err)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).message).toBe('upstream exploded')
  })
})
