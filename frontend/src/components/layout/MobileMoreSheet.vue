<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { confirmDialog } from '@/composables/useConfirm'
import {
  BrainCircuit, Gauge, Gift, Image, LogOut, Mail, Monitor, Moon,
  Settings, SlidersHorizontal, Sparkles, Sun, Users, X,
} from 'lucide-vue-next'
import { themeLabel, useTheme } from '@/composables/useTheme'
import AgentQuotaCenter from '@/components/agents/AgentQuotaCenter.vue'
import AgentInviteCenter from '@/components/agents/AgentInviteCenter.vue'
import FleetControlDrawer from '@/components/agents/FleetControlDrawer.vue'
import FleetEmailInboxModal from '@/components/agents/FleetEmailInboxModal.vue'
import FleetGalleryModal from '@/components/agents/FleetGalleryModal.vue'
import FleetMemoryModal from '@/components/agents/FleetMemoryModal.vue'
import FleetProfileModal from '@/components/agents/FleetProfileModal.vue'
import type { AgentOut } from '@/types/muse'
import { useMobileLayer, useOverlayLayer } from '@/components/layout/overlayLayer'

const props = defineProps<{ open: boolean; agents: AgentOut[] }>()
const emit = defineEmits<{
  (e: 'close'): void
  (e: 'selectNav', section: 'roles'): void
  (e: 'openSettings'): void
  (e: 'logout'): void
  (e: 'toast', payload: { text: string; tone: 'info' | 'success' | 'error' }): void
}>()

const { theme, cycleTheme } = useTheme()
const activePanel = ref<'' | 'quota' | 'invite' | 'fleet' | 'memory' | 'gallery' | 'email' | 'control'>('')
const rootRef = ref<HTMLElement | null>(null)
const panelRef = ref<HTMLElement | null>(null)
const isMobile = useMobileLayer()

useOverlayLayer({
  isOpen: () => props.open,
  enabled: isMobile,
  root: () => rootRef.value,
  dismiss: () => emit('close'),
})

watch(
  () => props.open,
  (open) => {
    if (open) nextTick(() => panelRef.value?.focus({ preventScroll: true }))
  },
)

function openPanel(panel: typeof activePanel.value) {
  emit('close')
  activePanel.value = panel
}

async function requestLogout() {
  if (!await confirmDialog('确认退出当前登录？退出后需要重新输入密码。')) return
  emit('close')
  emit('logout')
}
</script>

<template>
  <div v-if="open" ref="rootRef" class="md:hidden fixed inset-0 z-[70]">
    <div class="absolute inset-0 bg-black/40 backdrop-blur-[1px]" @click="emit('close')" />
    <section
      ref="panelRef"
      role="dialog"
      aria-modal="true"
      aria-label="更多"
      tabindex="-1"
      class="absolute inset-x-0 bottom-0 max-h-[85dvh] rounded-t-2xl border-t border-[#EAEAEF] bg-white shadow-2xl safe-bottom flex flex-col overflow-hidden animate-sheet focus:outline-none"
    >
      <div class="flex justify-center pt-2 pb-1 shrink-0"><span class="w-9 h-1 rounded-full bg-[#E4E4E8]" /></div>
      <header class="flex items-center justify-between px-4 h-11 border-b border-[#EAEAEF] shrink-0">
        <h2 class="text-[15px] font-semibold text-[#111113]">军团工具与设置</h2>
        <button class="w-10 h-10 -mr-2 flex items-center justify-center rounded-lg text-[#52525B] pressable" aria-label="关闭" @click="emit('close')" title="关闭">
          <X class="w-4 h-4" />
        </button>
      </header>
      <div class="flex-1 overflow-y-auto feishu-scroll p-3 space-y-3">
        <div class="grid grid-cols-2 gap-2">
          <button class="min-h-[52px] px-3 py-2.5 rounded-xl bg-[#FAFAFB] border border-[#EAEAEF] flex items-center gap-2.5 text-left pressable active:bg-[#F4F4F5]" @click="openPanel('control')">
            <SlidersHorizontal class="w-4 h-4 text-[#52525B] shrink-0" />
            <div class="min-w-0"><div class="text-[13px] font-medium text-[#111113] truncate">全军团总控</div><div class="text-[10px] text-[#8A8A93] truncate">模型 / 防火墙</div></div>
          </button>
          <button class="min-h-[52px] px-3 py-2.5 rounded-xl bg-[#FAFAFB] border border-[#EAEAEF] flex items-center gap-2.5 text-left pressable active:bg-[#F4F4F5]" @click="openPanel('gallery')">
            <Image class="w-4 h-4 text-[#52525B] shrink-0" />
            <div class="min-w-0"><div class="text-[13px] font-medium text-[#111113] truncate">作品墙</div><div class="text-[10px] text-[#8A8A93] truncate">图 / 视频 / 产物</div></div>
          </button>
          <button class="min-h-[52px] px-3 py-2.5 rounded-xl bg-[#FAFAFB] border border-[#EAEAEF] flex items-center gap-2.5 text-left pressable active:bg-[#F4F4F5]" @click="openPanel('email')">
            <Mail class="w-4 h-4 text-[#52525B] shrink-0" />
            <div class="min-w-0"><div class="text-[13px] font-medium text-[#111113] truncate">军团邮箱</div><div class="text-[10px] text-[#8A8A93] truncate">收件 / 验证码</div></div>
          </button>
          <button class="min-h-[52px] px-3 py-2.5 rounded-xl bg-[#FAFAFB] border border-[#EAEAEF] flex items-center gap-2.5 text-left pressable active:bg-[#F4F4F5]" @click="openPanel('memory')">
            <BrainCircuit class="w-4 h-4 text-[#52525B] shrink-0" />
            <div class="min-w-0"><div class="text-[13px] font-medium text-[#111113] truncate">记忆联搜</div><div class="text-[10px] text-[#8A8A93] truncate">跨 Muse 检索</div></div>
          </button>
        </div>

        <div class="rounded-xl border border-[#EAEAEF] bg-[#FAFAFB] divide-y divide-[#F1F1F2] overflow-hidden">
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="emit('close'); emit('selectNav', 'roles')">
            <Sparkles class="w-[18px] h-[18px] text-[#52525B]" />角色与剧本库
          </button>
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="openPanel('quota')">
            <Gauge class="w-[18px] h-[18px] text-[#52525B]" />额度总览
          </button>
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="openPanel('fleet')">
            <Users class="w-[18px] h-[18px] text-[#52525B]" />全军团档案
          </button>
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="openPanel('invite')">
            <Gift class="w-[18px] h-[18px] text-[#52525B]" />邀请码中心
          </button>
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="cycleTheme">
            <Moon v-if="theme === 'dark'" class="w-[18px] h-[18px] text-[#52525B]" />
            <Sun v-else-if="theme === 'light'" class="w-[18px] h-[18px] text-[#52525B]" />
            <Monitor v-else class="w-[18px] h-[18px] text-[#52525B]" />
            外观主题：{{ themeLabel(theme) }}
          </button>
          <button class="w-full min-h-[46px] px-3.5 flex items-center gap-3 text-[14px] text-[#111113] active:bg-[#F4F4F5]" @click="emit('close'); emit('openSettings')">
            <Settings class="w-[18px] h-[18px] text-[#52525B]" />系统设置
          </button>
        </div>

        <button class="w-full min-h-[46px] px-3.5 rounded-xl border border-[#FECACA] bg-white flex items-center justify-center gap-2 text-[14px] font-medium text-[#DC2626] active:bg-[#FEF2F2]" @click="requestLogout">
          <LogOut class="w-[18px] h-[18px]" />退出登录
        </button>
      </div>
    </section>
  </div>
  <AgentQuotaCenter :open="activePanel === 'quota'" @close="activePanel = ''" />
  <AgentInviteCenter :open="activePanel === 'invite'" @close="activePanel = ''" />
  <FleetProfileModal :open="activePanel === 'fleet'" :agents="agents" @close="activePanel = ''" @toast="emit('toast', $event)" />
  <FleetMemoryModal :open="activePanel === 'memory'" :agents="agents" @close="activePanel = ''" @toast="emit('toast', $event)" />
  <FleetGalleryModal :open="activePanel === 'gallery'" :agents="agents" @close="activePanel = ''" @toast="emit('toast', $event)" />
  <FleetEmailInboxModal :open="activePanel === 'email'" @close="activePanel = ''" @toast="emit('toast', $event)" />
  <FleetControlDrawer :open="activePanel === 'control'" :agents="agents" @close="activePanel = ''" @toast="emit('toast', $event)" />
</template>
