<!-- 挂载点：AgentDetailPage 头部「信息流 / 播客」按钮｜props: agentId, open；emits: close -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Loader2, Search, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { museExtensionsApi } from '@/api/museExtensions'
import { useOverlayLayer } from '@/components/layout/overlayLayer'

type Rec = Record<string, unknown>

const props = defineProps<{ agentId: number; open: boolean }>()
const emit = defineEmits<{ (e: 'close'): void }>()
const dialogRoot = ref<HTMLElement | null>(null)
useOverlayLayer({ isOpen: () => props.open, root: () => dialogRoot.value, dismiss: () => emit('close') })

const tab = ref<'feed' | 'podcast'>('feed')
const loading = ref(false)
const gate = ref('')
const error = ref('')
const days = ref<Rec[]>([])
const query = ref('')
const searchUnits = ref<Rec[] | null>(null)
const unit = ref<Rec | null>(null)
const episodes = ref<Rec[]>([])
let loadSeq = 0

const editingTitle = computed(() => String(unit.value?.title ?? ''))

function errorText(err: unknown): string {
  if (err instanceof Error && err.message) return err.message
  return i18nText("agents.0383")
}

function setError(err: unknown, seq: number): void {
  if (seq !== loadSeq) return
  if (err instanceof ApiError && err.status === 403) gate.value = err.message
  else error.value = errorText(err)
}

function editions(day: Rec): Rec[] {
  return Array.isArray(day.editions) ? (day.editions as Rec[]) : []
}

function units(edition: Rec): Rec[] {
  return Array.isArray(edition.units) ? (edition.units as Rec[]) : []
}

async function loadFeed(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  gate.value = ''
  error.value = ''
  unit.value = null
  searchUnits.value = null
  try {
    const page = await museExtensionsApi.feedList(props.agentId, 10)
    if (seq !== loadSeq) return
    days.value = Array.isArray(page.days) ? (page.days as Rec[]) : []
  } catch (err: unknown) {
    setError(err, seq)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function loadEpisodes(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  gate.value = ''
  error.value = ''
  try {
    const page = await museExtensionsApi.podcastEpisodes(props.agentId)
    if (seq !== loadSeq) return
    episodes.value = Array.isArray(page.episodes) ? (page.episodes as Rec[]) : []
  } catch (err: unknown) {
    setError(err, seq)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function switchTab(next: 'feed' | 'podcast'): Promise<void> {
  tab.value = next
  if (next === 'podcast' && !episodes.value.length) await loadEpisodes()
}

async function runSearch(): Promise<void> {
  if (!query.value.trim()) return
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const page = await museExtensionsApi.feedSearch(props.agentId, query.value.trim())
    if (seq !== loadSeq) return
    searchUnits.value = Array.isArray(page.units) ? (page.units as Rec[]) : []
  } catch (err: unknown) {
    setError(err, seq)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function openUnit(unitId: string): Promise<void> {
  const seq = ++loadSeq
  const agentId = props.agentId
  try {
    const page = await museExtensionsApi.feedUnit(agentId, unitId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    unit.value = (page.unit ?? null) as Rec | null
  } catch (err: unknown) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    error.value = errorText(err)
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return
    if (tab.value === 'podcast') {
      if (!episodes.value.length) void loadEpisodes()
    } else if (!days.value.length) void loadFeed()
  },
  { immediate: true },
)
watch(() => props.agentId, () => {
  loadSeq += 1
  days.value = []
  episodes.value = []
  unit.value = null
  searchUnits.value = null
  gate.value = ''
  error.value = ''
  loading.value = false
  if (!props.open) return
  if (tab.value === 'podcast') void loadEpisodes()
  else void loadFeed()
})
</script>

<template>
<div v-if="open" ref="dialogRoot" :aria-label="$t('agents.0384')" class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-[2px] animate-fade" role="dialog" aria-modal="true" @click.self="emit('close')">
<div class="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-[#EAEAEF] bg-white text-[#18181B] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#EAEAEF] animate-popover">
      <header class="flex items-center justify-between border-b border-[#EAEAEF] px-4 py-3 dark:border-[#2A2A31]">
        <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">{{ $t('agents.0384') }}</h3>
        <button type="button" :title="$t('vm.0037')" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:hover:bg-[#1E1F24]" @click="emit('close')" :aria-label="$t('vm.0037')"><X class="h-4 w-4" /></button>
      </header>

      <div class="flex gap-1.5 border-b border-[#EAEAEF] px-4 py-2 dark:border-[#2A2A31]">
        <button type="button" class="h-10 rounded-lg px-3 text-[12px]" :class="tab === 'feed' ? 'bg-[#18181B] text-white dark:bg-[#EAEAEF] dark:text-[#111113]' : 'text-[#52525B]'" @click="switchTab('feed')">{{ $t('agents.0385') }}</button>
        <button type="button" class="h-10 rounded-lg px-3 text-[12px]" :class="tab === 'podcast' ? 'bg-[#18181B] text-white dark:bg-[#EAEAEF] dark:text-[#111113]' : 'text-[#52525B]'" @click="switchTab('podcast')">{{ $t('agents.0386') }}</button>
      </div>

      <div v-if="tab === 'feed'" class="flex gap-2 px-4 pt-3">
        <input v-model="query" type="search" :placeholder="$t('agents.0882')" class="h-10 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-3 text-[12px] outline-none dark:border-[#34343C]" @keyup.enter="runSearch" />
        <button type="button" class="flex h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[12px] text-white dark:bg-[#EAEAEF] dark:text-[#111113]" @click="runSearch"><Search class="h-3.5 w-3.5" />{{ $t('agents.0387') }}</button>
      </div>

      <div class="flex-1 overflow-y-auto px-4 py-3">
        <p v-if="loading" class="flex items-center gap-2 text-[12px] text-[#8A8A93]"><Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0332') }}</p>
        <p v-else-if="gate" class="rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">{{ $t('agents.0388') }}{{ gate }}</p>
        <p v-else-if="error" class="text-[12px] text-[#52525B]">{{ error }}</p>

        <template v-else-if="tab === 'feed'">
          <div v-if="unit" class="space-y-2">
            <button type="button" class="h-10 text-[12px] text-[#52525B]" @click="unit = null">{{ $t('agents.0389') }}</button>
            <h4 class="text-[14px] font-semibold text-[#111113] dark:text-[#EAEAEF]">{{ editingTitle }}</h4>
            <p class="text-[11px] text-[#8A8A93]">{{ unit.category }} · {{ unit.edition_local_date }}</p>
            <p class="whitespace-pre-wrap text-[12px] leading-5 text-[#52525B] dark:text-[#A9AEB8]">{{ unit.body_md }}</p>
          </div>
          <template v-else-if="searchUnits">
            <p v-if="!searchUnits.length" class="text-[12px] text-[#8A8A93]">{{ $t('agents.0390') }}</p>
            <ul v-else class="space-y-1">
              <li v-for="item in searchUnits" :key="String(item.unit_id)" class="rounded-lg border border-[#EAEAEF] px-3 py-2 dark:border-[#34343C]">
                <button type="button" class="flex min-h-10 w-full items-center text-left text-[12px] text-[#18181B] dark:text-[#EAEAEF]" @click="openUnit(String(item.unit_id))">{{ item.title || item.unit_id }}</button>
              </li>
            </ul>
          </template>
          <template v-else>
            <p v-if="!days.length" class="text-[12px] text-[#8A8A93]">{{ $t('agents.0391') }}</p>
            <div v-for="(day, di) in days" :key="di" class="mb-3">
              <p class="mb-1 text-[11px] text-[#8A8A93]">{{ day.local_date }}</p>
              <div v-for="(edition, ei) in editions(day)" :key="ei" class="mb-2">
                <p class="text-[11px] font-medium text-[#52525B]">{{ edition.title }}</p>
                <ul class="mt-1 space-y-1">
                  <li v-for="item in units(edition)" :key="String(item.unit_id)" class="rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] dark:border-[#34343C]">
                    <button type="button" class="flex min-h-10 w-full items-center text-left text-[#18181B] dark:text-[#EAEAEF]" @click="openUnit(String(item.unit_id))">{{ item.emoji }} {{ item.title }}</button>
                  </li>
                </ul>
              </div>
            </div>
          </template>
        </template>

        <template v-else>
          <p v-if="!episodes.length" class="text-[12px] text-[#8A8A93]">{{ $t('agents.0392') }}</p>
          <ul v-else class="space-y-1">
            <li v-for="(ep, i) in episodes" :key="i" class="rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] text-[#18181B] dark:border-[#34343C] dark:text-[#EAEAEF]">{{ ep.title || ep.slug || ep }}</li>
          </ul>
        </template>
      </div>
    </div>
  </div>
</template>
