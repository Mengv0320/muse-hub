<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import type { Component } from 'vue'
import { AlertTriangle, Bot, Boxes, Cpu, Download, Globe2, Loader2, RefreshCw, ShieldCheck, Sparkles, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { useOverlayLayer } from '@/components/layout/overlayLayer'
import { downloadSpaceHtml, fleetControlApi, type FleetOverview, type FleetSkill } from '@/api/fleetControl'
import type { AgentOut } from '@/types/muse'
import FleetModelTab from './FleetModelTab.vue'
import FleetSectionNotice from './FleetSectionNotice.vue'
import { describeFleetLoadFailure } from './fleetError'
const AgentDeviceVoicePane = defineAsyncComponent(() => import('./AgentDeviceVoicePane.vue'))
const ArtifactsTabPane = defineAsyncComponent(() => import('./ArtifactsTabPane.vue'))
const FleetConnectorsTab = defineAsyncComponent(() => import('./FleetConnectorsTab.vue'))
const FleetCustomConnectorsPane = defineAsyncComponent(() => import('./FleetCustomConnectorsPane.vue'))
const FleetNativeTabPane = defineAsyncComponent(() => import('./FleetNativeTabPane.vue'))
const FleetReasoningCard = defineAsyncComponent(() => import('./FleetReasoningCard.vue'))
const FleetSecurityTab = defineAsyncComponent(() => import('./FleetSecurityTab.vue'))
const SubagentsStatusPane = defineAsyncComponent(() => import('./SubagentsStatusPane.vue'))
const BrowserTaskPane = defineAsyncComponent(() => import('@/components/vm/BrowserTaskPane.vue'))
const FeedPodcastsModal = defineAsyncComponent(() => import('./FeedPodcastsModal.vue'))
const MuseEcosystemPanel = defineAsyncComponent(() => import('./MuseEcosystemPanel.vue'))
const props = defineProps<{ open: boolean; agents: AgentOut[]; initialAgentId?: number | null }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()
type TabKey = 'model' | 'skills' | 'connectors' | 'security' | 'spaces' | 'device' | 'native' | 'ecosystem'
type SectionKey = 'model' | 'skills' | 'connectors' | 'egress' | 'spaces'
const tabs: Array<{ key: TabKey; label: string; icon: Component }> = [
  { key: 'model', label: '模型', icon: Bot }, { key: 'skills', label: '技能', icon: Sparkles },
  { key: 'connectors', label: '连接器', icon: Sparkles }, { key: 'security', label: '安全审计', icon: ShieldCheck },
  { key: 'spaces', label: 'Spaces', icon: Boxes }, { key: 'device', label: '设备与音色', icon: Cpu },
  { key: 'native', label: '原生能力', icon: ShieldCheck }, { key: 'ecosystem', label: '生态', icon: Globe2 },
]
const directAgents = computed(() => props.agents.filter((a) => a.transport === 'muse_direct' && a.has_muse_cookie))
const selectedId = ref<number | null>(null)
const tab = ref<TabKey>('model')
const overview = ref<FleetOverview | null>(null)
const loading = ref(false)
const loadError = ref('')
const busy = ref('')
const modelInput = ref('')
const connectorQuery = ref('')
const exportSlug = ref('')
const feedOpen = ref(false)
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => { if (!busy.value) emit('close') } })
const retrying = ref<SectionKey | ''>('')
const spaceCards = computed(() => overview.value?.spaces.data ?? [])
const selectedAgent = computed(() => directAgents.value.find((a) => a.id === selectedId.value) ?? null)
const failedSections = computed(() => {
  const ov = overview.value
  if (!ov) return []
  const items: Array<[string, { error: string | null; unsupported?: boolean } | undefined]> = [
    ['模型', ov.model], ['技能', ov.skills], ['连接器', ov.connectors], ['安全审计', ov.egress], ['Spaces', ov.spaces],
  ]
  return items.filter(([, sec]) => sec?.error && !sec.unsupported).map(([label]) => label)
})
function toast(text: string, tone: 'info' | 'success' | 'error' = 'info') {
  emit('toast', { text, tone })
}
function errText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}
function paneToast(payload: { text: string; tone: 'info' | 'success' | 'error' }) {
  toast(payload.text, payload.tone)
}
let loadSeq = 0
let actionSeq = 0
let retrySeq = 0
function resetPanelState(): void {
  overview.value = null
  loadError.value = ''
  modelInput.value = ''
  connectorQuery.value = ''
  exportSlug.value = ''
  retrying.value = ''
  retrySeq += 1
}
async function loadOverview(): Promise<void> {
  const agentId = selectedId.value
  if (!agentId) return
  const seq = ++loadSeq
  loading.value = true
  loadError.value = ''
  try {
    const data = await fleetControlApi.overview(agentId)
    if (seq !== loadSeq || selectedId.value !== agentId) return
    overview.value = data
    modelInput.value = data.model.data?.selected ?? ''
  } catch (err) {
    if (seq !== loadSeq || selectedId.value !== agentId) return
    overview.value = null
    loadError.value = describeFleetLoadFailure(err)
    toast(loadError.value, 'error')
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}
async function retrySection(key: SectionKey): Promise<void> {
  const agentId = selectedId.value
  const prev = overview.value
  if (!agentId || !prev || retrying.value) return
  const seq = ++retrySeq
  retrying.value = key
  try {
    const fresh = await fleetControlApi.overview(agentId)
    if (seq !== retrySeq || selectedId.value !== agentId) return
    overview.value = { ...prev, [key]: (fresh as unknown as Record<string, unknown>)[key] } as FleetOverview
    if (key === 'model') modelInput.value = fresh.model.data?.selected ?? modelInput.value
  } catch (err) {
    if (seq !== retrySeq || selectedId.value !== agentId) return
    overview.value = { ...prev, [key]: { ...prev[key], error: describeFleetLoadFailure(err) } } as FleetOverview
  } finally {
    if (seq === retrySeq) retrying.value = ''
  }
}
async function run(key: string, action: () => Promise<unknown>, success: string): Promise<void> {
  if (busy.value || !selectedId.value) return
  const agentId = selectedId.value
  const seq = ++actionSeq
  busy.value = key
  try {
    await action()
    if (seq !== actionSeq || selectedId.value !== agentId) return
    toast(success, 'success')
    await loadOverview()
  } catch (err) {
    if (seq !== actionSeq || selectedId.value !== agentId) return
    toast(errText(err, '操作失败'), 'error')
  } finally {
    if (seq === actionSeq) busy.value = ''
  }
}
function saveModel() {
  const model = modelInput.value.trim()
  if (!selectedId.value || !model) return
  void run('model', () => fleetControlApi.setModel(selectedId.value as number, model), '模型已切换')
}
function toggleSkill(skill: FleetSkill) {
  if (!selectedId.value) return
  void run('skill:' + skill.id, () => fleetControlApi.toggleSkill(selectedId.value as number, skill.id, !skill.disabled), skill.disabled ? '技能已启用' : '技能已禁用')
}
function exportSpace(slug: string) {
  if (!selectedId.value) return
  void run('space:' + slug, async () => {
    const blob = await downloadSpaceHtml(selectedId.value as number, slug)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = slug + '.html'
    link.click()
    URL.revokeObjectURL(url)
  }, '已导出 ' + slug + '.html')
}
watch(() => props.open, (isOpen) => {
  if (!isOpen) { loadSeq += 1; actionSeq += 1; loading.value = false; busy.value = ''; feedOpen.value = false; return }
  const preferred = props.initialAgentId
  const current = selectedId.value && directAgents.value.some((a) => a.id === selectedId.value) ? selectedId.value : null
  const next = preferred && directAgents.value.some((a) => a.id === preferred) ? preferred : current ?? directAgents.value[0]?.id ?? null
  if (next !== selectedId.value) selectedId.value = next
  else if (next) { resetPanelState(); void loadOverview() }
})
watch(selectedId, (next, prev) => {
  if (next === prev) return
  loadSeq += 1
  actionSeq += 1
  busy.value = ''
  loading.value = false
  feedOpen.value = false
  resetPanelState()
  if (props.open && next) void loadOverview()
})
</script>

<template>
<div v-if="open" ref="dialogRoot" role="dialog" aria-modal="true" aria-label="全军团统一总控" class="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[2px] animate-fade" @click.self="!busy && emit('close')">
<aside class="flex h-[100dvh] w-full max-w-[540px] flex-col border-l border-[#EAEAEF] bg-white shadow-2xl dark:border-[#2A2A31] dark:bg-[#111113] animate-popover">
      <header class="shrink-0 border-b border-[#F1F1F3] px-4 py-3 dark:border-[#2A2A31]">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F4F4F5] text-[#2563EB] dark:bg-[#1E2430] dark:text-[#60A5FA]"><Bot class="h-4 w-4" /></div>
            <div>
              <h2 class="text-[14px] font-semibold text-[#111113] dark:text-[#E5E6EB]">全军团统一总控</h2>
            </div>
          </div>
          <button aria-label="关闭总控" class="rounded-md bg-[#F4F4F5] p-1.5 text-[#52525B] hover:bg-[#E5E6EB] dark:bg-[#1E1F24] dark:text-[#C9CDD4]" @click="emit('close')" title="关闭总控"><X class="h-4 w-4" /></button>
        </div>
        <div class="mt-3 flex items-center gap-2">
          <span class="shrink-0 text-[11px] text-[#8A8A93]">当前 Agent</span>
          <select v-model.number="selectedId" class="min-w-0 flex-1 rounded-md border border-[#EAEAEF] bg-white px-3 py-1.5 text-[12px] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#17181C] dark:text-[#E5E6EB]">
            <option :value="null" disabled>选择直连 Muse...</option>
            <option v-for="agent in directAgents" :key="agent.id" :value="agent.id">@{{ agent.handle }} · {{ agent.display_name }}</option>
          </select>
        </div>
      </header>

      <nav class="flex shrink-0 gap-4 overflow-x-auto border-b border-[#F1F1F3] px-4 dark:border-[#2A2A31]">
        <button v-for="item in tabs" :key="item.key" class="-mb-px inline-flex shrink-0 items-center gap-1 border-b-2 px-0.5 py-2 text-[12px] transition-colors" :class="tab === item.key ? 'border-[#18181B] font-medium text-[#111113] dark:border-[#F4F4F5] dark:text-[#F4F4F5]' : 'border-transparent text-[#8A8A93] hover:text-[#111113] dark:hover:text-[#E5E6EB]'" @click="tab = item.key">
          <component :is="item.icon" class="h-3.5 w-3.5" />{{ item.label }}
        </button>
      </nav>

      <div class="min-h-0 flex-1 overflow-y-auto px-4 py-3 feishu-scroll">
        <div v-if="loading && overview" class="mb-2 h-0.5 w-full overflow-hidden rounded-full bg-[#F1F1F3] dark:bg-[#2A2A31]"><div class="h-full w-1/3 animate-pulse rounded-full bg-[#18181B] dark:bg-[#F4F4F5]" /></div>
        <div v-if="loading && !overview" class="flex h-full items-center justify-center gap-2 text-[12px] text-[#8A8A93]"><Loader2 class="h-4 w-4 animate-spin" />正在汇总全军团状态...</div>
        <div v-else-if="!selectedId" class="flex h-full flex-col items-center justify-center gap-2 text-[12px] text-[#8A8A93]"><AlertTriangle class="h-7 w-7 opacity-60" />当前没有已登录的 Muse 直连 Agent</div>
        <div v-else-if="loadError" class="flex h-full flex-col items-center justify-center gap-2 px-4 text-center text-[12px] text-[#DC2626]">
          <AlertTriangle class="h-7 w-7 opacity-60" /><p class="break-words">{{ loadError }}</p>
          <button type="button" class="rounded-md border border-[#EAEAEF] px-3 py-1 text-[11px] text-[#52525B]" @click="loadOverview()">重试</button>
        </div>

        <section v-else-if="tab === 'model'" class="space-y-3">
          <FleetModelTab v-model:pending="modelInput" :model="overview?.model.data ?? null" :error="overview?.model.error" :busy="busy" :retrying="retrying === 'model'" @save="saveModel" @retry="retrySection('model')" />
          <FleetReasoningCard :key="selectedId" :agent-id="selectedId as number" @toast="paneToast" />
        </section>

        <section v-else-if="tab === 'skills'" class="space-y-2">
          <FleetSectionNotice v-if="overview?.skills.error" :message="overview.skills.error" :unsupported="overview.skills.unsupported" :retrying="retrying === 'skills'" @retry="retrySection('skills')" />
          <div v-if="overview?.skills.data?.length" class="divide-y divide-[#F1F1F3] dark:divide-[#2A2A31]">
            <div v-for="skill in overview?.skills.data ?? []" :key="skill.id" class="flex items-start justify-between gap-2 py-2.5">
              <div class="min-w-0">
                <p class="truncate text-[13px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ skill.name }}</p>
                <p class="line-clamp-2 text-[11px] text-[#8A8A93]">{{ skill.description || skill.id }}</p>
              </div>
              <button :disabled="!!busy" class="shrink-0 rounded-md border px-2 py-1 text-[11px] disabled:opacity-50" :class="skill.disabled ? 'border-[#EAEAEF] text-[#52525B] dark:border-[#34343C] dark:text-[#C9CDD4]' : 'border-[#2563EB] text-[#2563EB]'" @click="toggleSkill(skill)">{{ skill.disabled ? '已禁用' : '已启用' }}</button>
            </div>
          </div>
          <p v-if="!overview?.skills.data?.length && !overview?.skills.error" class="py-6 text-center text-[12px] text-[#8A8A93]">没有可用技能</p>
        </section>

        <section v-else-if="tab === 'connectors'" class="space-y-2">
          <FleetSectionNotice v-if="overview?.connectors.error" :message="overview.connectors.error" :retrying="retrying === 'connectors'" @retry="retrySection('connectors')" />
          <FleetConnectorsTab :key="selectedId" :agent-id="selectedId as number" v-model:query="connectorQuery" :connectors="overview?.connectors.data ?? []" @toast="paneToast" @changed="loadOverview" />
          <FleetCustomConnectorsPane :key="selectedId" :agent-id="selectedId as number" @toast="paneToast" />
        </section>

        <section v-else-if="tab === 'security'" class="space-y-3">
          <FleetSecurityTab :key="selectedId" :agent-id="selectedId as number" :section="overview?.egress ?? { data: null, error: null }" :retrying="retrying === 'egress'" @retry="retrySection('egress')" @toast="paneToast" />
        </section>

        <section v-else-if="tab === 'spaces'" class="space-y-3">
          <FleetSectionNotice v-if="overview?.spaces.error" :message="overview.spaces.error" :retrying="retrying === 'spaces'" @retry="retrySection('spaces')" />
          <div class="flex items-center gap-2">
            <select v-model="exportSlug" class="min-w-0 flex-1 rounded-md border border-[#EAEAEF] bg-white px-2 py-1.5 text-[11px] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#E5E6EB]">
              <option value="" disabled>选择要导出为 HTML 的 Space</option>
              <option v-for="space in overview?.spaces.data ?? []" :key="space.slug" :value="space.slug">{{ space.name }}</option>
            </select>
            <button :disabled="!exportSlug || !!busy" class="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1.5 text-[11px] text-[#52525B] hover:border-[#2563EB] hover:text-[#2563EB] disabled:opacity-40 dark:border-[#34343C] dark:text-[#C9CDD4]" @click="exportSpace(exportSlug)"><Download class="h-3 w-3" />导出</button>
          </div>
          <ArtifactsTabPane :key="selectedId" :agent-id="selectedId as number" :agent="selectedAgent" mode="spaces" :spaces="spaceCards" @toast="toast" />
        </section>

        <section v-else-if="tab === 'native'" class="space-y-3">
          <FleetNativeTabPane v-if="selectedAgent" :key="selectedAgent.id" :agent="selectedAgent" @toast="paneToast" />
          <SubagentsStatusPane v-if="selectedId" :agent-id="selectedId" />
          <BrowserTaskPane v-if="selectedId" :agent-id="selectedId" />
          <button v-if="selectedId" type="button" class="inline-flex h-10 items-center gap-1 rounded-lg border border-[#EAEAEF] px-3 text-[12px] text-[#52525B] hover:border-[#18181B] dark:border-[#34343C] dark:text-[#C9CDD4]" @click="feedOpen = true">信息流与播客</button>
          <FeedPodcastsModal v-if="selectedId && feedOpen" :agent-id="selectedId" :open="feedOpen" @close="feedOpen = false" />
          <p v-else class="py-6 text-center text-[12px] text-[#8A8A93]">先选择一个直连 Muse 的 Agent</p>
        </section>

        <section v-else-if="tab === 'ecosystem'" class="space-y-3">
          <MuseEcosystemPanel v-if="selectedId" :key="selectedId" :agent-id="selectedId" />
        </section>

        <section v-else class="space-y-2">
          <AgentDeviceVoicePane :key="selectedId" :agent-id="selectedId" :active="tab === 'device'" @toast="paneToast" />
        </section>
      </div>

      <footer class="flex shrink-0 items-center justify-between border-t border-[#F1F1F3] bg-[#F7F7F8] px-4 py-2 text-[11px] text-[#8A8A93] dark:border-[#2A2A31] dark:bg-[#17181C] dark:text-[#A9AEB8]">
        <span>{{ directAgents.length }} 个直连 Muse</span>
        <span :class="!loadError && !failedSections.length && overview?.ok ? 'text-[#10B981]' : 'text-[#DC2626]'">{{ loading ? '读取中…' : loadError ? '读取失败' : failedSections.length ? `异常：${failedSections.join('、')}` : overview?.ok ? '全部正常' : '存在异常项' }}</span>
      </footer>
    </aside>
  </div>
</template>
