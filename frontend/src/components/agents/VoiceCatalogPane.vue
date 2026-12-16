<!-- 挂载点：VoiceSettingsSection.vue（Agent 语音设置）｜props: agentId；无 emits -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { Loader2, RefreshCw, Search, Volume2 } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { museExtensionsApi } from '@/api/museExtensions'
import ListPager from '@/components/shared/ListPager.vue'

type Voice = Record<string, unknown>

const props = defineProps<{ agentId: number }>()

const loading = ref(false)
const gate = ref('')
const error = ref('')
const voices = ref<Voice[]>([])
const active = ref<Voice | null>(null)
const customVoices = ref<Voice[]>([])
const genderOptions = ref<string[]>([])
const query = ref('')
const gender = ref('')
const pageNo = ref(1)
const total = ref(0)
const pageSize = 20
let loadSeq = 0

const activeVoiceId = computed(() => String(active.value?.voice_id ?? ''))
const activeVoiceName = computed(() => String(active.value?.voice_name ?? ''))
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function errorText(err: unknown): string {
  if (err instanceof Error && err.message) return err.message
  return i18nText("agents.0839")
}

function toggleGender(value: string): void {
  gender.value = gender.value === value ? '' : value
  pageNo.value = 1
  void loadCatalog()
}

async function loadCatalog(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  error.value = ''
  try {
    const page = await museExtensionsApi.voiceCatalog(props.agentId, {
      source: 'library',
      query: query.value || undefined,
      gender: gender.value ? [gender.value] : undefined,
      limit: pageSize,
      offset: (pageNo.value - 1) * pageSize,
    })
    if (seq !== loadSeq) return
    voices.value = Array.isArray(page.voices) ? (page.voices as Voice[]) : []
    total.value = Number(page.total ?? voices.value.length) || voices.value.length
  } catch (err: unknown) {
    if (seq !== loadSeq) return
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function loadAll(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  gate.value = ''
  error.value = ''
  pageNo.value = 1
  try {
    const [page, filters, activePage, custom] = await Promise.all([
      museExtensionsApi.voiceCatalog(props.agentId, { source: 'library', limit: 20 }),
      museExtensionsApi.voiceCatalogFilters(props.agentId),
      museExtensionsApi.voiceActive(props.agentId),
      museExtensionsApi.voiceCustomVoices(props.agentId),
    ])
    if (seq !== loadSeq) return
    voices.value = Array.isArray(page.voices) ? (page.voices as Voice[]) : []
    total.value = Number(page.total ?? voices.value.length) || voices.value.length
    const options = (filters.filter_options ?? {}) as Record<string, unknown>
    genderOptions.value = Array.isArray(options.gender) ? (options.gender as string[]) : []
    active.value = (activePage ?? null) as Voice | null
    customVoices.value = Array.isArray(custom.voices) ? (custom.voices as Voice[]) : []
  } catch (err: unknown) {
    if (seq !== loadSeq) return
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

function goPage(delta: number): void {
  pageNo.value = Math.min(pageCount.value, Math.max(1, pageNo.value + delta))
  void loadCatalog()
}

watch(() => props.agentId, () => {
  voices.value = []
  active.value = null
  customVoices.value = []
  genderOptions.value = []
  gate.value = ''
  error.value = ''
  pageNo.value = 1
  total.value = 0
  void loadAll()
}, { immediate: true })
</script>

<template>
  <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 text-[#18181B] dark:border-[#2A2A31] dark:bg-[#111113] dark:text-[#EAEAEF]">
    <header class="mb-3 flex items-center justify-between gap-2">
      <h3 class="flex items-center gap-1.5 text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">
        <Volume2 class="h-4 w-4" />{{ $t('agents.0840') }}</h3>
      <button type="button" :title="$t('common.0743')" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="loadAll" :aria-label="$t('common.0743')">
        <RefreshCw class="h-4 w-4" />
      </button>
    </header>

    <div v-if="gate" class="rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">
      <p class="font-medium text-[#111113] dark:text-[#EAEAEF]">{{ $t('agents.0841') }}</p>
      <p class="mt-1">{{ gate }}</p>
    </div>
    <p v-else-if="error" class="text-[12px] text-[#52525B]">{{ $t('agents.0334') }}{{ error }}</p>

    <template v-else>
      <div v-if="activeVoiceId" class="mb-3 rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] dark:border-[#34343C]">
        <p class="text-[#8A8A93]">{{ $t('agents.0073') }}</p>
        <p class="font-medium text-[#111113] dark:text-[#EAEAEF]">{{ activeVoiceName || $t('agents.0842') }}</p>
        <p class="mt-1 break-all font-mono text-[11px] text-[#52525B] dark:text-[#A9AEB8]">voice_id：{{ activeVoiceId }}</p>
        <p class="mt-1 text-[11px] text-[#8A8A93]">{{ $t('agents.0843') }}</p>
      </div>

      <div class="mb-3 flex flex-wrap items-center gap-2">
        <input v-model="query" type="search" :placeholder="$t('common.0778')" class="h-10 min-w-0 flex-1 rounded-lg border border-[#EAEAEF] bg-transparent px-3 text-[12px] outline-none placeholder:text-[#8A8A93] focus:border-[#52525B] dark:border-[#34343C]" @keyup.enter="pageNo = 1; loadCatalog()" />
        <button type="button" class="flex h-10 items-center gap-1 rounded-lg bg-[#18181B] px-3 text-[12px] text-white dark:bg-[#EAEAEF] dark:text-[#111113]" @click="pageNo = 1; loadCatalog()">
          <Search class="h-3.5 w-3.5" />{{ $t('agents.0387') }}</button>
      </div>

      <div v-if="genderOptions.length" class="mb-3 flex flex-wrap gap-1.5">
        <button v-for="option in genderOptions" :key="option" type="button" class="h-10 rounded-full border px-3 text-[11px]" :class="gender === option ? 'border-[#18181B] bg-[#18181B] text-white dark:border-[#EAEAEF] dark:bg-[#EAEAEF] dark:text-[#111113]' : 'border-[#EAEAEF] text-[#52525B] dark:border-[#34343C] dark:text-[#A9AEB8]'" @click="toggleGender(option)">
          {{ option }}
        </button>
      </div>

      <div v-if="loading" class="flex items-center gap-2 py-4 text-[12px] text-[#8A8A93]">
        <Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0332') }}</div>
      <p v-else-if="!voices.length" class="py-2 text-[12px] text-[#8A8A93]">{{ $t('agents.0844') }}</p>
      <ul v-else class="grid gap-2 sm:grid-cols-2">
        <li v-for="voice in voices" :key="String(voice.id)" class="rounded-lg border border-[#EAEAEF] px-3 py-2 dark:border-[#34343C]">
          <div class="flex items-center justify-between gap-2">
            <span class="truncate text-[12px] font-medium text-[#111113] dark:text-[#EAEAEF]">{{ voice.name }}</span>
            <span v-if="voice.is_selected" class="shrink-0 rounded-full bg-[#EAEAEF] px-2 text-[10px] text-[#52525B]">{{ $t('agents.0845') }}</span>
          </div>
          <p class="mt-1 line-clamp-2 text-[11px] text-[#8A8A93]">{{ voice.description || $t('agents.0846') }}</p>
          <p class="mt-1 truncate font-mono text-[10px] text-[#52525B]">{{ $t('agents.0847') }}{{ voice.id }}</p>
          <p class="truncate text-[10px] text-[#8A8A93]">{{ [voice.gender, voice.accent, voice.tone].filter(Boolean).join(' · ') }}</p>
        </li>
      </ul>
      <ListPager :page="pageNo" :pages="pageCount" @prev="goPage(-1)" @next="goPage(1)" />

      <p class="mt-3 text-[11px] text-[#8A8A93]">{{ $t('agents.0848') }}{{ customVoices.length }}</p>
    </template>
  </section>
</template>
