<script setup lang="ts">import { t as i18nText } from '@/i18n'

import { computed, ref, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import { Cable, RefreshCw } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetControlApi, type FleetConnector } from '@/api/fleetControl'
import { fleetControlExtApi } from '@/api/fleetControlExt'
import ConnectorDetailDrawer from './ConnectorDetailDrawer.vue'

const props = defineProps<{ agentId: number; connectors: FleetConnector[]; query: string }>()
const emit = defineEmits<{
  (e: 'update:query', value: string): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
  (e: 'changed'): void
}>()

const showAll = ref(false)
const detailConnector = ref<FleetConnector | null>(null)
const busy = ref('')
watch(() => props.agentId, () => { detailConnector.value = null; busy.value = '' })
const queryInput = computed({ get: () => props.query, set: (value: string) => emit('update:query', value) })
const rows = computed(() => {
  const list = [...props.connectors]
  list.sort((x, y) => Number(y.connected || !!y.needs_reauth) - Number(x.connected || !!x.needs_reauth))
  const q = props.query.trim().toLowerCase()
  return list.filter((c) => (showAll.value || q || c.connected || c.needs_reauth) && (!q || `${c.name} ${c.id}`.toLowerCase().includes(q)))
})
const activeCount = computed(() => props.connectors.filter((c) => c.connected || c.needs_reauth).length)

function errText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

async function act(key: string, action: () => Promise<unknown>, success: string): Promise<void> {
  if (busy.value) return
  busy.value = key
  try {
    await action()
    emit('toast', { text: success, tone: 'success' })
    emit('changed')
  } catch (err) {
    emit('toast', { text: errText(err, i18nText("agents.0008")), tone: 'error' })
  } finally {
    busy.value = ''
  }
}

function reconnect(connector: FleetConnector, accountId?: string): void {
  const agentId = props.agentId
  void act('connector:' + connector.id + ':' + (accountId ?? ''), () => fleetControlApi.reconnect(agentId, connector.id, accountId), i18nText("agents.0435"))
}

async function openConnect(connector: FleetConnector): Promise<void> {
  if (busy.value) return
  const agentId = props.agentId
  busy.value = 'connector:' + connector.id + ':connect'
  try {
    const info = await fleetControlExtApi.connectInfo(agentId, connector.id)
    const url = String(info.connect_url ?? info.auth_url ?? info.url ?? info.install_url ?? '')
    if (url) window.open(url, '_blank', 'noopener')
    else emit('toast', { text: i18nText("agents.0436"), tone: 'info' })
  } catch (err) {
    emit('toast', { text: errText(err, i18nText("agents.0437")), tone: 'error' })
  } finally {
    busy.value = ''
  }
}

async function disconnectConnector(connector: FleetConnector): Promise<void> {
  if (!await confirmDialog(i18nText("agents.0438", { 0: connector.name }))) return
  const agentId = props.agentId
  void act('connector:' + connector.id + ':disconnect', () => fleetControlExtApi.disconnectConnector(agentId, connector.id), i18nText("agents.0439"))
}
</script>

<template>
  <div class="space-y-2">
    <div class="flex items-center gap-2">
      <input v-model="queryInput" :placeholder="$t('common.0301')" class="min-w-0 flex-1 rounded-md border border-[#EAEAEF] px-3 py-1.5 text-[12px] outline-none focus:border-[#2563EB] dark:border-[#34343C] dark:bg-[#111113] dark:text-[#E5E6EB]" />
      <button class="shrink-0 rounded-md border border-[#EAEAEF] px-2 py-1.5 text-[11px] text-[#52525B] hover:border-[#2563EB] dark:border-[#34343C] dark:text-[#C9CDD4]" @click="showAll = !showAll">{{ showAll ? $t('agents.0440') : $t('agents.0104') + connectors.length }}</button>
    </div>
    <p v-if="!query && !showAll" class="text-[11px] text-[#8A8A93]">{{ $t('agents.0441') }}{{ activeCount }}{{ $t('agents.0442') }}{{ connectors.length }}{{ $t('agents.0443') }}</p>

    <div v-if="rows.length" class="divide-y divide-[#F1F1F3] border-y border-[#F1F1F3] dark:divide-[#2A2A31] dark:border-[#2A2A31]">
      <div v-for="connector in rows" :key="connector.id" class="py-2.5">
        <div class="flex items-center justify-between gap-2">
          <div class="flex min-w-0 items-center gap-2">
            <img v-if="connector.icon_url" :src="connector.icon_url" alt="" class="h-5 w-5 shrink-0 rounded" referrerpolicy="no-referrer" loading="lazy" />
            <span class="h-2 w-2 shrink-0 rounded-full" :class="connector.connected ? 'bg-[#10B981]' : connector.needs_reauth ? 'bg-[#D97706]' : 'bg-[#C9CDD4]'" />
            <span class="truncate text-[13px] font-medium text-[#111113] dark:text-[#E5E6EB]">{{ connector.name }}</span>
            <span v-if="connector.transport === 'mcp'" class="shrink-0 rounded bg-[#F4F4F5] px-1 py-0.5 text-[10px] text-[#52525B] dark:bg-white/10 dark:text-[#A1A1AA]">MCP</span>
            <span class="shrink-0 text-[10px]" :class="connector.needs_reauth ? 'text-[#B45309]' : 'text-[#8A8A93]'">{{ connector.needs_reauth ? $t('agents.0444') : connector.connected ? $t('agents.0294') : $t('agents.0295') }}</span>
          </div>
          <div class="flex shrink-0 items-center gap-1.5">
            <button class="rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] hover:border-[#2563EB] dark:border-[#34343C] dark:text-[#C9CDD4]" @click="detailConnector = connector">{{ $t('agents.0230') }}</button>
            <button v-if="!connector.connected" :disabled="!!busy" class="inline-flex items-center gap-1 rounded-md bg-[#18181B] px-2 py-1 text-[11px] text-white hover:bg-[#27272A] disabled:opacity-40" @click="openConnect(connector)"><Cable class="h-3 w-3" />{{ $t('agents.0121') }}</button>
            <button v-if="connector.connected || connector.needs_reauth" :disabled="!!busy" class="inline-flex items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] hover:border-[#2563EB] hover:text-[#2563EB] disabled:opacity-40 dark:border-[#34343C] dark:text-[#C9CDD4]" @click="reconnect(connector)"><RefreshCw class="h-3 w-3" :class="{ 'animate-spin': busy.startsWith('connector:' + connector.id + ':') }" />{{ $t('agents.0445') }}</button>
            <button v-if="connector.connected" :disabled="!!busy" class="inline-flex items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#DC2626] hover:border-[#DC2626] disabled:opacity-40 dark:border-[#34343C]" @click="disconnectConnector(connector)">{{ $t('agents.0446') }}</button>
          </div>
        </div>
        <div v-for="account in connector.accounts" :key="account.id" class="mt-2 flex items-center justify-between gap-2 rounded-lg bg-[#F7F7F8] px-2 py-1.5 dark:bg-[#17181C]">
          <span class="truncate text-[11px] text-[#52525B] dark:text-[#C9CDD4]">{{ account.label }} · {{ account.status || (account.connected ? $t('agents.0294') : $t('agents.0295')) }}</span>
          <button :disabled="!!busy" class="shrink-0 text-[11px] text-[#2563EB] disabled:opacity-40" @click="reconnect(connector, account.id)">{{ $t('agents.0447') }}</button>
        </div>
      </div>
    </div>
    <p v-else class="py-6 text-center text-[12px] text-[#8A8A93]">{{ query ? $t('agents.0448') : $t('agents.0449') }}</p>
    <ConnectorDetailDrawer v-if="detailConnector" :agent-id="agentId" :connector-id="detailConnector.id" :connector-name="detailConnector.name" @close="detailConnector = null" />
  </div>
</template>
