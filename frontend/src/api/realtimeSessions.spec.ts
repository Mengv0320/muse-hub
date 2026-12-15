import { afterEach, expect, it, vi } from 'vitest'
import { openAgentRealtimeStream } from './realtimeSessions'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('429 独立退避 4/8/16 秒，第四次停止', async () => {
  vi.useFakeTimers()
  const fetch = vi.fn().mockResolvedValue({ status: 429 })
  vi.stubGlobal('fetch', fetch)
  const stream = openAgentRealtimeStream(1, { maxReconnects: 2 })
  for (const [index, delay] of [4000, 8000, 16000].entries()) {
    await vi.advanceTimersByTimeAsync(delay - 1)
    expect(fetch).toHaveBeenCalledTimes(index + 1)
    await vi.advanceTimersByTimeAsync(1)
  }
  expect(fetch).toHaveBeenCalledTimes(4)
  expect(stream.isClosed()).toBe(true)
  expect(vi.getTimerCount()).toBe(0)
})
