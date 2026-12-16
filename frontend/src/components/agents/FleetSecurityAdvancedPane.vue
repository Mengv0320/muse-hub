<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { AlertTriangle, KeyRound, Loader2, RefreshCw, ShieldCheck, Trash2, UserX } from 'lucide-vue-next'
import { ApiError } from '@/api/client'
import { fleetControlExtApi, type FleetSecurityAdvanced } from '@/api/fleetControlExt'
import { describeFleetLoadFailure } from './fleetError'

const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const POLICY_LABELS: Record<string, string> = {
  auto_allow: '部分操作询问', always_ask: '每次操作都询问',
  allow: '直接允许', ask: '逐次询问', deny: '一律拒绝',
}
const MODE_LABELS: Record<string, string> = { full: '完整确认', standard: '标准确认', off: '关闭确认' }

const data = ref<FleetSecurityAdvanced | null>(null)
const loading = ref(false)
const failure = ref('')
const connectorDefault = ref('')
const networkDefault = ref('')
const hitlMode = ref('')
const savingDefaults = ref(false)
const pendingRevoke = ref('')
const pendingDelete = ref('')
const acting = ref('')
let loadSeq = 0
let actionSeq = 0

const defaults = computed(() => data.value?.permissions.data ?? null)
const policies = computed(() => defaults.value?.policies?.length ? defaults.value.policies : Object.keys(POLICY_LABELS))
const hitlModes = computed(() => defaults.value?.hitl_modes?.length ? defaults.value.hitl_modes : Object.keys(MODE_LABELS))
const grants = computed(() => data.value?.active_permissions.data ?? [])
const credentials = computed(() => data.value?.credentials.data ?? [])
const dirty = computed(
  () => !!defaults.value && (
    connectorDefault.value !== (defaults.value.connector_default || '') ||
    networkDefault.value !== (defaults.value.network_default || '') ||
    hitlMode.value !== (defaults.value.hitl_mode || '')
  ),
)

const policyLabel = (value: string) => POLICY_LABELS[value] ?? value
const modeLabel = (value: string) => MODE_LABELS[value] ?? value
const failureText = (err: unknown, fallback: string) => (err instanceof ApiError ? err.message : fallback)

function syncDefaults() {
  connectorDefault.value = defaults.value?.connector_default || ''
  networkDefault.value = defaults.value?.network_default || ''
  hitlMode.value = defaults.value?.hitl_mode || ''
}

async function load() {
  if (!props.agentId) return
  const agentId = props.agentId
  const seq = ++loadSeq
  loading.value = true
  failure.value = ''
  pendingRevoke.value = ''
  pendingDelete.value = ''
  try {
    const next = await fleetControlExtApi.securityAdvanced(agentId)
    if (seq !== loadSeq || props.agentId !== agentId) return
    data.value = next
    syncDefaults()
  } catch (err) {
    if (seq !== loadSeq || props.agentId !== agentId) return
    data.value = null
    failure.value = describeFleetLoadFailure(err)
  } finally {
    if (seq === loadSeq) loading.value = false
  }
}

async function saveDefaults() {
  const current = defaults.value
  if (!current) return
  const agentId = props.agentId
  const seq = ++actionSeq
  const nextConnector = connectorDefault.value
  const nextNetwork = networkDefault.value
  const nextHitl = hitlMode.value
  const permPatch: Record<string, string> = {}
  if (nextConnector !== (current.connector_default || '')) permPatch.connector_default = nextConnector
  if (nextNetwork !== (current.network_default || '')) permPatch.network_default = nextNetwork
  const hitlChanged = nextHitl !== (current.hitl_mode || '')
  savingDefaults.value = true
  try {
    if (Object.keys(permPatch).length) {
      await fleetControlExtApi.updatePermissionDefaults(agentId, permPatch)
    }
    if (seq !== actionSeq || props.agentId !== agentId) return
    if (hitlChanged) {
      await fleetControlExtApi.updateHitlMode(agentId, nextHitl)
    }
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: '安全策略已更新', tone: 'success' })
    await load()
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: failureText(err, '更新安全策略失败'), tone: 'error' })
  } finally {
    if (seq === actionSeq) savingDefaults.value = false
  }
}

async function revoke(permissionId: string) {
  const agentId = props.agentId
  const seq = ++actionSeq
  acting.value = `revoke:${permissionId}`
  try {
    await fleetControlExtApi.revokePermission(agentId, permissionId)
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: '已撤销该长期授权', tone: 'success' })
    pendingRevoke.value = ''
    await load()
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: failureText(err, '撤销授权失败'), tone: 'error' })
  } finally {
    if (seq === actionSeq) acting.value = ''
  }
}

async function removeCredential(name: string) {
  const agentId = props.agentId
  const seq = ++actionSeq
  acting.value = `credential:${name}`
  try {
    await fleetControlExtApi.deleteCredential(agentId, name)
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: '已清理该凭据', tone: 'success' })
    pendingDelete.value = ''
    await load()
  } catch (err) {
    if (seq !== actionSeq || props.agentId !== agentId) return
    emit('toast', { text: failureText(err, '清理凭据失败'), tone: 'error' })
  } finally {
    if (seq === actionSeq) acting.value = ''
  }
}

function resetForAgent(): void {
  data.value = null
  failure.value = ''
  connectorDefault.value = ''
  networkDefault.value = ''
  hitlMode.value = ''
  pendingRevoke.value = ''
  pendingDelete.value = ''
  acting.value = ''
  savingDefaults.value = false
}

onMounted(load)
watch(() => props.agentId, () => {
  loadSeq += 1
  actionSeq += 1
  loading.value = false
  resetForAgent()
  void load()
})
</script>

<template>
  <div class="space-y-3">
    <div class="flex items-center justify-between gap-2">
      <h3 class="text-[13px] font-semibold text-[#111113] dark:text-[#E5E6EB]">高级安全设置</h3>
      <button type="button" class="inline-flex items-center gap-1 text-[11px] text-[#52525B] hover:text-[#2563EB] dark:text-[#A9AEB8]" :disabled="loading" @click="load">
        <RefreshCw class="h-3 w-3" :class="{ 'animate-spin': loading }" />刷新
      </button>
    </div>

    <p v-if="failure" class="flex items-start gap-1.5 rounded-lg bg-[#FEF2F2] px-3 py-2 text-[11px] text-[#DC2626] dark:bg-[#2A1A1A]">
      <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" />{{ failure }}
    </p>

    <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-center gap-2">
        <ShieldCheck class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />
        <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">默认权限策略</h4>
      </div>
      <p v-if="data?.permissions.error" class="mt-2 text-[11px] text-[#DC2626]">{{ data.permissions.error }}</p>
      <p v-if="defaults" class="mt-2 break-words text-[11px] text-[#8A8A93]">已生效：连接器 {{ policyLabel(defaults.connector_default) }} · 网络 {{ policyLabel(defaults.network_default) }} · 人工确认 {{ modeLabel(defaults.hitl_mode) }}</p>
      <div v-if="defaults" class="mt-3 grid gap-3 sm:grid-cols-3">
        <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">连接器默认
          <select v-model="connectorDefault" class="mt-1 w-full rounded-lg border border-[#EAEAEF] bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]">
            <option v-for="policy in policies" :key="policy" :value="policy">{{ policyLabel(policy) }}</option>
          </select>
        </label>
        <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">网络默认
          <select v-model="networkDefault" class="mt-1 w-full rounded-lg border border-[#EAEAEF] bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]">
            <option v-for="policy in policies" :key="policy" :value="policy">{{ policyLabel(policy) }}</option>
          </select>
        </label>
        <label class="block text-[11px] text-[#52525B] dark:text-[#A9AEB8]">人工确认模式
          <select v-model="hitlMode" class="mt-1 w-full rounded-lg border border-[#EAEAEF] bg-white px-2 py-1.5 text-[12px] text-[#111113] dark:border-[#2A2A31] dark:bg-[#1E1F24] dark:text-[#E5E6EB]">
            <option v-for="mode in hitlModes" :key="mode" :value="mode">{{ modeLabel(mode) }}</option>
          </select>
        </label>
      </div>
      <p v-else class="mt-3 text-[11px] text-[#8A8A93]">尚未读取到已生效策略</p>
      <p v-if="dirty" class="mt-2 break-words text-[11px] text-[#B45309]">待保存（尚未生效）：连接器 {{ policyLabel(connectorDefault) }} · 网络 {{ policyLabel(networkDefault) }} · 人工确认 {{ modeLabel(hitlMode) }}</p>
      <div class="mt-3 flex flex-wrap items-center justify-end gap-2">
        <button v-if="dirty" type="button" class="rounded-lg border border-[#EAEAEF] px-3 py-1.5 text-[11px] text-[#52525B] disabled:opacity-50 dark:border-[#2A2A31] dark:text-[#A9AEB8]" :disabled="savingDefaults" @click="syncDefaults">还原</button>
        <button type="button" data-testid="save-defaults" class="inline-flex items-center gap-1 rounded-lg bg-[#18181B] px-3 py-1.5 text-[11px] font-medium text-white disabled:opacity-50" :disabled="savingDefaults || !dirty" @click="saveDefaults">
          <Loader2 v-if="savingDefaults" class="h-3 w-3 animate-spin" />保存策略
        </button>
      </div>
    </section>

    <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-center gap-2">
        <KeyRound class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />
        <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">已生效的长期授权</h4>
        <span class="text-[11px] text-[#8A8A93]">共 {{ grants.length }} 条</span>
      </div>
      <p v-if="data?.active_permissions.error" class="mt-2 text-[11px] text-[#DC2626]">{{ data.active_permissions.error }}</p>
      <p v-else-if="!data?.active_permissions.data" class="mt-2 text-[11px] text-[#8A8A93]">未读取到授权数据。</p>
      <p v-else-if="!grants.length" class="mt-2 text-[11px] text-[#8A8A93]">暂无长期授权，所有敏感操作都会逐次确认。</p>
      <ul v-else class="mt-2 divide-y divide-[#F1F1F3] dark:divide-[#2A2A31]">
        <li v-for="grant in grants" :key="grant.permission_id" class="flex items-center justify-between gap-2 py-2">
          <div class="min-w-0">
            <p class="truncate text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ grant.label || '长期授权' }}<span class="ml-1 text-[11px] text-[#8A8A93]">{{ grant.scope }}</span></p>
            <p class="text-[11px] text-[#8A8A93]">{{ grant.kind || '未知类型' }} · {{ grant.lifetime || '长期' }}</p>
          </div>
          <div v-if="pendingRevoke === grant.permission_id" class="flex shrink-0 items-center gap-1">
            <button type="button" class="rounded-md bg-[#DC2626] px-2 py-1 text-[11px] text-white disabled:opacity-50" :disabled="acting === `revoke:${grant.permission_id}`" @click="revoke(grant.permission_id)">确认撤销</button>
            <button type="button" class="rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" @click="pendingRevoke = ''">取消</button>
          </div>
          <button v-else type="button" class="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#DC2626] dark:border-[#2A2A31]" @click="pendingRevoke = grant.permission_id">
            <UserX class="h-3 w-3" />撤销
          </button>
        </li>
      </ul>
    </section>

    <section class="rounded-xl border border-[#EAEAEF] bg-white p-4 dark:border-[#2A2A31] dark:bg-[#17181C]">
      <div class="flex items-center gap-2">
        <KeyRound class="h-4 w-4 text-[#2563EB] dark:text-[#60A5FA]" />
        <h4 class="text-[12px] font-semibold text-[#111113] dark:text-[#E5E6EB]">凭据保险库</h4>
      </div>
      <p class="mt-1 text-[11px] leading-5 text-[#8A8A93] dark:text-[#A9AEB8]">仅展示域名元数据，不暴露密钥。</p>
      <p v-if="data?.credentials.error" class="mt-1 text-[11px] text-[#DC2626]">{{ data.credentials.error }}</p>
      <p v-else-if="!data?.credentials.data" class="mt-1 text-[11px] text-[#8A8A93]">未读取到凭据数据。</p>
      <p v-else-if="!credentials.length" class="mt-1 text-[11px] text-[#8A8A93]">暂未保存任何凭据。</p>
      <ul v-else class="mt-2 divide-y divide-[#F1F1F3] dark:divide-[#2A2A31]">
        <li v-for="credential in credentials" :key="credential.name" class="flex items-center justify-between gap-2 py-2">
          <div class="min-w-0">
            <p class="truncate text-[12px] text-[#111113] dark:text-[#E5E6EB]">{{ credential.name }}</p>
            <p class="truncate text-[11px] text-[#8A8A93]">{{ credential.domains.join('、') || '未记录域名' }} · {{ credential.source || '未知来源' }}</p>
          </div>
          <div v-if="pendingDelete === credential.name" class="flex shrink-0 items-center gap-1">
            <button type="button" class="rounded-md bg-[#DC2626] px-2 py-1 text-[11px] text-white disabled:opacity-50" :disabled="acting === `credential:${credential.name}`" @click="removeCredential(credential.name)">确认清理</button>
            <button type="button" class="rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" @click="pendingDelete = ''">取消</button>
          </div>
          <button v-else type="button" class="inline-flex shrink-0 items-center gap-1 rounded-md border border-[#EAEAEF] px-2 py-1 text-[11px] text-[#52525B] dark:border-[#2A2A31] dark:text-[#A9AEB8]" @click="pendingDelete = credential.name">
            <Trash2 class="h-3 w-3" />清理
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>
