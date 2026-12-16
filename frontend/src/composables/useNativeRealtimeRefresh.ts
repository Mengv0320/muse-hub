// 组合式：把 Meta Muse 实时订阅事件接到列表刷新（活动 / 任务 / 作品）。
// 订阅按 (agentId, topic) 记账：同一 agent 的多个 topic 复用一条连接，
// 同一 topic 的多个组件共享回调；最后一个订阅者释放时关闭连接。
import { onBeforeUnmount, watch, type Ref } from 'vue'
import {
  openAgentRealtimeStream,
  type RealtimeStreamHandle,
  type RealtimeTopic,
} from '@/api/realtimeSessions'

export type RefreshTopic = 'activity' | 'tasks' | 'fs'
export type RefreshHandler = () => void

const ALL_TOPICS: RefreshTopic[] = ['activity', 'tasks', 'fs']
const DEBOUNCE_MS = 600

interface AgentEntry {
  counts: Map<RefreshTopic, number>
  handlers: Map<RefreshTopic, Set<RefreshHandler>>
  timers: Map<RefreshTopic, number>
  handle: RealtimeStreamHandle | null
  openKey: string
}

const agents = new Map<number, AgentEntry>()

function ensureEntry(agentId: number): AgentEntry {
  const found = agents.get(agentId)
  if (found) return found
  const entry: AgentEntry = {
    counts: new Map(),
    handlers: new Map(),
    timers: new Map(),
    handle: null,
    openKey: '',
  }
  agents.set(agentId, entry)
  return entry
}

function activeTopics(entry: AgentEntry): RefreshTopic[] {
  return ALL_TOPICS.filter((topic) => (entry.counts.get(topic) ?? 0) > 0)
}

function dispatch(agentId: number, topic: RefreshTopic): void {
  const entry = agents.get(agentId)
  if (!entry) return
  const pending = entry.timers.get(topic)
  if (pending) window.clearTimeout(pending)
  entry.timers.set(
    topic,
    window.setTimeout(() => {
      entry.timers.delete(topic)
      for (const handler of entry.handlers.get(topic) ?? []) handler()
    }, DEBOUNCE_MS),
  )
}

function closeEntry(agentId: number, entry: AgentEntry): void {
  entry.handle?.close()
  entry.handle = null
  entry.openKey = ''
  for (const timer of entry.timers.values()) window.clearTimeout(timer)
  entry.timers.clear()
  agents.delete(agentId)
}

function openIfNeeded(agentId: number, entry: AgentEntry): void {
  const topics = activeTopics(entry)
  const key = topics.join(',')
  if (key === entry.openKey) return
  entry.handle?.close()
  entry.handle = null
  entry.openKey = key
  if (!topics.length) return
  entry.handle = openAgentRealtimeStream(agentId, {
    topics: topics as RealtimeTopic[],
    maxReconnects: 2,
    onEvent: (event) => dispatch(agentId, event.topic as RefreshTopic),
  })
}

function subscribe(agentId: number, topics: RefreshTopic[], handler: RefreshHandler): void {
  const entry = ensureEntry(agentId)
  for (const topic of topics) {
    entry.counts.set(topic, (entry.counts.get(topic) ?? 0) + 1)
    const bucket = entry.handlers.get(topic) ?? new Set<RefreshHandler>()
    bucket.add(handler)
    entry.handlers.set(topic, bucket)
  }
  openIfNeeded(agentId, entry)
}

function unsubscribe(agentId: number, topics: RefreshTopic[], handler: RefreshHandler): void {
  const entry = agents.get(agentId)
  if (!entry) return
  for (const topic of topics) {
    const left = Math.max(0, (entry.counts.get(topic) ?? 0) - 1)
    if (left) entry.counts.set(topic, left)
    else entry.counts.delete(topic)
    const bucket = entry.handlers.get(topic)
    if (bucket) {
      bucket.delete(handler)
      if (!bucket.size) entry.handlers.delete(topic)
    }
  }
  if (!entry.counts.size) closeEntry(agentId, entry)
  else openIfNeeded(agentId, entry)
}

/**
 * 订阅某 agent 的原生实时事件；命中的主题触发 handler（默认全部主题）。
 * 传 null/undefined 只撤销本组件自己的订阅，不影响其他 agent 或同 agent 的其他组件。
 */
export function useNativeRealtimeRefresh(
  agentId: Ref<number | null | undefined>,
  handler: RefreshHandler,
  topics: RefreshTopic[] = ALL_TOPICS,
): void {
  const wanted = topics.filter((topic) => ALL_TOPICS.includes(topic))
  let current: number | null = null
  const detach = (): void => {
    if (current !== null) unsubscribe(current, wanted, handler)
    current = null
  }
  watch(
    agentId,
    (id) => {
      const next = typeof id === 'number' && id > 0 ? id : null
      if (next === current) return
      detach()
      current = next
      if (next !== null) subscribe(next, wanted, handler)
    },
    { immediate: true },
  )
  onBeforeUnmount(detach)
}

/** Test helper: clear the global subscriber registry. */
export function __resetRealtimeRegistry(): void {
  for (const [agentId, entry] of [...agents.entries()]) closeEntry(agentId, entry)
}
