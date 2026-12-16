<!-- 挂载点：FleetConnectorsTab.vue 连接器详情的侧滑抽屉｜props: agentId, connectorId, connectorName；emits: close -->
<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Loader2, RefreshCw, ShieldCheck, Webhook, X } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { museExtensionsApi } from '@/api/museExtensions'

const props = defineProps<{ agentId: number; connectorId: string; connectorName?: string }>()
const emit = defineEmits<{ (e: 'close'): void }>()

const loading = ref(false)
const gate = ref('')
const error = ref('')
const sections = ref<unknown[]>([])
const sources = ref<unknown[]>([])
const supportsMultiple = ref(false)
const accounts = ref<unknown[]>([])
let loadSeq = 0

const title = computed(() => props.connectorName || props.connectorId || i18nText("agents.0330"))

function pretty(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2).slice(0, 1200)
  } catch {
    return String(value)
  }
}

function errorText(err: unknown): string {
  if (err instanceof Error && err.message) return err.message
  return i18nText("agents.0331")
}

async function load(): Promise<void> {
  const seq = ++loadSeq
  loading.value = true
  gate.value = ''
  error.value = ''
  try {
    const [permission, hook, account] = await Promise.all([
      museExtensionsApi.connectorPermissions(props.agentId, props.connectorId),
      museExtensionsApi.connectorWebhooks(props.agentId, props.connectorId),
      museExtensionsApi.connectorAccounts(props.agentId, props.connectorId).catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) return { supports_multiple_accounts: false, accounts: [] }
        throw err
      }),
    ])
    if (seq !== loadSeq) return
    sections.value = Array.isArray(permission.sections) ? permission.sections : []
    sources.value = Array.isArray(hook.sources) ? hook.sources : []
    supportsMultiple.value = Boolean(account.supports_multiple_accounts)
    accounts.value = Array.isArray(account.accounts) ? account.accounts : []
  } catch (err: unknown) {
    if (seq !== loadSeq) return
    if (err instanceof ApiError && err.status === 403) gate.value = err.message
    else error.value = errorText(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

watch(() => [props.agentId, props.connectorId], load, { immediate: true })

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="fixed inset-0 z-50 flex justify-end bg-black/30" role="dialog" aria-modal="true" @click.self="emit('close')">
  <aside class="flex h-full w-full max-w-md flex-col border-l border-[#EAEAEF] bg-white text-[#18181B] dark:border-[#2A2A31] dark:bg-[#111113] dark:text-[#EAEAEF]">
    <header class="flex items-center justify-between gap-2 border-b border-[#EAEAEF] px-4 py-3 dark:border-[#2A2A31]">
      <div class="min-w-0">
        <p class="truncate text-[13px] font-semibold text-[#111113] dark:text-[#EAEAEF]">{{ title }}</p>
        <p class="truncate text-[11px] text-[#8A8A93]">{{ connectorId }}</p>
      </div>
      <div class="flex shrink-0 items-center gap-1">
        <button type="button" :title="$t('agents.0162')" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="load" :aria-label="$t('agents.0162')">
          <RefreshCw class="h-4 w-4" />
        </button>
        <button type="button" :title="$t('vm.0037')" class="flex h-10 w-10 items-center justify-center rounded-lg text-[#52525B] hover:bg-[#F4F4F5] dark:text-[#A9AEB8] dark:hover:bg-[#1E1F24]" @click="emit('close')" :aria-label="$t('vm.0037')">
          <X class="h-4 w-4" />
        </button>
      </div>
    </header>

    <div v-if="loading" class="flex items-center gap-2 px-4 py-6 text-[12px] text-[#8A8A93]">
      <Loader2 class="h-4 w-4 animate-spin" />{{ $t('agents.0332') }}</div>
    <div v-else-if="gate" class="mx-4 mt-4 rounded-lg border border-[#EAEAEF] bg-[#F4F4F5] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">
      <p class="font-medium text-[#111113] dark:text-[#EAEAEF]">{{ $t('agents.0333') }}</p>
      <p class="mt-1">{{ gate }}</p>
    </div>
    <div v-else-if="error" class="mx-4 mt-4 rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] text-[#52525B]">{{ $t('agents.0334') }}{{ error }}
    </div>

    <div v-else class="flex-1 space-y-5 overflow-y-auto px-4 py-4">
      <section>
        <h3 class="mb-2 flex items-center gap-1.5 text-[12px] font-semibold text-[#18181B] dark:text-[#EAEAEF]">
          <ShieldCheck class="h-3.5 w-3.5" />{{ $t('agents.0335') }}{{ sections.length }}）
        </h3>
        <div v-if="sections.length" class="space-y-2">
          <pre v-for="(section, index) in sections" :key="index" class="overflow-x-auto rounded-lg border border-[#EAEAEF] bg-[#FAFAFA] p-2 text-[11px] leading-4 text-[#52525B] dark:border-[#34343C] dark:bg-[#1E1F24]">{{ pretty(section) }}</pre>
        </div>
        <p v-else class="text-[12px] text-[#8A8A93]">{{ $t('agents.0336') }}</p>
      </section>

      <section>
        <h3 class="mb-2 flex items-center gap-1.5 text-[12px] font-semibold text-[#18181B] dark:text-[#EAEAEF]">
          <Webhook class="h-3.5 w-3.5" />{{ $t('agents.0337') }}{{ sources.length }}）
        </h3>
        <ul v-if="sources.length" class="space-y-1 text-[12px] text-[#52525B] dark:text-[#A9AEB8]">
          <li v-for="(source, index) in sources" :key="index" class="truncate rounded border border-[#EAEAEF] px-2 py-1 dark:border-[#34343C]">{{ typeof source === 'string' ? source : pretty(source) }}</li>
        </ul>
        <p v-else class="text-[12px] text-[#8A8A93]">{{ $t('agents.0338') }}</p>
      </section>

      <section>
        <h3 class="mb-2 text-[12px] font-semibold text-[#18181B] dark:text-[#EAEAEF]">{{ $t('agents.0339') }}</h3>
        <p v-if="!supportsMultiple" class="rounded-lg border border-[#EAEAEF] px-3 py-2 text-[12px] text-[#52525B] dark:border-[#34343C] dark:text-[#A9AEB8]">{{ $t('agents.0340') }}</p>
        <p v-else-if="!accounts.length" class="text-[12px] text-[#8A8A93]">{{ $t('agents.0341') }}</p>
        <ul v-else class="space-y-1 text-[12px] text-[#52525B] dark:text-[#A9AEB8]">
          <li v-for="(account, index) in accounts" :key="index" class="truncate rounded border border-[#EAEAEF] px-2 py-1 dark:border-[#34343C]">{{ typeof account === 'string' ? account : pretty(account) }}</li>
        </ul>
      </section>
    </div>
  </aside>
  </div>
</template>
