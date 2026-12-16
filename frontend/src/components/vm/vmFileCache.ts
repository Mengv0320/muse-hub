import type { VmTextFilePayload } from '@/api/workspaceExt'

const MAX_ENTRIES = 20
const cache = new Map<string, VmTextFilePayload>()

function cacheKey(agentId: number, path: string): string {
  return `${agentId}\u0000${path}`
}

export function getVmFileCache(agentId: number, path: string): VmTextFilePayload | null {
  const key = cacheKey(agentId, path)
  const hit = cache.get(key)
  if (!hit) return null
  cache.delete(key)
  cache.set(key, hit)
  return hit
}

export function setVmFileCache(agentId: number, path: string, payload: VmTextFilePayload): void {
  const key = cacheKey(agentId, path)
  cache.delete(key)
  cache.set(key, payload)
  while (cache.size > MAX_ENTRIES) {
    const oldest = cache.keys().next().value
    if (oldest === undefined) break
    cache.delete(oldest)
  }
}
