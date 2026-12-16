<!--
  MuseExtensionsPanel — Phase 20f native capability extensions: device nodes / memory search / connectors / feed and voice announcements.
  Reads and writes only through museExtensionsApi; never touches token/cookie fields.
-->

<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { ref, watch, type Ref } from 'vue'
import { Brain, Loader2, Megaphone, MonitorSmartphone, Plug, RefreshCw, Search } from 'lucide-vue-next'
import { museExtensionsApi } from '@/api/museExtensions'
import type { AgentOut } from '@/types/agents'

type Row = Record<string, unknown>
type Tone = 'info' | 'success' | 'error'
type NodeAction = 'heartbeat' | 'disconnect' | 'unpair'
const props = defineProps<{ agent: AgentOut }>()
const emit = defineEmits<{ (e: 'toast', payload: { text: string; tone: Tone }): void }>()

const text = (v: unknown): string => (typeof v === 'string' ? v.trim() : typeof v === 'number' && Number.isFinite(v) ? String(v) : '')
const failText = (reason: unknown, fallback: string): string => (reason instanceof Error && reason.message ? reason.message : fallback)
const toast = (message: string, tone: Tone = 'info'): void => { emit('toast', { text: message, tone }) }
const formatTime = (v: unknown): string => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? new Date(v).toLocaleString('zh-CN', { hour12: false }) : '—')

const nodes = ref<Row[]>([]); const nodesLoading = ref(false); const nodesError = ref(''); const nodesSeq = ref(0)
const nodeBusy = ref(''); const editingNodeId = ref(''); const editName = ref('')
const pendingNodeId = ref(''); const pendingAction = ref<'disconnect' | 'unpair' | ''>('')
const nodeId = (node: Row): string => text(node.node_id)
const nodeName = (node: Row): string => text(node.display_name) || text(node.model_id) || nodeId(node) || i18nText("agents.0751")
const nodeDetail = (node: Row): string => [text(node.platform), text(node.model_id), text(node.connection_state), text(node.pairing_status)].filter(Boolean).join(' · ')

function loadRows(seq: Ref<number>, target: Ref<Row[]>, loading: Ref<boolean>, error: Ref<string>, fallback: string, fetcher: () => Promise<Row[]>): Promise<void> {
  const current = ++seq.value
  loading.value = true; error.value = ''
  return fetcher()
    .then((rows) => { if (current === seq.value) target.value = rows })
    .catch((reason: unknown) => { if (current === seq.value) error.value = failText(reason, fallback) })
    .finally(() => { if (current === seq.value) loading.value = false })
}

const loadNodes = (): Promise<void> =>
  loadRows(nodesSeq, nodes, nodesLoading, nodesError, i18nText("agents.0752"), async () => {
    const data = await museExtensionsApi.listNodes(props.agent.id)
    return Array.isArray(data.nodes) ? (data.nodes as Row[]) : []
  })

function startRename(node: Row): void {
  editingNodeId.value = nodeId(node)
  editName.value = nodeName(node)
  nodesError.value = ''
}
function cancelRename(): void {
  editingNodeId.value = ''
  editName.value = ''
}
async function saveRename(node: Row): Promise<void> {
  const id = nodeId(node)
  const name = editName.value.trim()
  if (!id || nodeBusy.value) return
  if (!name || name.length > 80) { nodesError.value = i18nText("agents.0753"); return }
  nodeBusy.value = `rename:${id}`
  nodesError.value = ''
  try {
    await museExtensionsApi.renameNode(props.agent.id, id, name)
    editingNodeId.value = ''
    toast(i18nText("agents.0754"), 'success')
    await loadNodes()
  } catch (reason) {
    nodesError.value = failText(reason, i18nText("agents.0755"))
    toast(nodesError.value, 'error')
  } finally {
    nodeBusy.value = ''
  }
}

function cancelNodeAction(): void {
  pendingNodeId.value = ''
  pendingAction.value = ''
}
async function runNodeAction(node: Row, action: NodeAction): Promise<void> {
  const id = nodeId(node)
  if (!id || nodeBusy.value) return
  if (action !== 'heartbeat' && (pendingNodeId.value !== id || pendingAction.value !== action)) { pendingNodeId.value = id; pendingAction.value = action; return }
  nodeBusy.value = `${action}:${id}`
  pendingNodeId.value = ''
  pendingAction.value = ''
  nodesError.value = ''
  try {
    await (action === 'heartbeat'
      ? museExtensionsApi.nodeAction(props.agent.id, id, action)
      : museExtensionsApi.nodeAction(props.agent.id, id, action, true))
    toast(action === 'heartbeat' ? i18nText("agents.0756") : action === 'disconnect' ? i18nText("agents.0757") : i18nText("agents.0758"), 'success')
    await loadNodes()
  } catch (reason) {
    nodesError.value = failText(reason, i18nText("agents.0759"))
    toast(nodesError.value, 'error')
  } finally {
    nodeBusy.value = ''
  }
}
function confirmPendingAction(node: Row): void {
  const action = pendingAction.value
  if (action === 'disconnect' || action === 'unpair') void runNodeAction(node, action)
}

const memoryQuery = ref(''); const memoryHits = ref<Row[]>([]); const memoryLoading = ref(false)
const memoryError = ref(''); const memorySearched = ref(false); let memorySeq = 0
async function searchMemory(): Promise<void> {
  const query = memoryQuery.value.trim()
  if (!query) { memoryError.value = i18nText("agents.0760"); return }
  const current = ++memorySeq
  memoryLoading.value = true
  memoryError.value = ''
  try {
    const data = await museExtensionsApi.memorySearch(props.agent.id, query)
    if (current !== memorySeq) return
    memoryHits.value = Array.isArray(data.hits) ? (data.hits as Row[]) : []
    memorySearched.value = true
  } catch (reason) {
    if (current !== memorySeq) return
    memoryError.value = failText(reason, i18nText("agents.0761"))
  } finally {
    if (current === memorySeq) memoryLoading.value = false
  }
}

const memoryText = (hit: Row): string => text(hit.text) || i18nText("agents.0762")
const memoryRef = (hit: Row): string => text(hit.memory_uri) || text(hit.chunk_id)
const connectors = ref<Row[]>([]); const connectorsLoading = ref(false); const connectorsError = ref(''); const connectorsSeq = ref(0)
const loadConnectors = (): Promise<void> =>
  loadRows(connectorsSeq, connectors, connectorsLoading, connectorsError, i18nText("agents.0763"), async () => {
    const data = await museExtensionsApi.connectorsList(props.agent.id)
    return Array.isArray(data.connectors) ? (data.connectors as Row[]) : []
  })
const connectorName = (c: Row): string => text(c.name) || text(c.id) || i18nText("agents.0764")
const connectorState = (c: Row): string => (c.needs_reauth === true ? i18nText("agents.0444") : text(c.state) || i18nText("agents.0765"))

const metaLoading = ref(false); const feed = ref<Row | null>(null); const feedError = ref('')
const announcement = ref<Row | null>(null); const announcementError = ref(''); let metaSeq = 0
async function loadMeta(): Promise<void> {
  const current = ++metaSeq
  metaLoading.value = true
  feedError.value = ''
  announcementError.value = ''
  try {
    const [feedResult, announcementResult] = await Promise.allSettled([
      museExtensionsApi.feedStatus(props.agent.id),
      museExtensionsApi.voiceAnnouncement(props.agent.id),
    ])
    if (current !== metaSeq) return
    if (feedResult.status === 'fulfilled') feed.value = feedResult.value
    else feedError.value = failText(feedResult.reason, i18nText("agents.0766"))
    if (announcementResult.status === 'fulfilled') announcement.value = announcementResult.value
    else announcementError.value = failText(announcementResult.reason, i18nText("agents.0767"))
  } finally {
    if (current === metaSeq) metaLoading.value = false
  }
}

function reloadAll(): void {
  void loadNodes()
  void loadConnectors()
  void loadMeta()
}
watch(
  () => props.agent.id,
  () => {
    nodesSeq.value++
    nodes.value = []; nodesError.value = ''; nodesLoading.value = false; nodeBusy.value = ''
    editingNodeId.value = ''; pendingNodeId.value = ''; pendingAction.value = ''
    memorySeq++
    memoryQuery.value = ''; memoryHits.value = []; memoryError.value = ''; memorySearched.value = false; memoryLoading.value = false
    connectorsSeq.value++
    connectors.value = []; connectorsError.value = ''; connectorsLoading.value = false
    metaSeq++
    feed.value = null; announcement.value = null; feedError.value = ''; announcementError.value = ''; metaLoading.value = false
    reloadAll()
  },
  { immediate: true },
)
</script>

<template>
  <section class="space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-1.5">
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">{{ $t('agents.0768') }}</h3>
        <span class="text-[11px] text-[#8A8A93]">{{ $t('agents.0769') }}</span>
      </div>
      <button type="button" class="inline-flex h-8 items-center gap-1 rounded-lg border border-[#EAEAEF] px-2.5 text-[11px] text-[#52525B] transition-colors hover:bg-[#F4F4F5] dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="reloadAll">
        <RefreshCw :size="12" />{{ $t('agents.0162') }}</button>
    </div>
    <!-- 节点区 -->
    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-center justify-between gap-2">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">
          <MonitorSmartphone :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0770') }}</h4>
        <span class="text-[10px] text-[#8A8A93]">{{ nodes.length }}{{ $t('agents.0352') }}</span>
      </div>
      <p v-if="nodesError" class="mt-2 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">{{ nodesError }}</p>
      <p v-if="nodesLoading" class="mt-2 flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />{{ $t('agents.0332') }}</p>
      <p v-else-if="!nodes.length" class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('agents.0771') }}</p>
      <ul v-else class="mt-2 space-y-2">
        <li v-for="node in nodes" :key="nodeId(node)" class="rounded-lg border border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <div class="flex items-center justify-between gap-2">
            <div class="min-w-0">
              <p class="flex items-center gap-1.5 text-[12px] font-medium text-[#111113] dark:text-[#E5E6EB]">
                <span class="inline-block h-1.5 w-1.5 shrink-0 rounded-full" :class="node.online === true ? 'bg-[#10B981]' : 'bg-[#C9CDD4]'" />
                <span class="truncate">{{ nodeName(node) }}</span>
              </p>
              <p class="truncate text-[10px] text-[#8A8A93]">{{ nodeDetail(node) || '—' }}</p>
            </div>
            <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]">{{ node.online === true ? $t('agents.0089') : $t('agents.0056') }}</span>
          </div>
          <div v-if="editingNodeId === nodeId(node)" class="mt-2 flex items-center gap-1.5">
            <input v-model="editName" type="text" maxlength="80" :aria-label="$t('common.0644')" class="h-8 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-white px-2 text-[11px] text-[#111113] outline-none dark:border-[#2A2A31] dark:bg-[#17181C] dark:text-[#E5E6EB]" @keyup.enter="saveRename(node)" />
            <button type="button" class="h-8 shrink-0 rounded-lg bg-[#18181B] px-2.5 text-[10px] text-white disabled:opacity-50 dark:bg-[#EAEAEF] dark:text-[#111113]" :disabled="!!nodeBusy" @click="saveRename(node)">{{ $t('agents.0178') }}</button>
            <button type="button" class="h-8 shrink-0 rounded-lg border border-[#EAEAEF] px-2.5 text-[10px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" :disabled="!!nodeBusy" @click="cancelRename">{{ $t('agents.0048') }}</button>
          </div>
          <div v-else class="mt-2 flex flex-wrap items-center gap-1.5">
            <button type="button" class="h-7 rounded-md border border-[#EAEAEF] px-2 text-[10px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" :disabled="!!nodeBusy" @click="startRename(node)">{{ $t('agents.0772') }}</button>
            <button type="button" class="h-7 rounded-md border border-[#EAEAEF] px-2 text-[10px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" :disabled="!!nodeBusy" @click="runNodeAction(node, 'heartbeat')">{{ $t('agents.0773') }}</button>
            <button type="button" class="h-7 rounded-md border border-[#EAEAEF] px-2 text-[10px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" :disabled="!!nodeBusy" @click="runNodeAction(node, 'disconnect')">{{ $t('agents.0446') }}</button>
            <button type="button" class="h-7 rounded-md border border-[#EAEAEF] px-2 text-[10px] text-[#52525B] hover:bg-[#F4F4F5] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" :disabled="!!nodeBusy" @click="runNodeAction(node, 'unpair')">{{ $t('agents.0774') }}</button>
            <Loader2 v-if="nodeBusy.endsWith(':' + nodeId(node))" :size="12" class="animate-spin text-[#8A8A93]" />
          </div>
          <div v-if="pendingNodeId === nodeId(node)" class="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-2 text-[11px] text-[#92400E] dark:border-[#5C4A1E] dark:bg-[#2A2113] dark:text-[#FCD34D]">
            <span>{{ pendingAction === 'unpair' ? $t('agents.0775') : $t('agents.0776') }}</span>
            <span class="flex items-center gap-1.5">
              <button type="button" class="h-7 rounded-md bg-[#92400E] px-2 text-[10px] text-white disabled:opacity-50" :disabled="!!nodeBusy" @click="confirmPendingAction(node)">{{ $t('agents.0777') }}{{ pendingAction === 'unpair' ? $t('agents.0774') : $t('agents.0446') }}</button>
              <button type="button" class="h-7 rounded-md border border-[#FDE68A] px-2 text-[10px]" :disabled="!!nodeBusy" @click="cancelNodeAction">{{ $t('agents.0048') }}</button>
            </span>
          </div>
        </li>
      </ul>
    </div>
    <!-- 记忆搜索区 -->
    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><Brain :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0778') }}</h4>
      <div class="mt-2 flex items-center gap-1.5">
        <input v-model="memoryQuery" type="search" :placeholder="$t('agents.0780')" :aria-label="$t('common.0676')" class="h-8 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-white px-2.5 text-[11px] text-[#111113] outline-none focus:border-[#A1A1AA] dark:border-[#2A2A31] dark:bg-[#17181C] dark:text-[#E5E6EB]" @keyup.enter="searchMemory" />
        <button type="button" class="inline-flex h-8 shrink-0 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[11px] text-white disabled:cursor-not-allowed disabled:opacity-50 dark:bg-[#EAEAEF] dark:text-[#111113]" :disabled="memoryLoading" @click="searchMemory"><Search :size="12" />{{ $t('agents.0387') }}</button>
      </div>
      <p v-if="memoryError" class="mt-2 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">{{ memoryError }}</p>
      <p v-else-if="memoryLoading" class="mt-2 flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />{{ $t('agents.0779') }}</p>
      <p v-else-if="memoryHits.length === 0" class="mt-2 text-[11px] text-[#8A8A93]">{{ memorySearched ? $t('agents.0564') : $t('agents.0780') }}</p>
      <ul v-else class="mt-2 space-y-2">
        <li v-for="(hit, index) in memoryHits" :key="memoryRef(hit) || index" class="rounded-lg border border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <p class="line-clamp-2 text-[11px] text-[#111113] dark:text-[#E5E6EB]">{{ memoryText(hit) }}</p>
          <p class="mt-1 truncate font-mono text-[10px] text-[#8A8A93]">{{ memoryRef(hit) || '—' }}</p>
        </li>
      </ul>
    </div>
    <!-- 连接器区 -->
    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-center justify-between gap-2">
        <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><Plug :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0452') }}</h4>
        <span class="text-[10px] text-[#8A8A93]">{{ connectors.length }}{{ $t('agents.0352') }}</span>
      </div>
      <p v-if="connectorsError" class="mt-2 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A] dark:text-[#F87171]">{{ connectorsError }}</p>
      <p v-if="connectorsLoading" class="mt-2 flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />{{ $t('agents.0332') }}</p>
      <p v-else-if="!connectors.length" class="mt-2 text-[11px] text-[#8A8A93]">{{ $t('agents.0781') }}</p>
      <ul v-else class="mt-2 space-y-2">
        <li v-for="connector in connectors" :key="text(connector.id) || connectorName(connector)" class="flex items-center justify-between gap-2 rounded-lg border border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <span class="truncate text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ connectorName(connector) }}</span>
          <span class="shrink-0 rounded-full bg-[#F4F4F5] px-2 py-0.5 text-[10px] text-[#52525B] dark:bg-[#1E1F24] dark:text-[#A9AEB8]">{{ connectorState(connector) }}</span>
        </li>
      </ul>
    </div>
    <!-- 信息流与语音公告（只读） -->
    <div class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <h4 class="flex items-center gap-1.5 text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]"><Megaphone :size="14" class="text-[#2563EB] dark:text-[#60A5FA]" />{{ $t('agents.0782') }}</h4>
      <p v-if="metaLoading" class="mt-2 flex items-center gap-1.5 text-[11px] text-[#8A8A93]"><Loader2 :size="12" class="animate-spin" />{{ $t('agents.0332') }}</p>
      <div v-else class="mt-2 grid gap-2 sm:grid-cols-2">
        <div class="rounded-lg border border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <p class="text-[10px] text-[#8A8A93]">{{ $t('agents.0783') }}</p>
          <p v-if="feedError" class="text-[11px] text-[#DC2626] dark:text-[#F87171]">{{ $t('agents.0334') }}{{ feedError }}</p>
          <template v-else-if="feed">
            <p class="text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ feed.refresh_in_progress === true ? $t('agents.0784') : $t('agents.0785') }} · {{ feed.prompt_enabled === true ? $t('agents.0786') : $t('agents.0787') }}</p>
            <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0788') }}{{ text(feed.next_edition_kind) || '—' }} · {{ formatTime(feed.next_scheduled_at_ms) }}</p>
            <p class="text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ $t('agents.0789') }}{{ formatTime(feed.freshest_generated_at_ms) }}</p>
          </template>
          <p v-else class="text-[11px] text-[#8A8A93]">{{ $t('agents.0790') }}</p>
        </div>
        <div class="rounded-lg border border-[#F1F1F3] px-3 py-2 dark:border-[#2A2A31]">
          <p class="text-[10px] text-[#8A8A93]">{{ $t('agents.0791') }}</p>
          <p v-if="announcementError" class="text-[11px] text-[#DC2626] dark:text-[#F87171]">{{ $t('agents.0334') }}{{ announcementError }}</p>
          <template v-else-if="announcement">
            <p class="text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ announcement.due === true ? $t('agents.0792') : $t('agents.0793') }}</p>
            <p class="line-clamp-2 text-[11px] text-[#52525B] dark:text-[#A1A1AA]">{{ text(announcement.reason) || '—' }}</p>
          </template>
          <p v-else class="text-[11px] text-[#8A8A93]">{{ $t('agents.0794') }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
